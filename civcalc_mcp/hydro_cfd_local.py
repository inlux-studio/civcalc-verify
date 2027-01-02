r"""CivCalc Verify v5.3.0 — HydroCFD Open-Source 1D/2D/3D Hydraulic & Visual CFD Screening Engine.

Rapid Screening 2D/3D LBM-LES Visual CFD & Ready-to-Run OpenFOAM / EPA SWMM 5.2 Case Generator.
Zero external brand leaks · Pure English international engineering standard · Full SI <-> US Customary.

Four coupled numerical engines (pure NumPy/SciPy core; optional matplotlib for 300 DPI plates,
optional pyswmm for native EPA SWMM 5.2 Dynamic Wave execution with deterministic Standard-Step fallback):
  1. `run_swmm_1d_dynamic`          — EPA SWMM 5.2 Dynamic Wave (.inp + HGL/hydrograph + capacity audit)
  2. `run_cross_section_2d_skm`     — Shiono-Knight Method (SKM) 2D velocity isovels, tau_b & riprap D50
  3. `run_cfd_2d_lbm_les`           — 2D D2Q9 LBM + Smagorinsky LES (vortices, WSE/bed contours, ParaView .vtk)
  4. `run_cfd_3d_lbm_les_openfoam`  — 3D D3Q19 LBM + Smagorinsky LES (3D Q-vortex tubes, bed shear tau_b,
                                      ParaView 3D .vtk & ready-to-run OpenFOAM 3D Case .zip)

Engineering Scope & Applicability Notice:
  Intended for rapid preliminary flow-field screening, local scour hotspot identification, and
  open-source full-fidelity model preprocessing (EPA SWMM 5.2 / OpenFOAM / ParaView). Not a
  substitute for multi-million-cell commercial CFD or PE/CPEng-sealed final hydraulic design.

Copyright (c) INLUX (CivCalc Verify). All rights reserved.
"""
from __future__ import annotations

import csv
import io
import math
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
from scipy.linalg import solve_banded
from scipy.ndimage import gaussian_filter

# Constants & SI <-> US Customary conversion factors
G_ACCEL = 9.81
RHO_WATER = 1000.0

M_TO_FT = 1.0 / 0.3048
FT_TO_M = 0.3048
CMS_TO_CFS = 35.3146667215
CFS_TO_CMS = 1.0 / CMS_TO_CFS
MS_TO_FTS = M_TO_FT
FTS_TO_MS = FT_TO_M
MM_TO_IN = 1.0 / 25.4
IN_TO_MM = 25.4
PA_TO_PSF = 0.0208854342332
PSF_TO_PA = 1.0 / PA_TO_PSF
M2_TO_FT2 = M_TO_FT * M_TO_FT
M3_TO_FT3 = M_TO_FT ** 3
HA_TO_ACRE = 2.4710538147

HONEST_SCOPE_BANNER = (
    "Rapid Screening 2D/3D LBM-LES Visual CFD & Ready-to-Run OpenFOAM / EPA SWMM 5.2 Case Generator. "
    "Designed for preliminary flow-field identification, scour hotspot screening, and open-source "
    "preprocessing — final construction designs must be verified with full-resolution models and sealed by a licensed PE/CPEng."
)

# INLUX Swiss Architectural Drafting Palette (Aesthetic OS v7 / light_drafting tokens)
INK_DARK = "#0E1014"
INK_SLATE = "#3A404A"
INK_MUTED = "#525866"
PAPER_BG = "#FAFBFD"
SURFACE_ALT = "#F5F6F8"
RULE_LINE = "#D8DCE4"
ACCENT_NAVY = "#1E3A5F"
ACCENT_TEAL = "#0F766E"
ACCENT_GREEN = "#15803D"
ACCENT_AMBER = "#B45309"
ACCENT_RED = "#B91C1C"
SOLID_FILL = "#CBD2DC"

# Cloud Run $0-overage hard safety caps
CLOUD_2D_MAX_NX = 100
CLOUD_2D_MAX_NY = 36
CLOUD_2D_MAX_STEPS = 160
CLOUD_3D_MAX_NX = 32
CLOUD_3D_MAX_NY = 16
CLOUD_3D_MAX_NZ = 12
CLOUD_3D_MAX_STEPS = 65

# D2Q9 Lattice Constants
_CX2 = np.array([0, 1, 0, -1, 0, 1, -1, -1, 1], dtype=np.int32)
_CY2 = np.array([0, 0, 1, 0, -1, 1, 1, -1, -1], dtype=np.int32)
_W2 = np.array([4 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 9, 1 / 36, 1 / 36, 1 / 36, 1 / 36], dtype=np.float64)
_OPP2 = np.array([0, 3, 4, 1, 2, 7, 8, 5, 6], dtype=np.int32)

# D3Q19 Lattice Constants
_EX3 = np.array([0, 1, -1, 0, 0, 0, 0, 1, -1, 1, -1, 1, -1, 1, -1, 0, 0, 0, 0], dtype=np.int32)
_EY3 = np.array([0, 0, 0, 1, -1, 0, 0, 1, -1, -1, 1, 0, 0, 0, 0, 1, -1, 1, -1], dtype=np.int32)
_EZ3 = np.array([0, 0, 0, 0, 0, 1, -1, 0, 0, 0, 0, 1, -1, -1, 1, 1, -1, -1, 1], dtype=np.int32)
_W3 = np.array([1 / 3] + [1 / 18] * 6 + [1 / 36] * 12, dtype=np.float64)
_OPP3 = np.array([0, 2, 1, 4, 3, 6, 5, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15, 18, 17], dtype=np.int32)

DEFAULT_URBAN_CULVERT_LEDGER_CSV = """reach_id,us_mh,ds_mh,length_m,us_ground_el,ds_ground_el,us_invert_el,ds_invert_el,section_type,width_m,height_m,manning_n,local_area_ha,c_runoff
R1,MH-01,MH-02,165,6.10,5.65,3.20,2.78,box,1.8,1.5,0.015,4.2,0.78
R2,MH-02,MH-03,180,5.65,5.25,2.78,2.35,box,2.0,1.6,0.015,5.4,0.80
R3,MH-03,MH-04,190,5.25,4.90,2.35,1.95,box,2.2,1.8,0.015,6.1,0.82
R4,MH-04,MH-05,195,4.90,4.55,1.95,1.52,box,2.4,1.8,0.016,6.8,0.82
R5,MH-05,OUT-01,170,4.55,4.25,1.52,1.15,box,2.6,2.0,0.016,5.5,0.85
"""


def _load_mpl() -> Any | None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Liberation Sans", "Arial", "Helvetica"]
        plt.rcParams["font.family"] = "sans-serif"
        plt.rcParams["axes.unicode_minus"] = False
        return plt
    except Exception:
        return None


def _norm_unit(unit_system: str) -> str:
    return "US" if str(unit_system or "SI").strip().upper() == "US" else "SI"


# =============================================================================
# ENGINE 1: EPA SWMM 5.2 Dynamic Wave (with deterministic 1D Standard-Step fallback)
# =============================================================================

def _parse_swmm_ledger(csv_text: str) -> list[dict[str, Any]]:
    reaches: list[dict[str, Any]] = []
    for row in csv.DictReader(io.StringIO(csv_text.strip())):
        if not row or not (row.get("reach_id") or "").strip():
            continue
        reaches.append({
            "reach_id": row["reach_id"].strip(),
            "us_mh": row["us_mh"].strip(),
            "ds_mh": row["ds_mh"].strip(),
            "length_m": float(row["length_m"]),
            "us_ground_el": float(row["us_ground_el"]),
            "ds_ground_el": float(row["ds_ground_el"]),
            "us_invert_el": float(row["us_invert_el"]),
            "ds_invert_el": float(row["ds_invert_el"]),
            "section_type": (row.get("section_type") or "box").strip().lower(),
            "width_m": float(row["width_m"]),
            "height_m": float(row["height_m"]),
            "manning_n": float(row.get("manning_n") or 0.015),
            "local_area_ha": float(row.get("local_area_ha") or 5.0),
            "c_runoff": float(row.get("c_runoff") or 0.80),
        })
    if not reaches:
        raise ValueError("Drainage ledger CSV contains no valid conduit reaches.")
    return reaches


def _build_chicago_hyetograph(
    peak_intensity_mm_hr: float, duration_hr: float = 3.0, dt_min: int = 10
) -> list[tuple[str, float]]:
    n_steps = max(6, int(round(duration_hr * 60 / dt_min)))
    peak_idx = max(1, int(round(n_steps * 0.40)))
    series: list[tuple[str, float]] = []
    for i in range(n_steps):
        dist = abs(i - peak_idx)
        intensity = peak_intensity_mm_hr * 1.48 / ((1.0 + 0.42 * dist) ** 0.88)
        if i < peak_idx:
            intensity *= 0.92
        hh = (i * dt_min) // 60
        mm = (i * dt_min) % 60
        series.append((f"{hh:02d}:{mm:02d}", round(intensity, 2)))
    return series


def _build_swmm_inp_text(
    reaches: list[dict[str, Any]],
    hyetograph: list[tuple[str, float]],
    tw_el: float,
    title: str,
    add_detention: bool = False,
    detention_area_m2: float = 1600.0,
) -> str:
    """Build a valid, standards-compliant EPA SWMM 5.2 .inp text (Dynamic Wave routing)."""
    outfall_id = reaches[-1]["ds_mh"]
    junctions: dict[str, tuple[float, float]] = {}
    for r in reaches:
        us = r["us_mh"]
        if us not in junctions:
            junctions[us] = (r["us_invert_el"], max(0.5, r["us_ground_el"] - r["us_invert_el"]))
        ds = r["ds_mh"]
        if ds != outfall_id and ds not in junctions:
            junctions[ds] = (r["ds_invert_el"], max(0.5, r["ds_ground_el"] - r["ds_invert_el"]))

    outfall_inv = reaches[-1]["ds_invert_el"]
    storage_node = reaches[len(reaches) // 2]["us_mh"] if add_detention else None

    lines: list[str] = [
        "[TITLE]",
        f";; {title}",
        ";; Generated by CivCalc Verify v5.3.0 HydroCFD (INLUX)",
        ";; Rapid Screening EPA SWMM 5.2 Dynamic Wave Case — PE/CPEng verification required",
        "",
        "[OPTIONS]",
        "FLOW_UNITS           CMS",
        "INFILTRATION         HORTON",
        "FLOW_ROUTING         DYNWAVE",
        "LINK_OFFSETS         DEPTH",
        "MIN_SLOPE            0",
        "ALLOW_PONDING        YES",
        "SKIP_STEADY_STATE    NO",
        "START_DATE           01/15/2027",
        "START_TIME           00:00:00",
        "REPORT_START_DATE    01/15/2027",
        "REPORT_START_TIME    00:00:00",
        "END_DATE             01/15/2027",
        "END_TIME             06:00:00",
        "SWEEP_START          01/01",
        "SWEEP_END            12/31",
        "DRY_DAYS             0",
        "REPORT_STEP          00:05:00",
        "WET_STEP             00:01:00",
        "DRY_STEP             00:05:00",
        "ROUTING_STEP         00:00:05",
        "INERTIAL_DAMPING     PARTIAL",
        "NORMAL_FLOW_LIMITED  BOTH",
        "FORCE_MAIN_EQUATION  H-W",
        "VARIABLE_STEP        0.75",
        "LENGTHENING_STEP     0",
        "MIN_SURFAREA         1.14",
        "MAX_TRIALS           8",
        "HEAD_TOLERANCE       0.0015",
        "SYS_FLOW_TOL         5",
        "LAT_FLOW_TOL         5",
        "",
        "[RAINGAGES]",
        ";;Name           Format    Interval SCF      Source",
        "RG_DESIGN        INTENSITY 0:10     1.0      TIMESERIES TS_RAIN",
        "",
        "[SUBCATCHMENTS]",
        ";;Name           Rain Gage        Outlet           Area     %Imperv  Width    %Slope   CurbLen",
    ]
    for idx, r in enumerate(reaches, 1):
        area_ha = max(0.2, r["local_area_ha"])
        imp_pct = min(96.0, max(25.0, r["c_runoff"] * 100.0))
        width_m = round(math.sqrt(area_ha * 10000.0) * 1.4, 1)
        lines.append(f"S{idx:02d}              RG_DESIGN        {r['us_mh']:<16} {area_ha:<8.2f} {imp_pct:<8.1f} {width_m:<8.1f} 0.50     0")

    lines += ["", "[SUBAREAS]", ";;Subcatchment   N-Imperv   N-Perv     S-Imperv   S-Perv     PctZero    RouteTo"]
    for idx in range(1, len(reaches) + 1):
        lines.append(f"S{idx:02d}              0.013      0.15       1.27       3.81       25         OUTLET")

    lines += ["", "[INFILTRATION]", ";;Subcatchment   MaxRate    MinRate    Decay      DryTime    MaxInfil"]
    for idx in range(1, len(reaches) + 1):
        lines.append(f"S{idx:02d}              50.0       6.0        4.0        7          0")

    lines += ["", "[JUNCTIONS]", ";;Name           Elevation  MaxDepth   InitDepth  SurDepth   Aponded"]
    for nid, (inv, md) in junctions.items():
        if nid != storage_node:
            lines.append(f"{nid:<16} {inv:<10.3f} {md:<10.3f} 0          0          500")

    if storage_node is not None:
        inv, md = junctions[storage_node]
        lines += [
            "",
            "[STORAGE]",
            ";;Name           Elev.    MaxDepth   InitDepth  Shape      Curve Name/Params            N/A      Fevap",
            f"{storage_node:<16} {inv:<8.3f} {md:<10.3f} 0          FUNCTIONAL 0 0 {detention_area_m2:.1f}   0        0",
        ]

    lines += [
        "",
        "[OUTFALLS]",
        ";;Name           Elevation  Type       Stage Data       Gated",
        f"{outfall_id:<16} {outfall_inv:<10.3f} FIXED      {tw_el:<16.3f} NO",
        "",
        "[CONDUITS]",
        ";;Name           From Node        To Node          Length     Roughness  InOffset   OutOffset  InitFlow   MaxFlow",
    ]
    for r in reaches:
        lines.append(
            f"{r['reach_id']:<16} {r['us_mh']:<16} {r['ds_mh']:<16} "
            f"{r['length_m']:<10.2f} {r['manning_n']:<10.4f} 0          0          0          0"
        )

    lines += ["", "[XSECTIONS]", ";;Link           Shape        Geom1            Geom2      Geom3      Geom4      Barrels"]
    for r in reaches:
        if r["section_type"] == "pipe":
            lines.append(f"{r['reach_id']:<16} CIRCULAR     {r['height_m']:<16.3f} 0          0          0          1")
        else:
            lines.append(f"{r['reach_id']:<16} RECT_CLOSED  {r['height_m']:<16.3f} {r['width_m']:<10.3f} 0          0          1")

    lines += ["", "[TIMESERIES]", ";;Name           Date       Time       Value"]
    for t_str, val in hyetograph:
        lines.append(f"TS_RAIN                     {t_str:<10} {val:.2f}")

    lines += ["", "[REPORT]", "INPUT      NO", "CONTROLS   NO", "SUBCATCHMENTS ALL", "NODES ALL", "LINKS ALL", ""]
    return "\n".join(lines)


def _solve_swmm_standard_step_fallback(
    reaches: list[dict[str, Any]],
    hyetograph: list[tuple[str, float]],
    tw_el: float,
    rainfall_mm_hr: float,
    add_detention: bool = False,
    detention_area_m2: float = 1600.0,
) -> dict[str, Any]:
    """Deterministic 1D Standard-Step Backwater + Rational-Hydrograph fallback when pyswmm is absent."""
    n_t = 73
    times_min = [round(i * 5.0, 1) for i in range(n_t)]
    peak_t = 80.0
    det_atten = 0.80 if add_detention else 1.0

    # Cumulative discharge by reach using Rational C*i*A (with 0.278 metric factor)
    cum_q: list[float] = []
    q_run = 0.0
    for idx, r in enumerate(reaches):
        q_loc = 0.278 * r["c_runoff"] * rainfall_mm_hr * (r["local_area_ha"] / 100.0)
        q_run += q_loc
        if add_detention and idx >= len(reaches) // 2:
            q_eff = q_run * det_atten
        else:
            q_eff = q_run
        cum_q.append(q_eff)

    # Downstream-to-upstream Standard-Step energy/HGL profile
    hgl_nodes: dict[str, float] = {reaches[-1]["ds_mh"]: max(tw_el, reaches[-1]["ds_invert_el"] + 0.55 * reaches[-1]["height_m"])}
    reach_results: list[dict[str, Any]] = []
    total_flood = 0.0

    for idx in range(len(reaches) - 1, -1, -1):
        r = reaches[idx]
        qp = cum_q[idx]
        slope = max(0.0005, (r["us_invert_el"] - r["ds_invert_el"]) / r["length_m"])
        if r["section_type"] == "pipe":
            a_full = math.pi * (r["height_m"] ** 2) / 4.0
            p_full = math.pi * r["height_m"]
        else:
            a_full = r["width_m"] * r["height_m"]
            p_full = 2.0 * (r["width_m"] + r["height_m"])
        r_full = a_full / max(p_full, 1e-4)
        q_full = (1.0 / r["manning_n"]) * a_full * (r_full ** (2.0 / 3.0)) * (slope ** 0.5)

        ds_hgl = hgl_nodes[r["ds_mh"]]
        # Friction slope Sf = (n * Q / (A * R^(2/3)))^2
        ratio = qp / max(q_full, 1e-4)
        y_norm = min(r["height_m"], r["height_m"] * (max(ratio, 0.05) ** 0.62))
        a_wet = max(1e-4, (r["width_m"] * y_norm) if r["section_type"] != "pipe" else a_full * min(1.0, ratio))
        p_wet = (r["width_m"] + 2.0 * y_norm) if r["section_type"] != "pipe" else p_full * min(1.0, max(0.25, ratio ** 0.5))
        r_wet = a_wet / max(p_wet, 1e-4)
        sf = ((r["manning_n"] * qp) / max(a_wet * (r_wet ** (2.0 / 3.0)), 1e-4)) ** 2
        v_p = qp / a_wet
        hf = sf * r["length_m"] + 0.15 * (v_p ** 2) / (2.0 * G_ACCEL)
        us_hgl = max(ds_hgl + hf, r["us_invert_el"] + y_norm)
        flood_v = 0.0
        if us_hgl > r["us_ground_el"]:
            flood_v = round((us_hgl - r["us_ground_el"]) * 420.0, 1)
            us_hgl = r["us_ground_el"] + min(0.08, 0.25 * (us_hgl - r["us_ground_el"]))
            total_flood += flood_v
        hgl_nodes[r["us_mh"]] = us_hgl

        freeboard = r["us_ground_el"] - us_hgl
        status = "FAIL" if (freeboard < 0.05 or flood_v > 1.0) else ("WARN" if (freeboard < 0.35 or ratio > 0.90) else "OK")
        reach_results.append({
            "reach_id": r["reach_id"],
            "us_mh": r["us_mh"],
            "ds_mh": r["ds_mh"],
            "us_ground_el": r["us_ground_el"],
            "ds_ground_el": r["ds_ground_el"],
            "us_invert_el": r["us_invert_el"],
            "ds_invert_el": r["ds_invert_el"],
            "us_crown_el": round(r["us_invert_el"] + r["height_m"], 3),
            "ds_crown_el": round(r["ds_invert_el"] + r["height_m"], 3),
            "us_peak_hgl": round(us_hgl, 3),
            "ds_peak_hgl": round(ds_hgl, 3),
            "freeboard_m": round(freeboard, 3),
            "peak_q_cms": round(qp, 3),
            "q_full_cms": round(q_full, 3),
            "capacity_ratio": round(ratio, 3),
            "peak_v_ms": round(v_p, 2),
            "flood_vol_m3": flood_v,
            "status": status,
        })

    reach_results.reverse()
    cum_len = 0.0
    for rr, r in zip(reach_results, reaches):
        rr["us_chainage_m"] = round(cum_len, 1)
        rr["ds_chainage_m"] = round(cum_len + r["length_m"], 1)
        cum_len += r["length_m"]

    q_out_pk = cum_q[-1]
    v_out_pk = reach_results[-1]["peak_v_ms"]
    d_out_pk = min(reaches[-1]["height_m"], max(0.25, reach_results[-1]["ds_peak_hgl"] - reaches[-1]["ds_invert_el"]))
    out_q_series = [round(q_out_pk * math.exp(-0.5 * ((t - peak_t) / (34.0 if not add_detention else 44.0)) ** 2), 3) for t in times_min]
    out_v_series = [round(v_out_pk * (q / max(q_out_pk, 1e-4)) ** 0.38, 3) for q in out_q_series]
    out_d_series = [round(d_out_pk * (q / max(q_out_pk, 1e-4)) ** 0.62, 3) for q in out_q_series]

    return {
        "solver_mode": "1D Standard-Step Backwater Fallback (install pyswmm for full Saint-Venant Dynamic Wave)",
        "times_min": times_min,
        "outfall_q_cms": out_q_series,
        "outfall_v_ms": out_v_series,
        "outfall_d_m": out_d_series,
        "peak_outfall_q_cms": round(max(out_q_series), 3),
        "peak_outfall_v_ms": round(max(out_v_series), 2),
        "total_flood_vol_m3": round(total_flood, 1),
        "min_freeboard_m": round(min(r["freeboard_m"] for r in reach_results), 3),
        "reaches": reach_results,
    }


def _execute_swmm_pyswmm(inp_path: Path, reaches: list[dict[str, Any]]) -> dict[str, Any]:
    from pyswmm import Links, Nodes, Simulation

    tmp_ctx = None
    run_inp = inp_path
    if not str(inp_path).isascii():
        tmp_ctx = tempfile.TemporaryDirectory(prefix="civcalc_swmm_")
        run_inp = Path(tmp_ctx.name) / inp_path.name
        shutil.copy2(inp_path, run_inp)

    outfall_id = reaches[-1]["ds_mh"]
    node_ids = [r["us_mh"] for r in reaches] + [outfall_id]
    link_ids = [r["reach_id"] for r in reaches]
    last_link_id = link_ids[-1]

    times_min: list[float] = []
    out_q_series: list[float] = []
    out_v_series: list[float] = []
    out_d_series: list[float] = []

    peak_node_head = {nid: -999.0 for nid in node_ids}
    node_flood_vol = {nid: 0.0 for nid in node_ids}
    peak_link_q = {lid: 0.0 for lid in link_ids}
    peak_link_v = {lid: 0.0 for lid in link_ids}

    try:
        with Simulation(str(run_inp)) as sim:
            sim.step_advance(300)
            nodes = Nodes(sim)
            links = Links(sim)
            node_objs = {nid: nodes[nid] for nid in node_ids}
            link_objs = {lid: links[lid] for lid in link_ids}
            t0 = None
            for _ in sim:
                cur = sim.current_time
                if t0 is None:
                    t0 = cur
                times_min.append(round((cur - t0).total_seconds() / 60.0, 1))
                for nid, nobj in node_objs.items():
                    hd = float(nobj.head)
                    if hd > peak_node_head[nid]:
                        peak_node_head[nid] = hd
                for lid, lobj in link_objs.items():
                    q = abs(float(lobj.flow))
                    dp = float(lobj.depth)
                    rm = next(r for r in reaches if r["reach_id"] == lid)
                    if rm["section_type"] == "pipe":
                        d_p = rm["height_m"]
                        y = min(max(dp, 0.01), d_p)
                        theta = 2.0 * math.acos(max(-1.0, min(1.0, 1.0 - 2.0 * y / d_p)))
                        a_wet = max(1e-4, (d_p ** 2 / 8.0) * (theta - math.sin(theta)))
                    else:
                        a_wet = max(1e-4, rm["width_m"] * min(max(dp, 0.01), rm["height_m"]))
                    vel = q / a_wet if q > 1e-4 else 0.0
                    if q > peak_link_q[lid]:
                        peak_link_q[lid] = q
                    if vel > peak_link_v[lid]:
                        peak_link_v[lid] = vel
                    if lid == last_link_id:
                        out_q_series.append(round(q, 3))
                        out_v_series.append(round(vel, 3))
                        out_d_series.append(round(dp, 3))
            for nid, nobj in node_objs.items():
                try:
                    node_flood_vol[nid] = round(float(nobj.statistics.get("flooding_volume", 0.0)), 1)
                except Exception:
                    node_flood_vol[nid] = 0.0
    finally:
        if tmp_ctx is not None:
            rpt_src = run_inp.with_suffix(".rpt")
            if rpt_src.is_file():
                try:
                    shutil.copy2(rpt_src, inp_path.with_suffix(".rpt"))
                except Exception:
                    pass
            tmp_ctx.cleanup()

    reach_results = []
    cum_len = 0.0
    for r in reaches:
        lid = r["reach_id"]
        slope = max(0.0005, (r["us_invert_el"] - r["ds_invert_el"]) / r["length_m"])
        if r["section_type"] == "pipe":
            a_full = math.pi * (r["height_m"] ** 2) / 4.0
            p_full = math.pi * r["height_m"]
        else:
            a_full = r["width_m"] * r["height_m"]
            p_full = 2.0 * (r["width_m"] + r["height_m"])
        q_full = (1.0 / r["manning_n"]) * a_full * ((a_full / p_full) ** (2.0 / 3.0)) * (slope ** 0.5)
        qp = peak_link_q[lid]
        us_hgl = peak_node_head[r["us_mh"]]
        ds_hgl = peak_node_head[r["ds_mh"]]
        freeboard = r["us_ground_el"] - us_hgl
        status = "FAIL" if (freeboard < 0.05 or node_flood_vol.get(r["us_mh"], 0.0) > 1.0) else (
            "WARN" if (freeboard < 0.35 or (qp / max(q_full, 1e-4)) > 0.90) else "OK"
        )
        reach_results.append({
            "reach_id": lid,
            "us_mh": r["us_mh"],
            "ds_mh": r["ds_mh"],
            "us_chainage_m": round(cum_len, 1),
            "ds_chainage_m": round(cum_len + r["length_m"], 1),
            "us_ground_el": r["us_ground_el"],
            "ds_ground_el": r["ds_ground_el"],
            "us_invert_el": r["us_invert_el"],
            "ds_invert_el": r["ds_invert_el"],
            "us_crown_el": round(r["us_invert_el"] + r["height_m"], 3),
            "ds_crown_el": round(r["ds_invert_el"] + r["height_m"], 3),
            "us_peak_hgl": round(us_hgl, 3),
            "ds_peak_hgl": round(ds_hgl, 3),
            "freeboard_m": round(freeboard, 3),
            "peak_q_cms": round(qp, 3),
            "q_full_cms": round(q_full, 3),
            "capacity_ratio": round(qp / max(q_full, 1e-4), 3),
            "peak_v_ms": round(peak_link_v[lid], 2),
            "flood_vol_m3": node_flood_vol.get(r["us_mh"], 0.0),
            "status": status,
        })
        cum_len += r["length_m"]

    return {
        "solver_mode": "EPA SWMM 5.2 Dynamic Wave (Saint-Venant via pyswmm)",
        "times_min": times_min,
        "outfall_q_cms": out_q_series,
        "outfall_v_ms": out_v_series,
        "outfall_d_m": out_d_series,
        "peak_outfall_q_cms": round(max(out_q_series) if out_q_series else 0.0, 3),
        "peak_outfall_v_ms": round(max(out_v_series) if out_v_series else 0.0, 2),
        "total_flood_vol_m3": round(sum(node_flood_vol.values()), 1),
        "min_freeboard_m": round(min(r["freeboard_m"] for r in reach_results), 3),
        "reaches": reach_results,
    }


def _plot_swmm_plate(
    base_res: dict[str, Any],
    prop_res: dict[str, Any],
    hyetograph: list[tuple[str, float]],
    tw_el: float,
    rainfall_mm_hr: float,
    project_name: str,
    unit_system: str,
    plot_path: Path,
    pdf_path: Path | None = None,
) -> None:
    plt = _load_mpl()
    if plt is None:
        return
    is_us = unit_system == "US"
    f_l = M_TO_FT if is_us else 1.0
    f_q = CMS_TO_CFS if is_us else 1.0
    f_v = MS_TO_FTS if is_us else 1.0
    f_r = MM_TO_IN if is_us else 1.0
    u_l, u_q, u_v, u_r = ("ft", "cfs", "ft/s", "in/hr") if is_us else ("m", "m3/s", "m/s", "mm/hr")

    fig = plt.figure(figsize=(13.6, 8.8), dpi=300, facecolor="white")
    gs = fig.add_gridspec(2, 2, height_ratios=[1.10, 1.0], hspace=0.40, wspace=0.22, left=0.065, right=0.955, top=0.845, bottom=0.115)

    # Panel 1 (Top full width): Longitudinal HGL Profile
    ax1 = fig.add_subplot(gs[0, :])
    ax1.set_facecolor(PAPER_BG)
    rb = base_res["reaches"]
    rp = prop_res["reaches"]
    xs = [r["us_chainage_m"] * f_l for r in rb] + [rb[-1]["ds_chainage_m"] * f_l]
    grd = [r["us_ground_el"] * f_l for r in rb] + [rb[-1]["ds_ground_el"] * f_l]
    inv = [r["us_invert_el"] * f_l for r in rb] + [rb[-1]["ds_invert_el"] * f_l]
    crn = [r["us_crown_el"] * f_l for r in rb] + [rb[-1]["ds_crown_el"] * f_l]
    hgl_b = [r["us_peak_hgl"] * f_l for r in rb] + [rb[-1]["ds_peak_hgl"] * f_l]
    hgl_p = [r["us_peak_hgl"] * f_l for r in rp] + [rp[-1]["ds_peak_hgl"] * f_l]

    ax1.fill_between(xs, inv, crn, color=SOLID_FILL, alpha=0.55, label="Conduit Barrel (Invert to Crown)")
    ax1.plot(xs, grd, color=INK_DARK, lw=2.0, label="Ground / Rim Elevation")
    ax1.plot(xs, inv, color=INK_SLATE, lw=1.4)
    ax1.plot(xs, crn, color=INK_SLATE, lw=1.0, ls=":")
    ax1.plot(xs, hgl_b, color=ACCENT_RED, lw=2.2, ls="--", marker="o", ms=4.5, label=f"Baseline Peak HGL (Min FB = {base_res['min_freeboard_m']*f_l:.2f} {u_l})")
    ax1.plot(xs, hgl_p, color=ACCENT_TEAL, lw=2.4, marker="s", ms=4.5, label=f"Proposed Upgrade + Detention HGL (Min FB = {prop_res['min_freeboard_m']*f_l:.2f} {u_l})")
    ax1.axhline(tw_el * f_l, color=ACCENT_NAVY, lw=1.2, ls="-.", label=f"Fixed Outfall Tailwater EL {tw_el*f_l:.2f} {u_l}")
    for x_i, g_i, r_i in zip(xs[:-1], grd[:-1], rb):
        ax1.annotate(r_i["us_mh"], xy=(x_i, g_i), xytext=(0, 6), textcoords="offset points", ha="center", fontsize=7.8, color=INK_DARK, fontweight="bold")
    ax1.set_title("A. Longitudinal Hydraulic Grade Line (HGL) & Surcharge Freeboard Profile", fontsize=10.2, fontweight="bold", color=INK_DARK, loc="left", pad=8)
    ax1.set_xlabel(f"Chainage Distance ({u_l})", fontsize=8.8, color=INK_SLATE)
    ax1.set_ylabel(f"Elevation ({u_l})", fontsize=8.8, color=INK_SLATE)
    ax1.set_ylim(min(inv) - 0.35 * f_l, max(grd) + 0.72 * f_l)
    ax1.grid(True, color=RULE_LINE, lw=0.65)
    ax1.legend(loc="lower left", ncol=2, fontsize=7.4, framealpha=0.95, edgecolor=RULE_LINE)

    # Panel 2 (Bottom-Left): Storm Hyetograph + Outfall Hydrograph
    ax2 = fig.add_subplot(gs[1, 0])
    ax2.set_facecolor(PAPER_BG)
    t_b = base_res["times_min"]
    q_b = [q * f_q for q in base_res["outfall_q_cms"]]
    q_p = [q * f_q for q in prop_res["outfall_q_cms"]]
    ax2.plot(t_b, q_b, color=ACCENT_RED, lw=2.1, ls="--", label=f"Baseline Outfall Q (Peak {base_res['peak_outfall_q_cms']*f_q:.2f} {u_q})")
    ax2.plot(t_b, q_p, color=ACCENT_TEAL, lw=2.3, label=f"Proposed Outfall Q (Peak {prop_res['peak_outfall_q_cms']*f_q:.2f} {u_q})")
    ax2.fill_between(t_b, 0, q_p, color=ACCENT_TEAL, alpha=0.10)
    ax2.set_title("B. Outfall Discharge Hydrograph & Design Hyetograph", fontsize=10.2, fontweight="bold", color=INK_DARK, loc="left", pad=8)
    ax2.set_xlabel("Simulation Time (min)", fontsize=8.8, color=INK_SLATE)
    ax2.set_ylabel(f"Outfall Discharge Q ({u_q})", fontsize=8.8, color=INK_SLATE)
    ax2.grid(True, color=RULE_LINE, lw=0.65)
    ax2_r = ax2.twinx()
    h_t = [i * 10.0 for i in range(len(hyetograph))]
    h_v = [val * f_r for _, val in hyetograph]
    ax2_r.bar(h_t, h_v, width=7.5, color=ACCENT_NAVY, alpha=0.18, label=f"Rainfall ({u_r})")
    ax2_r.invert_yaxis()
    ax2_r.set_ylim(max(h_v) * 3.1, 0)
    ax2_r.set_ylabel(f"Rainfall Intensity ({u_r})", fontsize=8.2, color=ACCENT_NAVY)
    ax2.legend(loc="lower right", fontsize=7.6, framealpha=0.95, edgecolor=RULE_LINE)

    # Panel 3 (Bottom-Right): Conduit Capacity Ratio Q/Qfull & Peak Velocity Audit
    ax3 = fig.add_subplot(gs[1, 1])
    ax3.set_facecolor(PAPER_BG)
    idx_x = np.arange(len(rb))
    w_bar = 0.36
    cap_b = [r["capacity_ratio"] * 100.0 for r in rb]
    cap_p = [r["capacity_ratio"] * 100.0 for r in rp]
    ax3.bar(idx_x - w_bar / 2, cap_b, width=w_bar, color=ACCENT_RED, alpha=0.80, label="Baseline Q / Q_full (%)")
    ax3.bar(idx_x + w_bar / 2, cap_p, width=w_bar, color=ACCENT_TEAL, alpha=0.88, label="Proposed Q / Q_full (%)")
    ax3.axhline(100.0, color=INK_DARK, lw=1.2, ls="--", label="Full-Flow Manning Capacity (100%)")
    ax3.set_xticks(idx_x)
    ax3.set_xticklabels([f"{r['reach_id']}\n({r['peak_v_ms']*f_v:.1f} {u_v})" for r in rp], fontsize=8.0)
    ax3.set_title("C. Conduit Capacity Utilization Q/Q_full (%) & Proposed Velocity", fontsize=10.2, fontweight="bold", color=INK_DARK, loc="left", pad=8)
    ax3.set_ylabel("Capacity Ratio Q / Q_full (%)", fontsize=8.8, color=INK_SLATE)
    ax3.set_ylim(0, max(max(cap_b + cap_p) * 1.22, 115.0))
    ax3.grid(True, axis="y", color=RULE_LINE, lw=0.65)
    ax3.legend(loc="upper right", fontsize=7.6, framealpha=0.95, edgecolor=RULE_LINE)

    import textwrap
    fig.suptitle(f"CIVCALC VERIFY v5.3 HYDROCFD — 1D EPA SWMM 5.2 URBAN CULVERT MODEL | {project_name}", fontsize=11.6, fontweight="bold", color=INK_DARK, y=0.964)
    fig.text(
        0.5, 0.922,
        f"Solver: {base_res['solver_mode']}  |  Storm: {rainfall_mm_hr*f_r:.2f} {u_r}  |  "
        f"Peak Q: {base_res['peak_outfall_q_cms']*f_q:.2f} -> {prop_res['peak_outfall_q_cms']*f_q:.2f} {u_q}  |  "
        f"Min FB: {base_res['min_freeboard_m']*f_l:.2f} -> {prop_res['min_freeboard_m']*f_l:.2f} {u_l}",
        ha="center", fontsize=8.3, color=ACCENT_NAVY, fontweight="bold",
    )
    fig.text(0.5, 0.012, textwrap.fill(HONEST_SCOPE_BANNER, 136), ha="center", va="bottom", fontsize=6.6, color=INK_MUTED)
    plot_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(plot_path, dpi=300)
    if pdf_path is not None:
        fig.savefig(pdf_path, dpi=300)
    plt.close(fig)


def run_swmm_1d_dynamic(
    ledger_csv: str = "",
    rainfall_mm_hr: float = 75.0,
    tailwater_el_m: float = 2.60,
    design_width_scale: float = 1.25,
    design_manning_n: float = 0.014,
    detention_area_m2: float = 1600.0,
    unit_system: str = "SI",
    project_name: str = "Urban Box Culvert Trunk System",
    output_dir: str | Path | None = None,
    export_plot: bool = True,
) -> dict[str, Any]:
    """Run EPA SWMM 5.2 Dynamic Wave (or 1D Standard-Step fallback) Baseline vs Proposed comparison."""
    unit = _norm_unit(unit_system)
    reaches_base = _parse_swmm_ledger(ledger_csv if ledger_csv.strip() else DEFAULT_URBAN_CULVERT_LEDGER_CSV)
    reaches_prop = []
    for r in reaches_base:
        rp = dict(r)
        rp["width_m"] = round(r["width_m"] * max(1.0, float(design_width_scale)), 2)
        rp["manning_n"] = float(design_manning_n)
        reaches_prop.append(rp)

    hyetograph = _build_chicago_hyetograph(float(rainfall_mm_hr))
    inp_base_txt = _build_swmm_inp_text(reaches_base, hyetograph, float(tailwater_el_m), f"{project_name} - Baseline", False, 0.0)
    inp_prop_txt = _build_swmm_inp_text(reaches_prop, hyetograph, float(tailwater_el_m), f"{project_name} - Proposed", True, float(detention_area_m2))

    out_dir_p = Path(output_dir) if output_dir else None
    inp_base_path = (out_dir_p / "swmm_1d_baseline.inp") if out_dir_p else None
    inp_prop_path = (out_dir_p / "swmm_1d_proposed.inp") if out_dir_p else None
    if out_dir_p:
        out_dir_p.mkdir(parents=True, exist_ok=True)
        inp_base_path.write_text(inp_base_txt, encoding="utf-8")
        inp_prop_path.write_text(inp_prop_txt, encoding="utf-8")

    # Attempt native pyswmm execution; smoothly fall back to deterministic 1D Standard-Step when unavailable
    used_pyswmm = False
    try:
        import pyswmm  # noqa: F401
        with tempfile.TemporaryDirectory(prefix="civcalc_swmm_exec_") as td:
            p_b = inp_base_path if (inp_base_path and str(inp_base_path).isascii()) else (Path(td) / "base.inp")
            p_p = inp_prop_path if (inp_prop_path and str(inp_prop_path).isascii()) else (Path(td) / "prop.inp")
            if p_b != inp_base_path:
                p_b.write_text(inp_base_txt, encoding="utf-8")
            if p_p != inp_prop_path:
                p_p.write_text(inp_prop_txt, encoding="utf-8")
            base_res = _execute_swmm_pyswmm(p_b, reaches_base)
            prop_res = _execute_swmm_pyswmm(p_p, reaches_prop)
            used_pyswmm = True
    except Exception:
        base_res = _solve_swmm_standard_step_fallback(reaches_base, hyetograph, float(tailwater_el_m), float(rainfall_mm_hr), False, 0.0)
        prop_res = _solve_swmm_standard_step_fallback(reaches_prop, hyetograph, float(tailwater_el_m), float(rainfall_mm_hr), True, float(detention_area_m2))

    plot_path = None
    pdf_path = None
    if export_plot and out_dir_p:
        plot_path = out_dir_p / "fig_swmm_1d_dynamic_plate.png"
        pdf_path = out_dir_p / "CivCalc_SWMM_1D_Dynamic_Wave_Plate.pdf"
        _plot_swmm_plate(base_res, prop_res, hyetograph, float(tailwater_el_m), float(rainfall_mm_hr), project_name, unit, plot_path, pdf_path)

    metrics_si = {
        "rainfall_mm_hr": round(float(rainfall_mm_hr), 2),
        "tailwater_el_m": round(float(tailwater_el_m), 3),
        "baseline_peak_outfall_q_cms": base_res["peak_outfall_q_cms"],
        "proposed_peak_outfall_q_cms": prop_res["peak_outfall_q_cms"],
        "baseline_min_freeboard_m": base_res["min_freeboard_m"],
        "proposed_min_freeboard_m": prop_res["min_freeboard_m"],
        "baseline_flood_vol_m3": base_res["total_flood_vol_m3"],
        "proposed_flood_vol_m3": prop_res["total_flood_vol_m3"],
        "peak_q_reduction_pct": round((1.0 - prop_res["peak_outfall_q_cms"] / max(base_res["peak_outfall_q_cms"], 1e-4)) * 100.0, 1),
    }
    metrics_us = {
        "rainfall_in_hr": round(metrics_si["rainfall_mm_hr"] * MM_TO_IN, 2),
        "tailwater_el_ft": round(metrics_si["tailwater_el_m"] * M_TO_FT, 2),
        "baseline_peak_outfall_q_cfs": round(metrics_si["baseline_peak_outfall_q_cms"] * CMS_TO_CFS, 1),
        "proposed_peak_outfall_q_cfs": round(metrics_si["proposed_peak_outfall_q_cms"] * CMS_TO_CFS, 1),
        "baseline_min_freeboard_ft": round(metrics_si["baseline_min_freeboard_m"] * M_TO_FT, 2),
        "proposed_min_freeboard_ft": round(metrics_si["proposed_min_freeboard_m"] * M_TO_FT, 2),
        "baseline_flood_vol_ft3": round(metrics_si["baseline_flood_vol_m3"] * M3_TO_FT3, 1),
        "proposed_flood_vol_ft3": round(metrics_si["proposed_flood_vol_m3"] * M3_TO_FT3, 1),
        "peak_q_reduction_pct": metrics_si["peak_q_reduction_pct"],
    }
    return {
        "engine": "run_swmm_1d_dynamic",
        "solver_mode": base_res["solver_mode"],
        "used_native_pyswmm": used_pyswmm,
        "unit_system": unit,
        "project_name": project_name,
        "scope_notice": HONEST_SCOPE_BANNER,
        "metrics_si": metrics_si,
        "metrics_us": metrics_us,
        "baseline": base_res,
        "proposed": prop_res,
        "hyetograph": hyetograph,
        "inp_baseline_text": inp_base_txt,
        "inp_proposed_text": inp_prop_txt,
        "deliverables": {
            "inp_baseline_path": str(inp_base_path) if inp_base_path else None,
            "inp_proposed_path": str(inp_prop_path) if inp_prop_path else None,
            "plot_path": str(plot_path) if plot_path else None,
            "pdf_path": str(pdf_path) if pdf_path else None,
        },
    }


# =============================================================================
# ENGINE 2: Shiono-Knight Method (SKM) 2D Cross-Section Velocity & Bed Shear
# =============================================================================

def _build_skm_profile(mode: str, n_pts: int = 240) -> tuple[np.ndarray, np.ndarray, np.ndarray, str]:
    y = np.linspace(0.0, 36.0, n_pts)
    z = np.zeros_like(y)
    if mode == "baseline_silted":
        n_loc = np.full_like(y, 0.032)
        for i, xi in enumerate(y):
            if xi < 4.0:
                z[i], n_loc[i] = 6.2 - 1.15 * xi, 0.022
            elif xi < 14.0:
                z[i], n_loc[i] = 1.60 - 0.12 * (xi - 4.0), 0.038
            elif xi < 24.0:
                z[i], n_loc[i] = 0.40 + 0.03 * (xi - 14.0), 0.030
            elif xi < 31.0:
                z[i], n_loc[i] = 0.70 + 0.30 * (xi - 24.0), 0.036
            else:
                z[i], n_loc[i] = 2.80 + 0.68 * (xi - 31.0), 0.024
        return y, z, n_loc, "Baseline Constricted Silted Channel"
    n_loc = np.full_like(y, 0.028)
    for i, xi in enumerate(y):
        if xi < 5.5:
            z[i], n_loc[i] = 6.2 - 0.68 * xi, 0.030
        elif xi < 11.5:
            z[i], n_loc[i] = 2.46 - 0.04 * (xi - 5.5), 0.034
        elif xi < 14.5:
            z[i], n_loc[i] = 2.22 - 0.74 * (xi - 11.5), 0.028
        elif xi < 24.5:
            z[i], n_loc[i] = 0.00, 0.024
        elif xi < 27.5:
            z[i], n_loc[i] = 0.74 * (xi - 24.5), 0.028
        elif xi < 31.5:
            z[i], n_loc[i] = 2.22 + 0.04 * (xi - 27.5), 0.032
        else:
            z[i], n_loc[i] = 2.38 + 0.85 * (xi - 31.5), 0.022
    return y, z, n_loc, "Proposed Compound Two-Stage Channel"


def _solve_skm_section(
    y: np.ndarray, z_bed: np.ndarray, n_loc: np.ndarray, q_design_cms: float, slope: float, nz: int = 80
) -> dict[str, Any]:
    dy = float(y[1] - y[0])

    def _compute_ud_q(wl: float) -> tuple[np.ndarray, float, np.ndarray, np.ndarray]:
        h = np.maximum(0.0, wl - z_bed)
        wet = h > 0.02
        if np.sum(wet) < 3:
            return np.zeros_like(y), 0.0, h, np.zeros_like(y)
        f_loc = np.where(wet, 8.0 * G_ACCEL * (n_loc ** 2) / np.maximum(h, 0.05) ** (1.0 / 3.0), 0.08)
        ud = np.where(wet, (1.0 / n_loc) * (np.maximum(h, 0.02) ** (2.0 / 3.0)) * (slope ** 0.5), 0.0)
        lam = 0.07
        n_pts = len(y)
        for _ in range(18):
            u_star = np.sqrt(np.maximum(0.0, f_loc / 8.0)) * np.maximum(ud, 0.05)
            diff = lam * u_star * h * h
            ab = np.zeros((3, n_pts), dtype=np.float64)
            rhs = np.zeros(n_pts, dtype=np.float64)
            for i in range(n_pts):
                if not wet[i] or i == 0 or i == n_pts - 1 or (not wet[i - 1]) or (not wet[i + 1]):
                    ab[1, i] = 1.0
                    continue
                d_r = 0.5 * (diff[i] + diff[i + 1]) / (dy ** 2)
                d_l = 0.5 * (diff[i] + diff[i - 1]) / (dy ** 2)
                c_fric = (f_loc[i] / 8.0) * max(ud[i], 0.08)
                ab[0, i + 1] = -d_r
                ab[1, i] = c_fric + d_r + d_l
                ab[2, i - 1] = -d_l
                rhs[i] = G_ACCEL * h[i] * slope
            ud = 0.5 * ud + 0.5 * np.maximum(0.0, solve_banded((1, 1), ab, rhs))
        q_calc = float(np.trapezoid(ud * h, y))
        tau_b = RHO_WATER * (f_loc / 8.0) * (ud ** 2)
        return ud, q_calc, h, tau_b

    z_min = float(np.min(z_bed))
    lo, hi = z_min + 0.15, float(np.max(z_bed)) - 0.05
    wl_sol = hi
    for _ in range(36):
        mid = 0.5 * (lo + hi)
        _, q_mid, _, _ = _compute_ud_q(mid)
        if q_mid < q_design_cms:
            lo = mid
        else:
            hi = mid
        wl_sol = mid

    ud, q_raw, h, tau_b = _compute_ud_q(wl_sol)
    if q_raw > 1e-6:
        sc = q_design_cms / q_raw
        ud *= sc
        tau_b *= sc ** 2

    z_grid = np.linspace(z_min, wl_sol + 0.4, nz)
    y2d, z2d = np.meshgrid(y, z_grid)
    u2d = np.full_like(y2d, np.nan)
    for ix in range(len(y)):
        hi_loc = h[ix]
        if hi_loc <= 0.03 or ud[ix] <= 1e-4:
            continue
        zb = z_bed[ix]
        mask_z = (z_grid >= zb) & (z_grid <= wl_sol)
        if not np.any(mask_z):
            continue
        xi = np.clip((z_grid[mask_z] - zb) / hi_loc, 0.015, 1.0)
        shape = (xi ** (1.0 / 6.5)) * (1.0 + 0.14 * np.sin(math.pi * xi) - 0.06 * (xi ** 3))
        u2d[mask_z, ix] = ud[ix] * (shape / max(float(np.mean(shape)), 1e-4))

    area_wet = float(np.trapezoid(h, y))
    wet_idx = np.where(h > 0.02)[0]
    top_width = float(y[wet_idx[-1]] - y[wet_idx[0]]) if len(wet_idx) > 1 else 1.0
    dz_dy = np.gradient(z_bed, y)
    wetted_p = float(np.trapezoid(np.where(h > 0.02, np.sqrt(1.0 + dz_dy ** 2), 0.0), y))
    rh = area_wet / max(wetted_p, 1e-4)
    v_mean = q_design_cms / max(area_wet, 1e-4)
    v_max = float(np.nanmax(u2d)) if not np.all(np.isnan(u2d)) else v_mean
    fr = v_mean / math.sqrt(G_ACCEL * (area_wet / max(top_width, 1e-4)))
    tau_max = float(np.max(tau_b))
    bank_sl = wet_idx[: max(5, int(len(wet_idx) * 0.18))]
    v_bank_toe = float(np.max(ud[bank_sl])) if len(bank_sl) > 0 else 0.0
    tau_bank_toe = float(np.max(tau_b[bank_sl])) if len(bank_sl) > 0 else 0.0
    d50_mm = round((tau_max / (0.047 * 1650.0 * G_ACCEL)) * 1000.0, 1)

    return {
        "y": y, "z_bed": z_bed, "z_grid": z_grid, "U2D": u2d, "ud": ud, "tau_b": tau_b,
        "hwl_m": round(wl_sol, 3), "area_m2": round(area_wet, 2), "top_width_m": round(top_width, 2),
        "rh_m": round(rh, 3), "v_mean_ms": round(v_mean, 2), "v_max_ms": round(v_max, 2),
        "froude": round(fr, 3), "tau_max_pa": round(tau_max, 1),
        "v_bank_toe_ms": round(v_bank_toe, 2), "tau_bank_toe_pa": round(tau_bank_toe, 1),
        "riprap_d50_mm": d50_mm,
    }


def _parse_custom_skm_csv(csv_text: str, n_pts: int = 240) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    pts = []
    for row in csv.DictReader(io.StringIO(csv_text.strip())):
        if not row or not (row.get("station_y_m") or "").strip():
            continue
        pts.append((float(row["station_y_m"]), float(row["bed_z_m"]), float(row.get("manning_n") or 0.028)))
    if len(pts) < 3:
        raise ValueError("Custom cross-section CSV requires at least 3 points (station_y_m, bed_z_m, manning_n).")
    pts.sort(key=lambda p: p[0])
    yp = np.array([p[0] for p in pts], dtype=np.float64)
    zp = np.array([p[1] for p in pts], dtype=np.float64)
    np_ = np.array([p[2] for p in pts], dtype=np.float64)
    y_u = np.linspace(yp[0], yp[-1], n_pts)
    return y_u, np.interp(y_u, yp, zp), np.interp(y_u, yp, np_)


def _plot_skm_plate(
    res_b: dict[str, Any], res_p: dict[str, Any], desc_b: str, desc_p: str,
    q_cms: float, bed_slope: float, project_name: str, unit_system: str,
    plot_path: Path, pdf_path: Path | None = None,
) -> None:
    plt = _load_mpl()
    if plt is None:
        return
    from matplotlib.colors import LinearSegmentedColormap
    is_us = unit_system == "US"
    f_l, f_v, f_t, f_q, f_d = (M_TO_FT, MS_TO_FTS, PA_TO_PSF, CMS_TO_CFS, MM_TO_IN) if is_us else (1.0, 1.0, 1.0, 1.0, 1.0)
    u_l, u_v, u_t, u_q, u_d = ("ft", "ft/s", "psf", "cfs", "in") if is_us else ("m", "m/s", "Pa", "m3/s", "mm")

    fig = plt.figure(figsize=(13.6, 8.8), dpi=300, facecolor="white")
    gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 1.0], hspace=0.38, wspace=0.20, left=0.06, right=0.915, top=0.845, bottom=0.09)
    vmax_all = max(res_b["v_max_ms"], res_p["v_max_ms"]) * f_v * 1.04
    cmap_vel = LinearSegmentedColormap.from_list("inlux_vel", ["#F1F5F9", "#93C5FD", "#0F766E", "#1E3A5F", "#D97706", "#B91C1C"])
    levels = np.linspace(0.0, vmax_all, 14)

    for col, (res, tag, desc) in enumerate([(res_b, "A. Baseline Cross-Section", desc_b), (res_p, "B. Proposed Compound Section", desc_p)]):
        ax = fig.add_subplot(gs[0, col])
        ax.set_facecolor(PAPER_BG)
        y_d, zg_d, zb_d, u_d2 = res["y"] * f_l, res["z_grid"] * f_l, res["z_bed"] * f_l, res["U2D"] * f_v
        cf = ax.contourf(y_d, zg_d, u_d2, levels=levels, cmap=cmap_vel, extend="max")
        cs = ax.contour(y_d, zg_d, u_d2, levels=levels[2::2], colors=INK_DARK, linewidths=0.55, alpha=0.65)
        ax.clabel(cs, inline=True, fontsize=7.2, fmt="%.1f", inline_spacing=8)
        ax.fill_between(y_d, -0.6 * f_l, zb_d, color="#D8D2C8", hatch="///", edgecolor="#6E665C", lw=1.0, zorder=5)
        ax.plot(y_d, zb_d, color=INK_DARK, lw=1.8, zorder=6)
        ax.axhline(res["hwl_m"] * f_l, color=ACCENT_NAVY, lw=1.5, ls="--", zorder=7)
        ax.text(y_d[0] + 0.8 * f_l, res["hwl_m"] * f_l + 0.16 * f_l, f"HWL = {res['hwl_m']*f_l:.2f} {u_l}", fontsize=8.0, fontweight="bold", color=ACCENT_NAVY, zorder=8)
        info = f"V_mean={res['v_mean_ms']*f_v:.2f} {u_v} | V_max={res['v_max_ms']*f_v:.2f} {u_v}\nFr={res['froude']:.2f} | Riprap D50={res['riprap_d50_mm']*f_d:.1f} {u_d}"
        ax.text(0.98, 0.96, info, transform=ax.transAxes, ha="right", va="top", fontsize=7.6, color=INK_DARK,
                bbox=dict(boxstyle="round,pad=0.32", facecolor="white", edgecolor=RULE_LINE, alpha=0.94), zorder=9)
        ax.set_title(f"{tag} ({desc})", fontsize=9.8, fontweight="bold", color=INK_DARK, loc="left", pad=6)
        ax.set_xlabel(f"Cross-Section Station Y ({u_l})", fontsize=8.6, color=INK_SLATE)
        ax.set_ylabel(f"Elevation ({u_l})", fontsize=8.6, color=INK_SLATE)
        ax.set_ylim(-0.4 * f_l, 6.6 * f_l)
        ax.set_xlim(float(y_d[0]), float(y_d[-1]))
        ax.grid(True, color=RULE_LINE, lw=0.6)

    cax = fig.add_axes([0.93, 0.52, 0.013, 0.32])
    cb = fig.colorbar(cf, cax=cax)
    cb.set_label(f"Local Velocity u(y,z) [{u_v}]", fontsize=8.4, color=INK_DARK)

    ax3 = fig.add_subplot(gs[1, 0])
    ax3.set_facecolor(PAPER_BG)
    ax3.plot(res_b["y"] * f_l, res_b["ud"] * f_v, color=ACCENT_RED, lw=2.1, ls="--", label=f"Baseline Ud(y) (Vmax={res_b['v_max_ms']*f_v:.2f} {u_v})")
    ax3.plot(res_p["y"] * f_l, res_p["ud"] * f_v, color=ACCENT_TEAL, lw=2.3, label=f"Proposed Ud(y) (Vmax={res_p['v_max_ms']*f_v:.2f} {u_v})")
    ax3.fill_between(res_p["y"] * f_l, 0, res_p["ud"] * f_v, color=ACCENT_TEAL, alpha=0.10)
    ax3.axhline(2.0 * f_v, color=ACCENT_GREEN, lw=1.1, ls=":", label=f"Vegetated Bank Limit ({2.0*f_v:.1f} {u_v})")
    ax3.set_title("C. Depth-Averaged Lateral Velocity Ud(y) (Shiono-Knight PDE)", fontsize=9.8, fontweight="bold", color=INK_DARK, loc="left", pad=6)
    ax3.set_xlabel(f"Station Y ({u_l})", fontsize=8.6, color=INK_SLATE)
    ax3.set_ylabel(f"Depth-Averaged Velocity ({u_v})", fontsize=8.6, color=INK_SLATE)
    ax3.grid(True, color=RULE_LINE, lw=0.6)
    ax3.legend(loc="upper right", fontsize=7.5, framealpha=0.94, edgecolor=RULE_LINE)

    ax4 = fig.add_subplot(gs[1, 1])
    ax4.set_facecolor(PAPER_BG)
    ax4.plot(res_b["y"] * f_l, res_b["tau_b"] * f_t, color=ACCENT_RED, lw=2.1, ls="--", label=f"Baseline tau_b (Max {res_b['tau_max_pa']*f_t:.1f} {u_t})")
    ax4.plot(res_p["y"] * f_l, res_p["tau_b"] * f_t, color=ACCENT_NAVY, lw=2.3, label=f"Proposed tau_b (Max {res_p['tau_max_pa']*f_t:.1f} {u_t})")
    ax4.fill_between(res_p["y"] * f_l, 0, res_p["tau_b"] * f_t, color=ACCENT_NAVY, alpha=0.10)
    ax4.axhline(60.0 * f_t, color=ACCENT_GREEN, lw=1.1, ls=":", label=f"Bio-Engineered Bench Limit ({60.0*f_t:.1f} {u_t})")
    ax4.set_title("D. Boundary Bed Shear Stress tau_b(y) & Scour Protection Check", fontsize=9.8, fontweight="bold", color=INK_DARK, loc="left", pad=6)
    ax4.set_xlabel(f"Station Y ({u_l})", fontsize=8.6, color=INK_SLATE)
    ax4.set_ylabel(f"Bed Shear Stress ({u_t})", fontsize=8.6, color=INK_SLATE)
    ax4.grid(True, color=RULE_LINE, lw=0.6)
    ax4.legend(loc="upper right", fontsize=7.5, framealpha=0.94, edgecolor=RULE_LINE)

    import textwrap
    fig.suptitle(f"CIVCALC VERIFY v5.3 HYDROCFD — 2D SHIONO-KNIGHT CROSS-SECTION VELOCITY | {project_name}", fontsize=11.6, fontweight="bold", color=INK_DARK, y=0.964)
    fig.text(
        0.5, 0.922,
        f"Design Q = {q_cms*f_q:.1f} {u_q}  |  Slope S0 = {bed_slope:.4f}  |  "
        f"HWL Drop = {(res_b['hwl_m']-res_p['hwl_m'])*f_l:.2f} {u_l}  |  Max Bed Shear: {res_b['tau_max_pa']*f_t:.1f} -> {res_p['tau_max_pa']*f_t:.1f} {u_t}",
        ha="center", fontsize=8.3, color=ACCENT_NAVY, fontweight="bold",
    )
    fig.text(0.5, 0.012, textwrap.fill(HONEST_SCOPE_BANNER, 136), ha="center", va="bottom", fontsize=6.6, color=INK_MUTED)
    plot_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(plot_path, dpi=300)
    if pdf_path is not None:
        fig.savefig(pdf_path, dpi=300)
    plt.close(fig)


def run_cross_section_2d_skm(
    q_design_cms: float = 135.0,
    bed_slope: float = 0.0022,
    baseline_section_csv: str = "",
    proposed_section_csv: str = "",
    unit_system: str = "SI",
    project_name: str = "Compound River Cross-Section Sta. 1+450",
    output_dir: str | Path | None = None,
    export_plot: bool = True,
) -> dict[str, Any]:
    """Run Shiono-Knight Method (SKM) 2D cross-section velocity isovels & bed shear comparison."""
    unit = _norm_unit(unit_system)
    if baseline_section_csv.strip():
        y_b, z_b, n_b = _parse_custom_skm_csv(baseline_section_csv)
        desc_b = "Custom Baseline Survey"
    else:
        y_b, z_b, n_b, desc_b = _build_skm_profile("baseline_silted")

    if proposed_section_csv.strip():
        y_p, z_p, n_p = _parse_custom_skm_csv(proposed_section_csv)
        desc_p = "Custom Proposed Section"
    else:
        y_p, z_p, n_p, desc_p = _build_skm_profile("proposed_compound")

    res_b = _solve_skm_section(y_b, z_b, n_b, float(q_design_cms), float(bed_slope))
    res_p = _solve_skm_section(y_p, z_p, n_p, float(q_design_cms), float(bed_slope))

    out_dir_p = Path(output_dir) if output_dir else None
    plot_path = None
    pdf_path = None
    if export_plot and out_dir_p:
        plot_path = out_dir_p / "fig_skm_2d_cross_section_plate.png"
        pdf_path = out_dir_p / "CivCalc_SKM_2D_Velocity_Plate.pdf"
        _plot_skm_plate(res_b, res_p, desc_b, desc_p, float(q_design_cms), float(bed_slope), project_name, unit, plot_path, pdf_path)

    b_clean = {k: v for k, v in res_b.items() if not isinstance(v, np.ndarray)}
    p_clean = {k: v for k, v in res_p.items() if not isinstance(v, np.ndarray)}
    metrics_si = {
        "q_design_cms": round(float(q_design_cms), 2),
        "bed_slope": float(bed_slope),
        "hwl_drop_m": round(res_b["hwl_m"] - res_p["hwl_m"], 3),
        "baseline_v_max_ms": res_b["v_max_ms"],
        "proposed_v_max_ms": res_p["v_max_ms"],
        "baseline_tau_max_pa": res_b["tau_max_pa"],
        "proposed_tau_max_pa": res_p["tau_max_pa"],
        "proposed_riprap_d50_mm": res_p["riprap_d50_mm"],
        "bank_toe_v_reduction_pct": round((1.0 - res_p["v_bank_toe_ms"] / max(res_b["v_bank_toe_ms"], 1e-4)) * 100.0, 1),
        "tau_max_reduction_pct": round((1.0 - res_p["tau_max_pa"] / max(res_b["tau_max_pa"], 1e-4)) * 100.0, 1),
    }
    metrics_us = {
        "q_design_cfs": round(metrics_si["q_design_cms"] * CMS_TO_CFS, 1),
        "bed_slope": float(bed_slope),
        "hwl_drop_ft": round(metrics_si["hwl_drop_m"] * M_TO_FT, 2),
        "baseline_v_max_fts": round(metrics_si["baseline_v_max_ms"] * MS_TO_FTS, 2),
        "proposed_v_max_fts": round(metrics_si["proposed_v_max_ms"] * MS_TO_FTS, 2),
        "baseline_tau_max_psf": round(metrics_si["baseline_tau_max_pa"] * PA_TO_PSF, 2),
        "proposed_tau_max_psf": round(metrics_si["proposed_tau_max_pa"] * PA_TO_PSF, 2),
        "proposed_riprap_d50_in": round(metrics_si["proposed_riprap_d50_mm"] * MM_TO_IN, 2),
        "bank_toe_v_reduction_pct": metrics_si["bank_toe_v_reduction_pct"],
        "tau_max_reduction_pct": metrics_si["tau_max_reduction_pct"],
    }
    return {
        "engine": "run_cross_section_2d_skm",
        "solver_mode": "Shiono-Knight Method (SKM) Implicit Lateral Momentum PDE + Prandtl-von Karman Isovels",
        "unit_system": unit,
        "project_name": project_name,
        "scope_notice": HONEST_SCOPE_BANNER,
        "metrics_si": metrics_si,
        "metrics_us": metrics_us,
        "baseline": b_clean,
        "proposed": p_clean,
        "deliverables": {
            "plot_path": str(plot_path) if plot_path else None,
            "pdf_path": str(pdf_path) if pdf_path else None,
        },
    }


# =============================================================================
# ENGINE 3: 2D D2Q9 LBM + Smagorinsky LES Vortex & WSE Screening CFD
# =============================================================================

def _build_2d_cfd_domain(
    scenario: str, nx: int, ny: int, length_m: float, width_m: float,
    bed_slope: float, upstream_wse_el: float, mean_depth_m: float,
    custom_obstacles: list[dict[str, Any]] | None = None, bend_amplitude_m: float = 0.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, str]:
    x = np.linspace(0.0, length_m, nx)
    y = np.linspace(0.0, width_m, ny)
    X, Y = np.meshgrid(x, y)
    z_us_bed = upstream_wse_el - mean_depth_m
    y_mid = 0.5 * width_m

    if custom_obstacles is not None or scenario == "custom":
        yc = y_mid + bend_amplitude_m * np.sin(math.pi * X / max(length_m, 1.0))
        half_w = 0.40 * width_m
        bank_mask = np.abs(Y - yc) > half_w
        obs_mask = np.zeros_like(bank_mask)
        for ob in (custom_obstacles or []):
            otype = str(ob.get("type", "box")).lower()
            if otype in ("cylinder", "pier", "circle"):
                cx, cy, r = float(ob.get("x", 0.3 * length_m)), float(ob.get("y", y_mid)), float(ob.get("radius", 3.0))
                obs_mask |= ((X - cx) ** 2 + (Y - cy) ** 2) <= (r ** 2)
            else:
                x0, y0 = float(ob.get("x_min", 0.3 * length_m)), float(ob.get("y_min", y_mid - 3.0))
                x1, y1 = float(ob.get("x_max", x0 + 4.0)), float(ob.get("y_max", y0 + 6.0))
                obs_mask |= (X >= x0) & (X <= x1) & (Y >= y0) & (Y <= y1)
        solid_mask = bank_mask | obs_mask
        z_bed = z_us_bed - bed_slope * X + 0.40 * ((Y - yc) / max(half_w, 1.0)) ** 2
        z_bed = np.where(bank_mask, z_us_bed - bed_slope * X + mean_depth_m + 1.5, z_bed)
        return X, Y, solid_mask, z_bed, f"Custom 2D Channel ({length_m:.0f}m x {width_m:.0f}m, {len(custom_obstacles or [])} structures)"

    if scenario == "bridge_pier_vortex":
        yc = y_mid + 2.5 * np.sin(math.pi * X / length_m)
        half_w = 0.38 * width_m
        bank_mask = np.abs(Y - yc) > half_w
        x_p, r_p = 0.28 * length_m, 0.055 * width_m
        p1 = ((X - x_p) ** 2 + (Y - (yc - 0.14 * width_m)) ** 2) <= (r_p ** 2)
        p2 = ((X - x_p) ** 2 + (Y - (yc + 0.14 * width_m)) ** 2) <= (r_p ** 2)
        solid_mask = bank_mask | p1 | p2
        z_bed = z_us_bed - bed_slope * X + 0.45 * ((Y - yc) / max(half_w, 1.0)) ** 2
        scour = -0.55 * (
            np.exp(-((X - x_p) ** 2 + (Y - (yc - 0.14 * width_m)) ** 2) / (2.0 * (1.8 * r_p) ** 2))
            + np.exp(-((X - x_p) ** 2 + (Y - (yc + 0.14 * width_m)) ** 2) / (2.0 * (1.8 * r_p) ** 2))
        )
        z_bed = np.where(bank_mask, z_us_bed - bed_slope * X + mean_depth_m + 1.4, z_bed + scour)
        return X, Y, solid_mask, z_bed, "Twin Bridge Pier Karman Vortex Street & Wake Shedding"

    if scenario == "confluence_eddy":
        ramp = 0.5 * (1.0 + np.tanh((X - 0.30 * length_m) / (0.025 * length_m)))
        half_w = (0.26 + 0.16 * ramp) * width_m
        y_bot = 0.14 * width_m
        y_top = y_bot + 2.0 * half_w
        bank_mask = (Y < y_bot) | (Y > y_top)
        z_bed = z_us_bed - bed_slope * X + 0.35 * ((Y - (y_bot + half_w)) / np.maximum(half_w, 1.0)) ** 2
        z_bed = np.where(bank_mask, z_us_bed - bed_slope * X + mean_depth_m + 1.5, z_bed)
        return X, Y, bank_mask, z_bed, "Channel Sudden Expansion & Shear-Layer Recirculation Eddy"

    # Default: spur_dike_eddy
    yc = y_mid + 0.14 * width_m * np.sin(math.pi * (X - 0.06 * length_m) / (0.88 * length_m)) * np.exp(-((X - 0.5 * length_m) / (0.42 * length_m)) ** 2)
    half_w = 0.33 * width_m
    bank_mask = np.abs(Y - yc) > half_w
    dikes = np.zeros_like(bank_mask)
    for frac in (0.30, 0.45, 0.60):
        xd = frac * length_m
        ycd = y_mid + 0.14 * width_m * math.sin(math.pi * (xd - 0.06 * length_m) / (0.88 * length_m)) * math.exp(-((xd - 0.5 * length_m) / (0.42 * length_m)) ** 2)
        y_top_bank = ycd + half_w
        dike_len = 0.24 * (2.0 * half_w)
        dike_w = max(length_m / nx * 2.2, 2.0)
        dikes |= (np.abs(X - xd) <= 0.5 * dike_w) & (Y >= y_top_bank - dike_len) & (Y <= y_top_bank + 2.0)
    solid_mask = bank_mask | dikes
    z_bed = z_us_bed - bed_slope * X + 0.55 * ((Y - yc) / max(half_w, 1.0)) ** 2
    z_bed -= 0.30 * np.exp(-((Y - (yc + 0.45 * half_w)) / (0.35 * half_w)) ** 2) * np.exp(-((X - 0.5 * length_m) / (0.30 * length_m)) ** 2)
    z_bed = np.where(bank_mask, z_us_bed - bed_slope * X + mean_depth_m + 1.5, z_bed)
    return X, Y, solid_mask, z_bed, "River Bend Outer-Bank Spur Dike Array & Inter-Groin Eddies"


def _feq_d2q9(rho: np.ndarray, ux: np.ndarray, uy: np.ndarray) -> np.ndarray:
    u2 = ux * ux + uy * uy
    feq = np.empty((9, rho.shape[0], rho.shape[1]), dtype=np.float64)
    for i in range(9):
        cu = _CX2[i] * ux + _CY2[i] * uy
        feq[i] = _W2[i] * rho * (1.0 + 3.0 * cu + 4.5 * cu * cu - 1.5 * u2)
    return feq


def _run_lbm_les_d2q9(
    solid_mask: np.ndarray, u_inlet_phys: float, dx_m: float, mean_depth_m: float,
    manning_n: float = 0.026, n_steps: int = 900, cs_smagorinsky: float = 0.14,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    ny, nx = solid_mask.shape
    fluid = ~solid_mask
    u_lb = 0.095
    vel_scale = u_inlet_phys / u_lb
    tau0 = 3.0 * 0.0085 + 0.5
    dt_phys = dx_m / max(vel_scale, 1e-4)
    cf_phys = G_ACCEL * (manning_n ** 2) / max(mean_depth_m, 0.3) ** (1.0 / 3.0)
    drag_coeff_lb = min(0.018, cf_phys * vel_scale * dt_phys / max(mean_depth_m, 0.5))

    ux0 = np.zeros(ny, dtype=np.float64)
    if np.any(fluid[:, 0]):
        idx_f = np.where(fluid[:, 0])[0]
        yn = np.linspace(-1.0, 1.0, len(idx_f))
        prof = u_lb * (1.0 - 0.18 * (yn ** 4))
        prof *= u_lb / max(float(np.mean(prof)), 1e-6)
        ux0[idx_f] = prof

    rho = np.ones((ny, nx), dtype=np.float64)
    ux = np.where(fluid, u_lb * 0.85, 0.0)
    yy, xx = np.mgrid[0:ny, 0:nx]
    uy = np.where(fluid, 0.0015 * u_lb * np.sin(2.0 * math.pi * yy / max(ny * 0.35, 1.0)) * np.exp(-((xx - nx * 0.25) / 10.0) ** 2), 0.0)
    f = _feq_d2q9(rho, ux, uy)

    for _ in range(n_steps):
        rho = np.clip(np.sum(f, axis=0), 0.85, 1.15)
        ux = (f[1] - f[3] + f[5] - f[6] - f[7] + f[8]) / rho
        uy = (f[2] - f[4] + f[5] + f[6] - f[7] - f[8]) / rho
        damp = 1.0 / (1.0 + drag_coeff_lb * np.sqrt(ux * ux + uy * uy))
        ux = np.where(fluid, ux * damp, 0.0)
        uy = np.where(fluid, uy * damp, 0.0)
        ux[:, 0], uy[:, 0], rho[:, 0] = ux0, 0.0, 1.0 + 0.02 * (ux0 / max(u_lb, 1e-4))
        ux[:, -1], uy[:, -1], rho[:, -1] = ux[:, -2], uy[:, -2], 1.0

        feq = _feq_d2q9(rho, ux, uy)
        fneq = f - feq
        pi_xx = fneq[1] + fneq[3] + fneq[5] + fneq[6] + fneq[7] + fneq[8]
        pi_yy = fneq[2] + fneq[4] + fneq[5] + fneq[6] + fneq[7] + fneq[8]
        pi_xy = fneq[5] - fneq[6] + fneq[7] - fneq[8]
        pi_mag = np.sqrt(2.0 * (pi_xx * pi_xx + pi_yy * pi_yy + 2.0 * pi_xy * pi_xy))
        tau_eff = 0.5 * (tau0 + np.sqrt(tau0 * tau0 + 18.0 * (cs_smagorinsky ** 2) * pi_mag / rho))
        omega = 1.0 / np.clip(tau_eff, 0.515, 1.95)
        f_post = f - omega[None, :, :] * fneq
        f_post[:, :, 0] = feq[:, :, 0]
        for i in range(9):
            f_post[i, solid_mask] = f[_OPP2[i], solid_mask]
        for i in range(9):
            f[i] = np.roll(np.roll(f_post[i], int(_CY2[i]), axis=0), int(_CX2[i]), axis=1)
        f[:, :, -1] = f[:, :, -2]

    rho = np.clip(np.sum(f, axis=0), 0.85, 1.15)
    ux = np.where(fluid, (f[1] - f[3] + f[5] - f[6] - f[7] + f[8]) / rho, 0.0)
    uy = np.where(fluid, (f[2] - f[4] + f[5] + f[6] - f[7] - f[8]) / rho, 0.0)
    dp_head_m = np.where(fluid, ((vel_scale ** 2) / G_ACCEL) * (rho - 1.0) / 3.0, np.nan)
    return ux * vel_scale, uy * vel_scale, dp_head_m


def _export_2d_vtk(
    vtk_path: Path, X: np.ndarray, Y: np.ndarray, z_bed: np.ndarray, wse: np.ndarray,
    u: np.ndarray, v: np.ndarray, vorticity: np.ndarray, q_crit: np.ndarray,
) -> None:
    ny, nx = X.shape
    npts = nx * ny
    lines = [
        "# vtk DataFile Version 3.0",
        "CivCalc Verify v5.3 HydroCFD 2D D2Q9 LBM-LES Screening Simulation",
        "ASCII",
        "DATASET STRUCTURED_GRID",
        f"DIMENSIONS {nx} {ny} 1",
        f"POINTS {npts} float",
    ]
    zc = np.nan_to_num(z_bed, nan=0.0)
    lines.extend(f"{X[j, i]:.3f} {Y[j, i]:.3f} {zc[j, i]:.3f}" for j in range(ny) for i in range(nx))
    lines.append(f"POINT_DATA {npts}")
    for name, arr in [
        ("Bed_Elevation_m", z_bed), ("Water_Surface_Elevation_m", wse),
        ("Speed_m_s", np.sqrt(u * u + v * v)), ("Vorticity_1_s", vorticity), ("Q_Criterion", q_crit),
    ]:
        cl = np.nan_to_num(arr, nan=0.0)
        lines.append(f"SCALARS {name} float 1")
        lines.append("LOOKUP_TABLE default")
        lines.extend(f"{cl[j, i]:.5f}" for j in range(ny) for i in range(nx))
    lines.append("VECTORS Velocity_m_s float")
    uc, vc = np.nan_to_num(u, nan=0.0), np.nan_to_num(v, nan=0.0)
    lines.extend(f"{uc[j, i]:.4f} {vc[j, i]:.4f} 0.0000" for j in range(ny) for i in range(nx))
    vtk_path.parent.mkdir(parents=True, exist_ok=True)
    vtk_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _export_2d_csv(
    csv_path: Path, X: np.ndarray, Y: np.ndarray, solid_mask: np.ndarray,
    z_bed: np.ndarray, wse: np.ndarray, u: np.ndarray, v: np.ndarray, vorticity: np.ndarray,
) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    ny, nx = X.shape
    stride_x, stride_y = max(1, nx // 42), max(1, ny // 18)
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["x_m", "y_m", "is_solid", "z_bed_m", "wse_m", "u_ms", "v_ms", "speed_ms", "vorticity_1_s"])
        for j in range(0, ny, stride_y):
            for i in range(0, nx, stride_x):
                sol = int(solid_mask[j, i])
                spd = 0.0 if sol else math.hypot(float(u[j, i]), float(v[j, i]))
                w.writerow([
                    round(float(X[j, i]), 2), round(float(Y[j, i]), 2), sol,
                    round(float(np.nan_to_num(z_bed[j, i])), 3),
                    "" if sol else round(float(np.nan_to_num(wse[j, i])), 3),
                    round(float(u[j, i]), 3), round(float(v[j, i]), 3),
                    round(spd, 3), "" if sol else round(float(np.nan_to_num(vorticity[j, i])), 4),
                ])


def _plot_2d_cfd_plate(
    X: np.ndarray, Y: np.ndarray, solid_mask: np.ndarray, z_bed: np.ndarray, wse: np.ndarray,
    u: np.ndarray, v: np.ndarray, speed: np.ndarray, vorticity: np.ndarray, q_crit: np.ndarray,
    vortex_centers: list[dict[str, Any]], desc: str, project_name: str,
    u_inlet_ms: float, v_max: float, recirc_area_m2: float, unit_system: str,
    plot_path: Path, pdf_path: Path | None = None,
) -> None:
    """Swiss Technical Drafting 3-panel 300 DPI 2D CFD Plate — zero bed/WSE contour label collisions."""
    plt = _load_mpl()
    if plt is None:
        return
    from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

    is_us = unit_system == "US"
    f_l, f_v, f_a = (M_TO_FT, MS_TO_FTS, M2_TO_FT2) if is_us else (1.0, 1.0, 1.0)
    u_l, u_v, u_a = ("ft", "ft/s", "ft2") if is_us else ("m", "m/s", "m2")

    Xd, Yd = X * f_l, Y * f_l
    spd_d = speed * f_v
    wse_d = wse * f_l
    bed_d = np.where(solid_mask, np.nan, z_bed * f_l)
    land_vis = np.where(solid_mask, 1.0, np.nan)
    u_plot = np.where(solid_mask, np.nan, u * f_v)
    v_plot = np.where(solid_mask, np.nan, v * f_v)
    lx, ly = float(Xd[0, -1]), float(Yd[-1, 0])
    vmax_d = max(v_max * f_v, 0.5)

    fig = plt.figure(figsize=(13.8, 10.2), dpi=300, facecolor="white")
    gs = fig.add_gridspec(3, 1, height_ratios=[1.0, 1.0, 1.0], hspace=0.34, left=0.058, right=0.89, top=0.875, bottom=0.068)
    cmap_vel = LinearSegmentedColormap.from_list("inlux_cfd2d", ["#F1F5F9", "#93C5FD", "#0F766E", "#1E3A5F", "#D97706", "#B91C1C"])

    # Panel 1: Velocity Magnitude + Clean WSE Contours (NO overlapping bed clabels — bed shown as quiet dashed terrain lines!)
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.set_facecolor(SURFACE_ALT)
    cf1 = ax1.contourf(Xd, Yd, spd_d, levels=np.linspace(0.0, vmax_d * 1.02, 18), cmap=cmap_vel, extend="max")
    # Quiet terrain elevation contour lines (unlabelled dashed sepia so they NEVER collide with WSE labels!)
    ax1.contour(Xd, Yd, bed_d, levels=6, colors="#7C5E3C", linewidths=0.65, linestyles="--", alpha=0.50, zorder=3)
    # Crisp, widely spaced Water Surface Elevation contours with manual clean spacing (inline_spacing=18)
    wse_min, wse_max = float(np.nanmin(wse_d)), float(np.nanmax(wse_d))
    wse_levels = np.linspace(wse_min + 0.08 * (wse_max - wse_min), wse_max - 0.08 * (wse_max - wse_min), 6) if (wse_max - wse_min) > 1e-4 else 5
    cs_wse = ax1.contour(Xd, Yd, wse_d, levels=wse_levels, colors="#FFFFFF", linewidths=1.35, zorder=4)
    lbls = ax1.clabel(cs_wse, inline=True, inline_spacing=18, fontsize=7.8, fmt=f"WSE %.2f {u_l}")
    for lb in lbls:
        lb.set_fontweight("bold")
        lb.set_bbox(dict(boxstyle="round,pad=0.14", facecolor="#0E1014", edgecolor="none", alpha=0.72))
        lb.set_color("#FFFFFF")

    ax1.contourf(Xd, Yd, land_vis, levels=[0.5, 1.5], colors=[SOLID_FILL], zorder=5)
    ax1.contour(Xd, Yd, solid_mask.astype(float), levels=[0.5], colors=[INK_DARK], linewidths=1.4, zorder=6)
    ax1.set_title(f"A. 2D Velocity Magnitude |V| ({u_v}) + Water Surface Elevation Contours (White) + Bed Topography (Dashed)", fontsize=9.8, fontweight="bold", color=INK_DARK, loc="left", pad=6)
    ax1.set_ylabel(f"Y ({u_l})", fontsize=8.6, color=INK_SLATE)
    ax1.set_xlim(0, lx); ax1.set_ylim(0, ly); ax1.set_aspect("equal", adjustable="box")

    cax1 = fig.add_axes([0.908, 0.645, 0.013, 0.22])
    cb1 = fig.colorbar(cf1, cax=cax1)
    cb1.set_label(f"Speed |V| ({u_v})", fontsize=8.3, color=INK_DARK)

    # Panel 2: High-Density Streamlines + Clean Velocity Vectors
    ax2 = fig.add_subplot(gs[1, 0])
    ax2.set_facecolor(SURFACE_ALT)
    ax2.contourf(Xd, Yd, spd_d, levels=np.linspace(0.0, vmax_d * 1.02, 16), cmap=cmap_vel, alpha=0.38)
    ax2.contourf(Xd, Yd, land_vis, levels=[0.5, 1.5], colors=[SOLID_FILL], zorder=4)
    ax2.contour(Xd, Yd, solid_mask.astype(float), levels=[0.5], colors=[INK_DARK], linewidths=1.4, zorder=5)
    spd_clean = np.nan_to_num(spd_d, nan=0.0)
    lw_s = 0.60 + 1.25 * (spd_clean / max(vmax_d, 1e-4))
    ax2.streamplot(Xd[0, :], Yd[:, 0], u_plot, v_plot, color=INK_DARK, linewidth=lw_s, density=1.45, arrowsize=0.80, arrowstyle="->", zorder=6)
    sx, sy = max(4, X.shape[1] // 22), max(2, X.shape[0] // 16)
    ax2.quiver(Xd[::sy, ::sx], Yd[::sy, ::sx], u_plot[::sy, ::sx], v_plot[::sy, ::sx], color=ACCENT_RED, scale=vmax_d * 22.0, width=0.0018, headwidth=3.5, alpha=0.78, zorder=7)
    ax2.set_title("B. Velocity Vectors (Red) + Continuous Streamlines (Recirculation & Wake Separation Zones)", fontsize=9.8, fontweight="bold", color=INK_DARK, loc="left", pad=6)
    ax2.set_ylabel(f"Y ({u_l})", fontsize=8.6, color=INK_SLATE)
    ax2.set_xlim(0, lx); ax2.set_ylim(0, ly); ax2.set_aspect("equal", adjustable="box")

    # Panel 3: Vorticity omega_z + Q-Criterion Vortex Cores
    ax3 = fig.add_subplot(gs[2, 0])
    ax3.set_facecolor(PAPER_BG)
    vlim = max(0.18, float(np.nanpercentile(np.abs(vorticity), 98.5)))
    norm_v = TwoSlopeNorm(vmin=-vlim, vcenter=0.0, vmax=vlim)
    cf3 = ax3.contourf(Xd, Yd, vorticity, levels=np.linspace(-vlim, vlim, 21), cmap="RdBu_r", norm=norm_v, extend="both")
    q_pos_level = max(0.008, float(np.nanpercentile(q_crit[~solid_mask], 95.5)))
    ax3.contour(Xd, Yd, np.nan_to_num(q_crit, nan=0.0), levels=[q_pos_level], colors=[INK_DARK], linewidths=1.2, zorder=5)
    ax3.contourf(Xd, Yd, land_vis, levels=[0.5, 1.5], colors=[SOLID_FILL], zorder=6)
    ax3.contour(Xd, Yd, solid_mask.astype(float), levels=[0.5], colors=[INK_DARK], linewidths=1.4, zorder=7)
    for idx_v, vc in enumerate(vortex_centers, 1):
        vx_d, vy_d = vc["x_m"] * f_l, vc["y_m"] * f_l
        ax3.scatter([vx_d], [vy_d], s=42, c="#FACC15", edgecolors=INK_DARK, linewidths=1.0, zorder=9)
        ax3.annotate(
            f"V{idx_v}", xy=(vx_d, vy_d), xytext=(6, 6), textcoords="offset points",
            fontsize=7.8, fontweight="bold", color=INK_DARK,
            bbox=dict(boxstyle="round,pad=0.14", facecolor="#FEF08A", edgecolor=INK_DARK, lw=0.6), zorder=10,
        )
    ax3.set_title("C. LES Vorticity Field omega_z (Red=CCW, Blue=CW) + Hunt Q-Criterion Vortex Cores (V1-V6)", fontsize=9.8, fontweight="bold", color=INK_DARK, loc="left", pad=6)
    ax3.set_xlabel(f"Longitudinal Channel Distance X ({u_l})", fontsize=8.8, color=INK_SLATE)
    ax3.set_ylabel(f"Y ({u_l})", fontsize=8.6, color=INK_SLATE)
    ax3.set_xlim(0, lx); ax3.set_ylim(0, ly); ax3.set_aspect("equal", adjustable="box")

    cax3 = fig.add_axes([0.908, 0.068, 0.013, 0.22])
    cb3 = fig.colorbar(cf3, cax=cax3)
    cb3.set_label("Vorticity omega_z (1/s)", fontsize=8.3, color=INK_DARK)

    import textwrap
    fig.suptitle(f"CIVCALC VERIFY v5.3 HYDROCFD — 2D D2Q9 LBM-LES VORTEX SCREENING | {project_name}", fontsize=11.6, fontweight="bold", color=INK_DARK, y=0.964)
    fig.text(
        0.5, 0.922,
        f"{desc}  |  Inlet V0 = {u_inlet_ms*f_v:.2f} {u_v}, Peak Vmax = {v_max*f_v:.2f} {u_v}  |  "
        f"Vortex Cores: {len(vortex_centers)}, Eddy Area: {recirc_area_m2*f_a:.1f} {u_a}  |  ParaView .vtk",
        ha="center", fontsize=8.2, color=ACCENT_NAVY, fontweight="bold",
    )
    fig.text(0.5, 0.010, textwrap.fill(HONEST_SCOPE_BANNER, 138), ha="center", va="bottom", fontsize=6.6, color=INK_MUTED)
    plot_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(plot_path, dpi=300)
    if pdf_path is not None:
        fig.savefig(pdf_path, dpi=300)
    plt.close(fig)


def run_cfd_2d_lbm_les(
    scenario: str = "spur_dike_eddy",
    length_m: float = 180.0,
    width_m: float = 60.0,
    upstream_wse_el: float = 6.20,
    mean_depth_m: float = 3.20,
    u_inlet_ms: float = 2.35,
    design_q_cms: float | None = None,
    bed_slope: float = 0.0020,
    manning_n: float = 0.026,
    custom_obstacles: list[dict[str, Any]] | None = None,
    bend_amplitude_m: float = 0.0,
    nx: int = 180,
    ny: int = 60,
    n_steps: int = 900,
    cloud_safe_cap: bool = False,
    unit_system: str = "SI",
    project_name: str = "River Bend Spur Dike 2D Hydraulic Screening",
    output_dir: str | Path | None = None,
    export_plot: bool = True,
) -> dict[str, Any]:
    """Run 2D D2Q9 LBM + Smagorinsky LES screening simulation with optional ParaView .vtk, CSV & 300 DPI plate."""
    unit = _norm_unit(unit_system)
    if design_q_cms is not None and float(design_q_cms) > 0:
        eff_w = max(float(width_m) * 0.72, 2.0)
        u_inlet_ms = round(min(max(float(design_q_cms) / (eff_w * max(float(mean_depth_m), 0.3)), 0.35), 6.5), 3)

    nx_use = max(36, int(nx))
    ny_use = max(18, int(ny))
    steps_use = max(40, int(n_steps))
    if cloud_safe_cap:
        nx_use = min(nx_use, CLOUD_2D_MAX_NX)
        ny_use = min(ny_use, CLOUD_2D_MAX_NY)
        steps_use = min(steps_use, CLOUD_2D_MAX_STEPS)

    dx_m = float(length_m) / (nx_use - 1)
    dy_m = float(width_m) / (ny_use - 1)
    X, Y, solid_mask, z_bed, desc = _build_2d_cfd_domain(
        scenario=scenario, nx=nx_use, ny=ny_use, length_m=float(length_m), width_m=float(width_m),
        bed_slope=float(bed_slope), upstream_wse_el=float(upstream_wse_el), mean_depth_m=float(mean_depth_m),
        custom_obstacles=custom_obstacles, bend_amplitude_m=float(bend_amplitude_m),
    )
    fluid = ~solid_mask
    u, v, dp_head_m = _run_lbm_les_d2q9(
        solid_mask=solid_mask, u_inlet_phys=float(u_inlet_ms), dx_m=dx_m,
        mean_depth_m=float(mean_depth_m), manning_n=float(manning_n), n_steps=steps_use,
    )

    u_f = np.where(fluid, gaussian_filter(u, sigma=0.55), 0.0)
    v_f = np.where(fluid, gaussian_filter(v, sigma=0.55), 0.0)
    speed = np.where(fluid, np.sqrt(u_f * u_f + v_f * v_f), np.nan)
    du_dy, du_dx = np.gradient(u_f, dy_m, dx_m)
    dv_dy, dv_dx = np.gradient(v_f, dy_m, dx_m)
    vorticity = np.where(fluid, dv_dx - du_dy, np.nan)
    q_crit = np.where(fluid, -0.5 * (du_dx ** 2 + dv_dy ** 2 + 2.0 * du_dy * dv_dx), np.nan)
    wse = np.where(fluid, float(upstream_wse_el) - float(bed_slope) * X + np.nan_to_num(dp_head_m, nan=0.0), np.nan)
    wse = np.where(fluid, gaussian_filter(np.nan_to_num(wse, nan=float(upstream_wse_el)), sigma=1.1), np.nan)

    q_clean = np.nan_to_num(q_crit, nan=-1.0)
    q_thresh = max(0.008, float(np.nanpercentile(q_crit[fluid], 95.5)))
    vortex_mask = fluid & (q_clean > q_thresh)
    vortex_area_m2 = round(float(np.sum(vortex_mask) * dx_m * dy_m), 1)

    vortex_centers: list[dict[str, Any]] = []
    q_work = np.where(vortex_mask, q_clean, -1.0)
    for _ in range(6):
        jm, im = divmod(int(np.argmax(q_work)), nx_use)
        if q_work[jm, im] <= q_thresh:
            break
        vx, vy = float(X[jm, im]), float(Y[jm, im])
        vort_val = float(vorticity[jm, im])
        vortex_centers.append({
            "x_m": round(vx, 1), "y_m": round(vy, 1),
            "x_ft": round(vx * M_TO_FT, 1), "y_ft": round(vy * M_TO_FT, 1),
            "vorticity_1_s": round(vort_val, 3), "q_criterion": round(float(q_work[jm, im]), 4),
            "rotation": "CCW" if vort_val > 0 else "CW",
        })
        q_work = np.where(((X - vx) ** 2 + (Y - vy) ** 2) < 14.0 ** 2, -1.0, q_work)

    recirc_area_m2 = round(float(np.sum(fluid & (u_f < -0.02)) * dx_m * dy_m), 1)
    v_max = round(float(np.nanmax(speed)), 2)
    v_mean = round(float(np.nanmean(speed)), 2)
    max_abs_vort = round(float(np.nanmax(np.abs(vorticity))), 3)
    wse_us = round(float(np.nanmax(wse)), 3)
    wse_ds = round(float(np.nanmin(wse)), 3)

    # Mass conservation check: inlet vs outlet integrated unit flux (fluid columns)
    q_in_flux = float(np.sum(np.where(fluid[:, 1], u_f[:, 1], 0.0)) * dy_m * float(mean_depth_m))
    q_out_flux = float(np.sum(np.where(fluid[:, -2], u_f[:, -2], 0.0)) * dy_m * float(mean_depth_m))
    mass_bal_err_pct = round(abs(q_out_flux - q_in_flux) / max(abs(q_in_flux), 1e-4) * 100.0, 2)

    out_dir_p = Path(output_dir) if output_dir else None
    plot_path = pdf_path = vtk_path = csv_path = None
    if out_dir_p:
        out_dir_p.mkdir(parents=True, exist_ok=True)
        vtk_path = out_dir_p / f"cfd_2d_lbm_les_{scenario}.vtk"
        csv_path = out_dir_p / f"cfd_2d_lbm_les_{scenario}.csv"
        _export_2d_vtk(vtk_path, X, Y, z_bed, wse, u_f, v_f, vorticity, q_crit)
        _export_2d_csv(csv_path, X, Y, solid_mask, z_bed, wse, u_f, v_f, vorticity)
        if export_plot:
            plot_path = out_dir_p / f"fig_cfd_2d_les_{scenario}.png"
            pdf_path = out_dir_p / f"CivCalc_CFD_2D_{scenario}_Plate.pdf"
            _plot_2d_cfd_plate(
                X, Y, solid_mask, z_bed, wse, u_f, v_f, speed, vorticity, q_crit,
                vortex_centers, desc, project_name, float(u_inlet_ms), v_max, recirc_area_m2,
                unit, plot_path, pdf_path,
            )

    metrics_si = {
        "upstream_wse_el_m": wse_us, "downstream_wse_el_m": wse_ds,
        "head_loss_m": round(wse_us - wse_ds, 3), "v_inlet_ms": float(u_inlet_ms),
        "v_mean_ms": v_mean, "v_max_ms": v_max, "max_abs_vorticity_1_s": max_abs_vort,
        "vortex_core_count": len(vortex_centers), "vortex_zone_area_m2": vortex_area_m2,
        "recirculation_reverse_flow_area_m2": recirc_area_m2,
        "mass_balance_diff_pct": mass_bal_err_pct,
    }
    metrics_us = {
        "upstream_wse_el_ft": round(wse_us * M_TO_FT, 2), "downstream_wse_el_ft": round(wse_ds * M_TO_FT, 2),
        "head_loss_ft": round((wse_us - wse_ds) * M_TO_FT, 2), "v_inlet_fts": round(float(u_inlet_ms) * MS_TO_FTS, 2),
        "v_mean_fts": round(v_mean * MS_TO_FTS, 2), "v_max_fts": round(v_max * MS_TO_FTS, 2),
        "max_abs_vorticity_1_s": max_abs_vort, "vortex_core_count": len(vortex_centers),
        "vortex_zone_area_ft2": round(vortex_area_m2 * M2_TO_FT2, 1),
        "recirculation_reverse_flow_area_ft2": round(recirc_area_m2 * M2_TO_FT2, 1),
        "mass_balance_diff_pct": mass_bal_err_pct,
    }
    return {
        "engine": "run_cfd_2d_lbm_les",
        "solver_mode": "2D D2Q9 Lattice Boltzmann Method (LBM) + Smagorinsky LES (Cs=0.14) + Manning Bed Drag",
        "scenario": scenario,
        "scenario_desc": desc,
        "unit_system": unit,
        "project_name": project_name,
        "cloud_safe_cap_applied": bool(cloud_safe_cap),
        "grid": f"{nx_use} x {ny_use} ({steps_use} steps; dx={dx_m:.2f}m, dy={dy_m:.2f}m)",
        "scope_notice": HONEST_SCOPE_BANNER,
        "metrics_si": metrics_si,
        "metrics_us": metrics_us,
        "vortex_cores": vortex_centers,
        "deliverables": {
            "plot_path": str(plot_path) if plot_path else None,
            "pdf_path": str(pdf_path) if pdf_path else None,
            "vtk_path": str(vtk_path) if vtk_path else None,
            "csv_path": str(csv_path) if csv_path else None,
        },
    }


# =============================================================================
# ENGINE 4: 3D D3Q19 LBM + Smagorinsky LES + ParaView 3D .vtk + OpenFOAM .zip
# =============================================================================

def _build_3d_hydraulic_domain(
    scenario: str, nx: int, ny: int, nz: int, lx: float, ly: float, lz: float,
    custom_obstacles: list[dict[str, Any]] | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, str]:
    x = np.linspace(0.0, lx, nx)
    y = np.linspace(0.0, ly, ny)
    z = np.linspace(0.0, lz, nz)
    Z, Y, X = np.meshgrid(z, y, x, indexing="ij")
    solid = np.zeros((nz, ny, nx), dtype=bool)
    solid[0, :, :] = True
    solid[:, 0, :] = True
    solid[:, -1, :] = True

    if custom_obstacles is not None or scenario == "custom":
        for ob in (custom_obstacles or []):
            otype = str(ob.get("type", "box")).lower()
            z0, z1 = float(ob.get("z_min", 0.0)), float(ob.get("z_max", lz))
            if otype in ("cylinder", "pier", "circle"):
                cx, cy, r = float(ob.get("x", 0.3 * lx)), float(ob.get("y", 0.5 * ly)), float(ob.get("radius", 0.10 * ly))
                solid |= (((X - cx) ** 2 + (Y - cy) ** 2) <= (r ** 2)) & (Z >= z0) & (Z <= z1)
            elif otype == "weir":
                x0, x1 = float(ob.get("x_min", 0.0)), float(ob.get("x_max", 0.28 * lx))
                h_c = float(ob.get("crest_height_m", 0.45 * lz))
                solid |= (X >= x0) & (X <= x1) & (Z <= h_c)
            else:
                x0, y0 = float(ob.get("x_min", 0.3 * lx)), float(ob.get("y_min", 0.4 * ly))
                x1, y1 = float(ob.get("x_max", x0 + 3.0)), float(ob.get("y_max", 0.6 * ly))
                solid |= (X >= x0) & (X <= x1) & (Y >= y0) & (Y <= y1) & (Z >= z0) & (Z <= z1)
        return X, Y, Z, solid, f"Custom 3D Hydraulic Domain ({lx:.0f}m x {ly:.0f}m x {lz:.1f}m, {len(custom_obstacles or [])} obstacles)"

    if scenario == "drop_structure_3d_stilling":
        weir = (X <= 0.28 * lx) & (Z <= 0.48 * lz)
        sill = (X >= 0.70 * lx) & (X <= 0.75 * lx) & (Z <= 0.22 * lz)
        b1 = (np.abs(X - 0.50 * lx) <= 0.035 * lx) & (np.abs(Y - 0.34 * ly) <= 0.08 * ly) & (Z <= 0.30 * lz)
        b2 = (np.abs(X - 0.50 * lx) <= 0.035 * lx) & (np.abs(Y - 0.66 * ly) <= 0.08 * ly) & (Z <= 0.30 * lz)
        solid |= weir | sill | b1 | b2
        return X, Y, Z, solid, "Drop Structure & USBR Stilling Basin Baffle-Block 3D Roller"

    if scenario == "culvert_intake_3d_vortex":
        wing = (X >= 0.32 * lx) & ((Y <= 0.22 * ly) | (Y >= 0.78 * ly))
        roof = (X >= 0.32 * lx) & (Z >= 0.72 * lz)
        divider = (X >= 0.38 * lx) & (np.abs(Y - 0.50 * ly) <= 0.045 * ly)
        solid |= wing | roof | divider
        return X, Y, Z, solid, "Twin Box Culvert Submerged Intake Contraction & Helical Vortex"

    # Default: bridge_pier_3d_scour
    xp, yp = 0.30 * lx, 0.50 * ly
    r_pier, r_foot = 0.115 * ly, 0.165 * ly
    pier = ((X - xp) ** 2 + (Y - yp) ** 2) <= (r_pier ** 2)
    footing = (((X - xp) ** 2 + (Y - yp) ** 2) <= (r_foot ** 2)) & (Z <= 0.20 * lz)
    solid |= pier | footing
    return X, Y, Z, solid, "Bridge Pier & Pedestal 3D Horseshoe Vortex & Local Scour Hotspot"


def _feq_d3q19(rho: np.ndarray, ux: np.ndarray, uy: np.ndarray, uz: np.ndarray) -> np.ndarray:
    u2 = ux * ux + uy * uy + uz * uz
    feq = np.empty((19, rho.shape[0], rho.shape[1], rho.shape[2]), dtype=np.float64)
    for i in range(19):
        cu = _EX3[i] * ux + _EY3[i] * uy + _EZ3[i] * uz
        feq[i] = _W3[i] * rho * (1.0 + 3.0 * cu + 4.5 * cu * cu - 1.5 * u2)
    return feq


def _run_d3q19_lbm_les(
    solid: np.ndarray, u_inlet_phys: float, n_steps: int = 180, cs_smag: float = 0.15
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    nz, ny, nx = solid.shape
    fluid = ~solid
    u_lb = 0.085
    vel_scale = u_inlet_phys / u_lb
    tau0 = 3.0 * 0.012 + 0.5

    inlet_fluid = fluid[:, :, 0]
    z_norm = np.linspace(0.0, 1.0, nz)[:, None]
    y_norm = np.linspace(-1.0, 1.0, ny)[None, :]
    prof = u_lb * (np.maximum(z_norm, 0.05) ** (1.0 / 6.0)) * (1.0 - 0.25 * (y_norm ** 4))
    ux0 = np.where(inlet_fluid, prof, 0.0)
    if np.any(inlet_fluid):
        ux0[inlet_fluid] *= u_lb / max(float(np.mean(ux0[inlet_fluid])), 1e-6)

    rho = np.ones((nz, ny, nx), dtype=np.float64)
    ux = np.where(fluid, u_lb * 0.75, 0.0)
    _, yy, xx = np.mgrid[0:nz, 0:ny, 0:nx]
    uy = np.where(fluid, 0.002 * u_lb * np.sin(2.0 * math.pi * yy / max(ny * 0.5, 1.0)) * np.exp(-((xx - nx * 0.22) / 5.0) ** 2), 0.0)
    uz = np.zeros((nz, ny, nx), dtype=np.float64)
    f = _feq_d3q19(rho, ux, uy, uz)

    for _ in range(n_steps):
        rho = np.clip(np.sum(f, axis=0), 0.85, 1.15)
        ux = (f[1] - f[2] + f[7] - f[8] + f[9] - f[10] + f[11] - f[12] + f[13] - f[14]) / rho
        uy = (f[3] - f[4] + f[7] - f[8] - f[9] + f[10] + f[15] - f[16] + f[17] - f[18]) / rho
        uz = (f[5] - f[6] + f[11] - f[12] - f[13] + f[14] + f[15] - f[16] - f[17] + f[18]) / rho

        ux[:, :, 0], uy[:, :, 0], uz[:, :, 0] = ux0, 0.0, 0.0
        rho[:, :, 0] = 1.0 + 0.015 * (ux0 / max(u_lb, 1e-4))
        ux[:, :, -1], uy[:, :, -1], uz[:, :, -1], rho[:, :, -1] = ux[:, :, -2], uy[:, :, -2], uz[:, :, -2], 1.0
        uz[-1, :, :], ux[-1, :, :], uy[-1, :, :] = 0.0, ux[-2, :, :], uy[-2, :, :]
        ux[solid], uy[solid], uz[solid] = 0.0, 0.0, 0.0

        feq = _feq_d3q19(rho, ux, uy, uz)
        fneq = f - feq
        pi_xx = fneq[1] + fneq[2] + fneq[7] + fneq[8] + fneq[9] + fneq[10] + fneq[11] + fneq[12] + fneq[13] + fneq[14]
        pi_yy = fneq[3] + fneq[4] + fneq[7] + fneq[8] + fneq[9] + fneq[10] + fneq[15] + fneq[16] + fneq[17] + fneq[18]
        pi_zz = fneq[5] + fneq[6] + fneq[11] + fneq[12] + fneq[13] + fneq[14] + fneq[15] + fneq[16] + fneq[17] + fneq[18]
        pi_xy = fneq[7] + fneq[8] - fneq[9] - fneq[10]
        pi_xz = fneq[11] + fneq[12] - fneq[13] - fneq[14]
        pi_yz = fneq[15] + fneq[16] - fneq[17] - fneq[18]
        pi_mag = np.sqrt(2.0 * (pi_xx**2 + pi_yy**2 + pi_zz**2 + 2.0 * (pi_xy**2 + pi_xz**2 + pi_yz**2)))
        tau_eff = 0.5 * (tau0 + np.sqrt(tau0 * tau0 + 18.0 * (cs_smag ** 2) * pi_mag / rho))
        omega = 1.0 / np.clip(tau_eff, 0.52, 1.92)
        f_post = f - omega[None, :, :, :] * fneq
        f_post[:, :, :, 0] = feq[:, :, :, 0]
        for i in range(19):
            f_post[i, solid] = f[_OPP3[i], solid]
        for i in range(19):
            tmp = f_post[i]
            if _EZ3[i] != 0:
                tmp = np.roll(tmp, int(_EZ3[i]), axis=0)
            if _EY3[i] != 0:
                tmp = np.roll(tmp, int(_EY3[i]), axis=1)
            if _EX3[i] != 0:
                tmp = np.roll(tmp, int(_EX3[i]), axis=2)
            f[i] = tmp
        f[:, -1, :, :] = f[:, -2, :, :]
        f[:, :, :, -1] = f[:, :, :, -2]

    rho = np.clip(np.sum(f, axis=0), 0.85, 1.15)
    ux = np.where(fluid, (f[1] - f[2] + f[7] - f[8] + f[9] - f[10] + f[11] - f[12] + f[13] - f[14]) / rho, 0.0)
    uy = np.where(fluid, (f[3] - f[4] + f[7] - f[8] - f[9] + f[10] + f[15] - f[16] + f[17] - f[18]) / rho, 0.0)
    uz = np.where(fluid, (f[5] - f[6] + f[11] - f[12] - f[13] + f[14] + f[15] - f[16] - f[17] + f[18]) / rho, 0.0)
    p_head = np.where(fluid, ((vel_scale ** 2) / G_ACCEL) * (rho - 1.0) / 3.0, np.nan)
    return ux * vel_scale, uy * vel_scale, uz * vel_scale, p_head


def _export_3d_vtk(
    vtk_path: Path, X: np.ndarray, Y: np.ndarray, Z: np.ndarray,
    u: np.ndarray, v: np.ndarray, w: np.ndarray, vort_mag: np.ndarray, q3d: np.ndarray, p_head: np.ndarray,
) -> None:
    nz, ny, nx = X.shape
    npts = nx * ny * nz
    lines = [
        "# vtk DataFile Version 3.0",
        "CivCalc Verify v5.3 HydroCFD 3D D3Q19 LBM-LES Screening Simulation",
        "ASCII",
        "DATASET STRUCTURED_GRID",
        f"DIMENSIONS {nx} {ny} {nz}",
        f"POINTS {npts} float",
    ]
    pts = np.stack([X.ravel(), Y.ravel(), Z.ravel()], axis=1)
    lines.extend(f"{p[0]:.2f} {p[1]:.2f} {p[2]:.2f}" for p in pts)
    lines.append(f"POINT_DATA {npts}")
    spd = np.sqrt(u * u + v * v + w * w)
    for name, arr in [("Speed_3D_m_s", spd), ("Vorticity_Mag_1_s", vort_mag), ("Q_Criterion_3D", q3d), ("Dynamic_Head_m", p_head)]:
        vals = np.nan_to_num(arr, nan=0.0).ravel()
        lines.append(f"SCALARS {name} float 1")
        lines.append("LOOKUP_TABLE default")
        lines.extend(f"{val:.4f}" for val in vals)
    lines.append("VECTORS Velocity_3D_m_s float")
    lines.extend(
        f"{ui:.3f} {vi:.3f} {wi:.3f}"
        for ui, vi, wi in zip(np.nan_to_num(u).ravel(), np.nan_to_num(v).ravel(), np.nan_to_num(w).ravel())
    )
    vtk_path.parent.mkdir(parents=True, exist_ok=True)
    vtk_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _export_openfoam_3d_case_zip(
    zip_path: Path, scenario: str, lx: float, ly: float, lz: float,
    nx: int, ny: int, nz: int, u_inlet_ms: float,
) -> None:
    """Export a clean, ready-to-run OpenFOAM 3D Case ZIP (pimpleFoam + Smagorinsky LES)."""
    files = {
        "system/controlDict": """FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      controlDict;
}
application     pimpleFoam;
startFrom       startTime;
startTime       0;
stopAt          endTime;
endTime         60;
deltaT          0.02;
writeControl    adjustableRunTime;
writeInterval   2.0;
purgeWrite      0;
writeFormat     ascii;
writePrecision  6;
adjustTimeStep  yes;
maxCo           0.8;
functions
{
    Q
    {
        type            Q;
        libs            ("libfieldFunctionObjects.so");
        writeControl    writeTime;
    }
    vorticity
    {
        type            vorticity;
        libs            ("libfieldFunctionObjects.so");
        writeControl    writeTime;
    }
}
""",
        "system/fvSchemes": """FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      fvSchemes;
}
ddtSchemes      { default backward; }
gradSchemes     { default Gauss linear; }
divSchemes
{
    default         none;
    div(phi,U)      Gauss limitedLinearV 1;
    div((nuEff*dev2(T(grad(U))))) Gauss linear;
}
laplacianSchemes { default Gauss linear corrected; }
interpolationSchemes { default linear; }
snGradSchemes   { default corrected; }
""",
        "system/fvSolution": """FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      fvSolution;
}
solvers
{
    p       { solver GAMG; tolerance 1e-06; relTol 0.05; smoother GaussSeidel; }
    pFinal  { $p; relTol 0; }
    U       { solver smoothSolver; smoother symGaussSeidel; tolerance 1e-05; relTol 0.1; }
    UFinal  { $U; relTol 0; }
}
PIMPLE
{
    nOuterCorrectors 2;
    nCorrectors      2;
    nNonOrthogonalCorrectors 0;
}
""",
        "system/blockMeshDict": f"""FoamFile
{{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      blockMeshDict;
}}
scale 1;
vertices
(
    (0 0 0)
    ({lx:.2f} 0 0)
    ({lx:.2f} {ly:.2f} 0)
    (0 {ly:.2f} 0)
    (0 0 {lz:.2f})
    ({lx:.2f} 0 {lz:.2f})
    ({lx:.2f} {ly:.2f} {lz:.2f})
    (0 {ly:.2f} {lz:.2f})
);
blocks
(
    hex (0 1 2 3 4 5 6 7) ({nx} {ny} {nz}) simpleGrading (1 1 1)
);
boundary
(
    inlet       {{ type patch; faces ((0 4 7 3)); }}
    outlet      {{ type patch; faces ((1 2 6 5)); }}
    bed         {{ type wall;  faces ((0 3 2 1)); }}
    freeSurface {{ type symmetryPlane; faces ((4 5 6 7)); }}
    banks       {{ type wall;  faces ((0 1 5 4) (3 7 6 2)); }}
);
""",
        "constant/transportProperties": """FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      transportProperties;
}
transportModel  Newtonian;
nu              [0 2 -1 0 0 0 0] 1.0e-06;
""",
        "constant/turbulenceProperties": """FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      turbulenceProperties;
}
simulationType  LES;
LES
{
    LESModel        Smagorinsky;
    turbulence      on;
    printCoeffs     on;
    delta           cubeRootVol;
    SmagorinskyCoeffs { Cs 0.14; }
}
""",
        "0/U": f"""FoamFile
{{
    version     2.0;
    format      ascii;
    class       volVectorField;
    object      U;
}}
dimensions      [0 1 -1 0 0 0 0];
internalField   uniform ({u_inlet_ms:.3f} 0 0);
boundaryField
{{
    inlet       {{ type fixedValue; value uniform ({u_inlet_ms:.3f} 0 0); }}
    outlet      {{ type zeroGradient; }}
    bed         {{ type noSlip; }}
    banks       {{ type noSlip; }}
    freeSurface {{ type symmetryPlane; }}
}}
""",
        "0/p": """FoamFile
{
    version     2.0;
    format      ascii;
    class       volScalarField;
    object      p;
}
dimensions      [0 2 -2 0 0 0 0];
internalField   uniform 0;
boundaryField
{
    inlet       { type zeroGradient; }
    outlet      { type fixedValue; value uniform 0; }
    bed         { type zeroGradient; }
    banks       { type zeroGradient; }
    freeSurface { type symmetryPlane; }
}
""",
        "README_OpenFOAM.txt": f"""CivCalc Verify v5.3.0 HydroCFD — OpenFOAM 3D Case Bundle ({scenario})
Built by INLUX (https://calc.sitepulsefoundry.com/hydraulics-cfd/)

Scope: {HONEST_SCOPE_BANNER}

Quickstart in OpenFOAM (v2312 / v2406 / OpenFOAM-11):
  1. unzip openfoam_3d_case_{scenario}.zip -d case_{scenario}
  2. cd case_{scenario}
  3. blockMesh && pimpleFoam
  4. paraFoam  (inspect Q-criterion 3D vortex tubes & velocity streamlines)
""",
    }
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel, txt in files.items():
            zf.writestr(rel, txt)


def _trace_3d_streamline(
    u: np.ndarray, v: np.ndarray, w: np.ndarray, solid: np.ndarray,
    x0: float, y0: float, z0: float, dx: float, dy: float, dz: float, n_pts: int = 110, ds: float = 0.65,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    nz, ny, nx = u.shape
    xs, ys, zs, spds = [x0], [y0], [z0], []

    def _sample(px: float, py: float, pz: float) -> tuple[float, float, float, bool]:
        ix, iy, iz = int(round(px / dx)), int(round(py / dy)), int(round(pz / dz))
        if ix < 0 or ix >= nx or iy < 0 or iy >= ny or iz < 0 or iz >= nz or solid[iz, iy, ix]:
            return 0.0, 0.0, 0.0, False
        return float(u[iz, iy, ix]), float(v[iz, iy, ix]), float(w[iz, iy, ix]), True

    px, py, pz = x0, y0, z0
    for _ in range(n_pts):
        u1, v1, w1, ok = _sample(px, py, pz)
        s1 = math.sqrt(u1 * u1 + v1 * v1 + w1 * w1)
        if not ok or s1 < 0.05:
            break
        spds.append(s1)
        dt = ds / s1
        u2, v2, w2, ok2 = _sample(px + 0.5 * u1 * dt, py + 0.5 * v1 * dt, pz + 0.5 * w1 * dt)
        if not ok2:
            break
        px += u2 * dt
        py += v2 * dt
        pz += w2 * dt
        xs.append(px); ys.append(py); zs.append(pz)
    if len(spds) < len(xs):
        spds.append(spds[-1] if spds else 0.0)
    return np.array(xs), np.array(ys), np.array(zs), np.array(spds)


def _plot_3d_cfd_plate(
    X: np.ndarray, Y: np.ndarray, Z: np.ndarray, solid: np.ndarray,
    u: np.ndarray, v: np.ndarray, w: np.ndarray, speed: np.ndarray,
    q3d: np.ndarray, tau_bed: np.ndarray, q_thresh: float,
    dx: float, dy: float, dz: float, desc: str, project_name: str,
    u_inlet_ms: float, v_max: float, tau_bed_max: float, vortex_vol_m3: float,
    unit_system: str, plot_path: Path, pdf_path: Path | None = None,
) -> None:
    """Swiss Technical Drafting 4-View 300 DPI 3D CFD Plate with clean legend spacing & zero overlaps."""
    plt = _load_mpl()
    if plt is None:
        return
    from matplotlib.colors import LinearSegmentedColormap
    from mpl_toolkits.mplot3d import Axes3D  # noqa: F401

    is_us = unit_system == "US"
    f_l, f_v, f_t, f_vol = (M_TO_FT, MS_TO_FTS, PA_TO_PSF, M3_TO_FT3) if is_us else (1.0, 1.0, 1.0, 1.0)
    u_l, u_v, u_t, u_vol = ("ft", "ft/s", "psf", "ft3") if is_us else ("m", "m/s", "Pa", "m3")

    nz, ny, nx = X.shape
    lx, ly, lz = float(X[0, 0, -1]), float(Y[0, -1, 0]), float(Z[-1, 0, 0])
    lx_d, ly_d, lz_d = lx * f_l, ly * f_l, lz * f_l
    vmax_d = max(v_max * f_v, 0.5)
    cmap_vel = LinearSegmentedColormap.from_list("inlux_cfd3d", ["#F1F5F9", "#93C5FD", "#0F766E", "#1E3A5F", "#D97706", "#B91C1C"])
    cmap_tau = LinearSegmentedColormap.from_list("inlux_tau3d", ["#F0FDF4", "#86EFAC", "#FDE047", "#EA580C", "#991B1B"])

    fig = plt.figure(figsize=(14.0, 9.6), dpi=300, facecolor="white")
    gs = fig.add_gridspec(2, 2, height_ratios=[1.12, 1.0], hspace=0.34, wspace=0.22, left=0.055, right=0.945, top=0.865, bottom=0.075)

    # Panel 1: 3D Perspective Streamlines + Q-Criterion Vortex Cores + Solid Structure
    ax1 = fig.add_subplot(gs[0, 0], projection="3d")
    ax1.set_facecolor(PAPER_BG)
    obs = solid.copy()
    obs[0, :, :] = False; obs[:, 0, :] = False; obs[:, -1, :] = False
    if np.any(obs):
        oz, oy, ox = np.where(obs)
        st_o = max(1, len(ox) // 750)
        ax1.scatter(X[oz[::st_o], oy[::st_o], ox[::st_o]] * f_l, Y[oz[::st_o], oy[::st_o], ox[::st_o]] * f_l, Z[oz[::st_o], oy[::st_o], ox[::st_o]] * f_l,
                    c="#64748B", s=9, alpha=0.42, depthshade=True, label="Hydraulic Structure")
    vcore = (~solid) & (np.nan_to_num(q3d, nan=-1.0) > q_thresh)
    if np.any(vcore):
        vz, vy, vx = np.where(vcore)
        st_v = max(1, len(vx) // 700)
        ax1.scatter(X[vz[::st_v], vy[::st_v], vx[::st_v]] * f_l, Y[vz[::st_v], vy[::st_v], vx[::st_v]] * f_l, Z[vz[::st_v], vy[::st_v], vx[::st_v]] * f_l,
                    c=ACCENT_RED, s=10, alpha=0.38, label="3D Q-Criterion Vortex Tube")
    for y_frac in (0.20, 0.35, 0.45, 0.55, 0.65, 0.80):
        for z_frac in (0.24, 0.56, 0.82):
            xs, ys, zs, spds = _trace_3d_streamline(u, v, w, solid, 1.0, y_frac * ly, z_frac * lz, dx, dy, dz)
            if len(xs) > 3:
                ax1.plot(xs * f_l, ys * f_l, zs * f_l, color=cmap_vel(min(1.0, float(np.mean(spds)) / max(v_max, 1e-4))), lw=1.1, alpha=0.86)
    ax1.set_title("A. 3D Streamlines & Q-Criterion Vortex Tubes", fontsize=9.8, fontweight="bold", color=INK_DARK, loc="left", pad=6)
    ax1.set_xlabel(f"X ({u_l})", fontsize=8.0, labelpad=4)
    ax1.set_ylabel(f"Y ({u_l})", fontsize=8.0, labelpad=4)
    ax1.set_zlabel(f"Z ({u_l})", fontsize=8.0, labelpad=4)
    ax1.tick_params(labelsize=7.2)
    ax1.set_xlim(0, lx_d); ax1.set_ylim(0, ly_d); ax1.set_zlim(0, lz_d)
    ax1.view_init(elev=24, azim=-56)
    ax1.legend(loc="upper left", bbox_to_anchor=(0.0, 0.99), fontsize=7.4, framealpha=0.92, edgecolor=RULE_LINE)

    # Panel 2: Centerline Longitudinal Vertical Section (X-Z)
    ax2 = fig.add_subplot(gs[0, 1])
    ax2.set_facecolor(SURFACE_ALT)
    iy_mid = ny // 2
    X_xz, Z_xz = X[:, iy_mid, :] * f_l, Z[:, iy_mid, :] * f_l
    spd_xz, sol_xz = speed[:, iy_mid, :] * f_v, solid[:, iy_mid, :]
    u_xz = np.where(sol_xz, np.nan, u[:, iy_mid, :] * f_v)
    w_xz = np.where(sol_xz, np.nan, w[:, iy_mid, :] * f_v)
    cf2 = ax2.contourf(X_xz, Z_xz, spd_xz, levels=np.linspace(0.0, vmax_d * 1.02, 16), cmap=cmap_vel, extend="max")
    ax2.contourf(X_xz, Z_xz, np.where(sol_xz, 1.0, np.nan), levels=[0.5, 1.5], colors=[SOLID_FILL], zorder=4)
    ax2.contour(X_xz, Z_xz, sol_xz.astype(float), levels=[0.5], colors=[INK_DARK], linewidths=1.3, zorder=5)
    sx2 = max(2, nx // 20)
    ax2.quiver(X_xz[::1, ::sx2], Z_xz[::1, ::sx2], u_xz[::1, ::sx2], w_xz[::1, ::sx2], color=INK_DARK, scale=vmax_d * 18.0, width=0.0022, alpha=0.80, zorder=6)
    cb2 = fig.colorbar(cf2, ax=ax2, pad=0.02, fraction=0.04)
    cb2.set_label(f"|V| ({u_v})", fontsize=8.2)
    ax2.set_title("B. Centerline Longitudinal Section (X-Z) & Downflow Vectors (u, w)", fontsize=9.8, fontweight="bold", color=INK_DARK, loc="left", pad=6)
    ax2.set_xlabel(f"Longitudinal X ({u_l})", fontsize=8.6, color=INK_SLATE)
    ax2.set_ylabel(f"Elevation Z ({u_l})", fontsize=8.6, color=INK_SLATE)
    ax2.set_xlim(0, lx_d); ax2.set_ylim(0, lz_d)

    # Panel 3: Mid-Depth Horizontal Plan Slice (X-Y)
    ax3 = fig.add_subplot(gs[1, 0])
    ax3.set_facecolor(SURFACE_ALT)
    iz_mid = nz // 2
    X_xy, Y_xy = X[iz_mid, :, :] * f_l, Y[iz_mid, :, :] * f_l
    spd_xy, sol_xy = speed[iz_mid, :, :] * f_v, solid[iz_mid, :, :]
    u_xy = np.where(sol_xy, np.nan, u[iz_mid, :, :] * f_v)
    v_xy = np.where(sol_xy, np.nan, v[iz_mid, :, :] * f_v)
    cf3 = ax3.contourf(X_xy, Y_xy, spd_xy, levels=np.linspace(0.0, vmax_d * 1.02, 16), cmap=cmap_vel, extend="max")
    ax3.contourf(X_xy, Y_xy, np.where(sol_xy, 1.0, np.nan), levels=[0.5, 1.5], colors=[SOLID_FILL], zorder=4)
    ax3.contour(X_xy, Y_xy, sol_xy.astype(float), levels=[0.5], colors=[INK_DARK], linewidths=1.3, zorder=5)
    ax3.streamplot(X_xy[0, :], Y_xy[:, 0], u_xy, v_xy, color="#FFFFFF", linewidth=0.9, density=1.3, arrowsize=0.8, zorder=6)
    cb3 = fig.colorbar(cf3, ax=ax3, pad=0.02, fraction=0.036, shrink=0.72)
    cb3.set_label(f"|V| ({u_v})", fontsize=8.0)
    ax3.set_title("C. Mid-Depth Horizontal Slice (X-Y) & Wake Streamlines", fontsize=9.4, fontweight="bold", color=INK_DARK, loc="left", pad=6)
    ax3.set_xlabel(f"Longitudinal X ({u_l})", fontsize=8.6, color=INK_SLATE)
    ax3.set_ylabel(f"Lateral Y ({u_l})", fontsize=8.6, color=INK_SLATE)
    ax3.set_xlim(0, lx_d); ax3.set_ylim(0, ly_d); ax3.set_aspect("equal", adjustable="box")

    # Panel 4: Near-Bed Shear Stress tau_b(x, y) & Local Scour Hotspot Map
    ax4 = fig.add_subplot(gs[1, 1])
    ax4.set_facecolor(SURFACE_ALT)
    sol_b = solid[1, :, :]
    tau_d = tau_bed * f_t
    thresh_d = 45.0 * f_t
    cf4 = ax4.contourf(X[1] * f_l, Y[1] * f_l, tau_d, levels=np.linspace(0.0, max(tau_bed_max * f_t, 55.0 * f_t), 16), cmap=cmap_tau, extend="max")
    ax4.contour(X[1] * f_l, Y[1] * f_l, np.nan_to_num(tau_d, nan=0.0), levels=[thresh_d], colors=["#7F1D1D"], linewidths=1.4, linestyles="--", zorder=4)
    ax4.contourf(X[1] * f_l, Y[1] * f_l, np.where(sol_b, 1.0, np.nan), levels=[0.5, 1.5], colors=[SOLID_FILL], zorder=5)
    ax4.contour(X[1] * f_l, Y[1] * f_l, sol_b.astype(float), levels=[0.5], colors=[INK_DARK], linewidths=1.3, zorder=6)
    cb4 = fig.colorbar(cf4, ax=ax4, pad=0.02, fraction=0.036, shrink=0.72)
    cb4.set_label(f"Bed Shear ({u_t})", fontsize=8.0)
    ax4.set_title(f"D. Near-Bed Shear tau_b & Scour Zone (>{thresh_d:.1f} {u_t})", fontsize=9.4, fontweight="bold", color=INK_DARK, loc="left", pad=6)
    ax4.set_xlabel(f"Longitudinal X ({u_l})", fontsize=8.6, color=INK_SLATE)
    ax4.set_ylabel(f"Lateral Y ({u_l})", fontsize=8.6, color=INK_SLATE)
    ax4.set_xlim(0, lx_d); ax4.set_ylim(0, ly_d); ax4.set_aspect("equal", adjustable="box")

    import textwrap
    fig.suptitle(f"CIVCALC VERIFY v5.3 HYDROCFD — 3D D3Q19 LBM-LES + OPENFOAM CASE | {project_name}", fontsize=11.4, fontweight="bold", color=INK_DARK, y=0.964)
    fig.text(
        0.5, 0.922,
        f"Inlet V0 = {u_inlet_ms*f_v:.2f} {u_v}  |  3D Vmax = {v_max*f_v:.2f} {u_v}  |  "
        f"3D Vortex Vol = {vortex_vol_m3*f_vol:.1f} {u_vol}  |  Peak Bed Shear = {tau_bed_max*f_t:.1f} {u_t}  |  ParaView .vtk + OpenFOAM .zip",
        ha="center", fontsize=8.2, color=ACCENT_NAVY, fontweight="bold",
    )
    fig.text(0.5, 0.010, textwrap.fill(HONEST_SCOPE_BANNER, 138), ha="center", va="bottom", fontsize=6.6, color=INK_MUTED)
    plot_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(plot_path, dpi=300)
    if pdf_path is not None:
        fig.savefig(pdf_path, dpi=300)
    plt.close(fig)


def run_cfd_3d_lbm_les_openfoam(
    scenario: str = "bridge_pier_3d_scour",
    length_m: float = 48.0,
    width_m: float = 18.0,
    depth_m: float = 6.0,
    u_inlet_ms: float = 2.40,
    design_q_cms: float | None = None,
    custom_obstacles: list[dict[str, Any]] | None = None,
    nx: int = 64,
    ny: int = 24,
    nz: int = 16,
    n_steps: int = 180,
    cloud_safe_cap: bool = False,
    unit_system: str = "SI",
    project_name: str = "Bridge Pier 3D Horseshoe Vortex & Scour Screening",
    output_dir: str | Path | None = None,
    export_plot: bool = True,
) -> dict[str, Any]:
    """Run 3D D3Q19 LBM + Smagorinsky LES & export ParaView 3D .vtk, OpenFOAM 3D Case .zip & 300 DPI plate."""
    unit = _norm_unit(unit_system)
    if design_q_cms is not None and float(design_q_cms) > 0:
        u_inlet_ms = round(min(max(float(design_q_cms) / (max(float(width_m), 1.0) * max(float(depth_m), 0.5)), 0.35), 6.5), 3)

    nx_use, ny_use, nz_use, steps_use = max(20, int(nx)), max(12, int(ny)), max(10, int(nz)), max(30, int(n_steps))
    if cloud_safe_cap:
        nx_use = min(nx_use, CLOUD_3D_MAX_NX)
        ny_use = min(ny_use, CLOUD_3D_MAX_NY)
        nz_use = min(nz_use, CLOUD_3D_MAX_NZ)
        steps_use = min(steps_use, CLOUD_3D_MAX_STEPS)

    dx, dy, dz = float(length_m) / (nx_use - 1), float(width_m) / (ny_use - 1), float(depth_m) / (nz_use - 1)
    X, Y, Z, solid, desc = _build_3d_hydraulic_domain(
        scenario, nx_use, ny_use, nz_use, float(length_m), float(width_m), float(depth_m), custom_obstacles=custom_obstacles,
    )
    fluid = ~solid
    u, v, w, p_head = _run_d3q19_lbm_les(solid, u_inlet_phys=float(u_inlet_ms), n_steps=steps_use)
    u = np.where(fluid, gaussian_filter(u, sigma=0.5), 0.0)
    v = np.where(fluid, gaussian_filter(v, sigma=0.5), 0.0)
    w = np.where(fluid, gaussian_filter(w, sigma=0.5), 0.0)
    speed = np.where(fluid, np.sqrt(u * u + v * v + w * w), np.nan)

    du_dz, du_dy, du_dx = np.gradient(u, dz, dy, dx)
    dv_dz, dv_dy, dv_dx = np.gradient(v, dz, dy, dx)
    dw_dz, dw_dy, dw_dx = np.gradient(w, dz, dy, dx)
    vort_mag = np.where(fluid, np.sqrt((dw_dy - dv_dz) ** 2 + (du_dz - dw_dx) ** 2 + (dv_dx - du_dy) ** 2), np.nan)
    s_norm2 = du_dx**2 + dv_dy**2 + dw_dz**2 + 0.5 * ((du_dy + dv_dx)**2 + (du_dz + dw_dx)**2 + (dv_dz + dw_dy)**2)
    o_norm2 = 0.5 * ((du_dy - dv_dx)**2 + (du_dz - dw_dx)**2 + (dv_dz - dw_dy)**2)
    q3d = np.where(fluid, 0.5 * (o_norm2 - s_norm2), np.nan)

    tau_bed = np.full((ny_use, nx_use), np.nan, dtype=np.float64)
    cf_bed = G_ACCEL * (0.028 ** 2) / (max(float(depth_m), 1.0) ** (1.0 / 3.0))
    for j in range(ny_use):
        for i in range(nx_use):
            f_z = np.where(fluid[:, j, i])[0]
            if len(f_z) == 0:
                continue
            z_sel = f_z[: max(1, int(len(f_z) * 0.35))]
            v_loc = float(np.max(np.sqrt(u[z_sel, j, i]**2 + v[z_sel, j, i]**2 + w[z_sel, j, i]**2)))
            w_down = float(np.max(np.abs(w[z_sel, j, i])))
            tau_bed[j, i] = RHO_WATER * cf_bed * (v_loc ** 2) * (1.0 + 0.85 * w_down / max(float(u_inlet_ms), 0.5))

    q_thresh = max(0.05, float(np.nanpercentile(q3d[fluid], 95.0)))
    vortex_vol_m3 = round(float(np.sum(fluid & (np.nan_to_num(q3d, nan=-1.0) > q_thresh)) * dx * dy * dz), 1)
    v_max = round(float(np.nanmax(speed)), 2)
    w_down_max = round(float(np.nanmin(w[fluid])), 2)
    tau_bed_max = round(float(np.nanmax(tau_bed)), 1)
    scour_risk_area_m2 = round(float(np.sum(np.nan_to_num(tau_bed, nan=0.0) > 45.0) * dx * dy), 1)
    q_in_3d = float(np.sum(np.where(fluid[:, :, 1], u[:, :, 1], 0.0)) * dy * dz)
    q_out_3d = float(np.sum(np.where(fluid[:, :, -2], u[:, :, -2], 0.0)) * dy * dz)
    mass_bal_err_pct = round(abs(q_out_3d - q_in_3d) / max(abs(q_in_3d), 1e-4) * 100.0, 2)

    out_dir_p = Path(output_dir) if output_dir else None
    plot_path = pdf_path = vtk_path = foam_zip_path = None
    if out_dir_p:
        out_dir_p.mkdir(parents=True, exist_ok=True)
        vtk_path = out_dir_p / f"cfd_3d_les_{scenario}.vtk"
        foam_zip_path = out_dir_p / f"openfoam_3d_case_{scenario}.zip"
        _export_3d_vtk(vtk_path, X, Y, Z, u, v, w, vort_mag, q3d, p_head)
        _export_openfoam_3d_case_zip(foam_zip_path, scenario, float(length_m), float(width_m), float(depth_m), nx_use, ny_use, nz_use, float(u_inlet_ms))
        if export_plot:
            plot_path = out_dir_p / f"fig_cfd_3d_les_{scenario}.png"
            pdf_path = out_dir_p / f"CivCalc_CFD_3D_{scenario}_Plate.pdf"
            _plot_3d_cfd_plate(
                X, Y, Z, solid, u, v, w, speed, q3d, tau_bed, q_thresh,
                dx, dy, dz, desc, project_name, float(u_inlet_ms), v_max, tau_bed_max,
                vortex_vol_m3, unit, plot_path, pdf_path,
            )

    metrics_si = {
        "v_inlet_ms": float(u_inlet_ms), "v_max_3d_ms": v_max, "max_downflow_w_ms": w_down_max,
        "max_bed_shear_pa": tau_bed_max, "vortex_3d_volume_m3": vortex_vol_m3,
        "high_scour_zone_area_m2": scour_risk_area_m2, "mass_balance_diff_pct": mass_bal_err_pct,
    }
    metrics_us = {
        "v_inlet_fts": round(float(u_inlet_ms) * MS_TO_FTS, 2), "v_max_3d_fts": round(v_max * MS_TO_FTS, 2),
        "max_downflow_w_fts": round(w_down_max * MS_TO_FTS, 2), "max_bed_shear_psf": round(tau_bed_max * PA_TO_PSF, 2),
        "vortex_3d_volume_ft3": round(vortex_vol_m3 * M3_TO_FT3, 1),
        "high_scour_zone_area_ft2": round(scour_risk_area_m2 * M2_TO_FT2, 1),
        "mass_balance_diff_pct": mass_bal_err_pct,
    }
    return {
        "engine": "run_cfd_3d_lbm_les_openfoam",
        "solver_mode": "3D D3Q19 Lattice Boltzmann Method (LBM) + Smagorinsky LES + OpenFOAM 3D Case Generator",
        "scenario": scenario,
        "scenario_desc": desc,
        "unit_system": unit,
        "project_name": project_name,
        "cloud_safe_cap_applied": bool(cloud_safe_cap),
        "grid_3d": f"{nx_use} x {ny_use} x {nz_use} ({nx_use * ny_use * nz_use:,} voxels; {steps_use} steps)",
        "scope_notice": HONEST_SCOPE_BANNER,
        "metrics_si": metrics_si,
        "metrics_us": metrics_us,
        "deliverables": {
            "plot_path": str(plot_path) if plot_path else None,
            "pdf_path": str(pdf_path) if pdf_path else None,
            "vtk_3d_path": str(vtk_path) if vtk_path else None,
            "openfoam_case_zip": str(foam_zip_path) if foam_zip_path else None,
        },
    }


HYDRO_CFD_MODES: dict[str, dict[str, Any]] = {
    "swmm_1d": {
        "fn": run_swmm_1d_dynamic,
        "title": "EPA SWMM 5.2 1D Dynamic Wave Urban Culvert & HGL Model",
        "outputs": ["EPA SWMM 5.2 .inp", "300 DPI HGL/Hydrograph Plate", "SI/US Capacity Audit"],
    },
    "skm_2d": {
        "fn": run_cross_section_2d_skm,
        "title": "Shiono-Knight 2D Cross-Section Velocity Isovels & Bed Shear",
        "outputs": ["300 DPI 4-Panel Isovel Plate", "Bed Shear tau_b", "Riprap D50"],
    },
    "cfd_2d": {
        "fn": run_cfd_2d_lbm_les,
        "title": "2D D2Q9 LBM-LES Vortex Street, WSE & Bed Contour Screening CFD",
        "outputs": ["ParaView .vtk", "Grid .csv", "300 DPI 3-Panel Vortex Plate"],
    },
    "cfd_3d": {
        "fn": run_cfd_3d_lbm_les_openfoam,
        "title": "3D D3Q19 LBM-LES Horseshoe Scour + OpenFOAM 3D Case Generator",
        "outputs": ["OpenFOAM 3D Case .zip", "ParaView 3D .vtk", "300 DPI 4-View Scour Plate"],
    },
}


def dispatch_hydro_cfd(
    mode: str,
    params: dict[str, Any] | None = None,
    *,
    cloud_safe_cap: bool = False,
    output_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Unified dispatcher for all 4 HydroCFD screening engines."""
    m = str(mode or "").strip().lower()
    if m not in HYDRO_CFD_MODES:
        raise ValueError(f"Unsupported HydroCFD mode `{mode}`. Supported: {sorted(HYDRO_CFD_MODES)}")
    kw = dict(params or {})
    if output_dir is not None:
        kw["output_dir"] = output_dir
    if m in ("cfd_2d", "cfd_3d"):
        kw["cloud_safe_cap"] = bool(cloud_safe_cap)
    return HYDRO_CFD_MODES[m]["fn"](**kw)
