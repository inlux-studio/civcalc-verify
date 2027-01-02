"""CivCalc Verify by INLUX — Zero-Dependency Engineering CLI & MCP Stdio Bridge.

Commands:
  civcalc lookup W14x90                  Instant 2,143-shape AISC/CISC/JIS/EN/UKB steel lookup (free, no key)
  civcalc list                           List all 60 SI/US/Eurocode/CSA engineering kernels & 4 chains (free)
  civcalc demo [calculator]              Run live SHA-256 verified demo calculation (free)
  civcalc audit <calc> --params --claimed  Audit an LLM/external engineering number against code truth
  civcalc book-summary --preset rc_building  Verify a Load-Linked 4-Member Calculation Book (free)
  civcalc book-import forces.csv         Import ETABS/STAAD/CSV force table into Verified Book (PDF/DOCX)
  civcalc book-export --preset rc_building --format pdf --out book.pdf  Export Vector PDF / Word Book
  civcalc exhibit <calc> --params '{...}' --format docx --out sheet.docx  Export Single Vector Exhibit
  civcalc register-free you@domain.com   Mint a free 100-credit/mo API key
  civcalc run <calc> --params '{...}'    Execute authenticated kernel with SHA-256 receipt
  civcalc mcp                            Run MCP JSON-RPC 2.0 stdio bridge for Claude/Cursor/Windsurf
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from . import __version__

DEFAULT_ENDPOINT = "https://mcp.sitepulsefoundry.com/mcp"
DEFAULT_API_BASE = "https://mcp.sitepulsefoundry.com"
DEFAULT_WEB_BASE = "https://calc.sitepulsefoundry.com"
STEEL_CATALOG_URL = f"{DEFAULT_WEB_BASE}/assets/steel_catalog.json"
WORKBOOK_CHECKOUT_URL = "https://buy.polar.sh/polar_cl_KJeGLVkunFjeAiYxpR3DW4Il8lyp6LwVfDMto0ms4q6"
USER_AGENT = f"inlux-civcalc/{__version__} (+https://calc.sitepulsefoundry.com)"

DEFAULT_DEMO_PARAMS: dict[str, dict[str, Any]] = {
    "calc_bridge_scour_hec18": {
        "y1_m": 4.0,
        "v1_ms": 2.5,
        "pier_width_a_m": 1.8,
        "pier_length_l_m": 6.0,
        "nose_shape": "round",
    },
    "calc_open_channel_critical_and_normal": {
        "q_cms": 12.0,
        "section_type": "rectangular",
        "bottom_width_m": 3.0,
        "bed_slope": 0.002,
        "manning_n": 0.015,
    },
}


def _http_json(
    url: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    api_key: str = "",
    timeout: int = 25,
) -> tuple[int, Any]:
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    }
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                return resp.status, json.loads(raw)
            except json.JSONDecodeError:
                return resp.status, raw
    except urllib.error.HTTPError as he:
        raw = he.read().decode("utf-8", errors="replace")
        try:
            return he.code, json.loads(raw)
        except json.JSONDecodeError:
            return he.code, {"error": raw[:500]}


def _slugify_steel(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _load_steel_catalog(refresh: bool = False) -> list[list[Any]]:
    cache_path = Path(tempfile.gettempdir()) / "inlux_civcalc_steel_catalog_v44.json"
    if not refresh and cache_path.is_file():
        age = time.time() - cache_path.stat().st_mtime
        if age < 86400:
            try:
                data = json.loads(cache_path.read_text(encoding="utf-8"))
                if isinstance(data, list) and len(data) > 500:
                    return data
            except Exception:
                pass
    status, data = _http_json(STEEL_CATALOG_URL, timeout=25)
    if status != 200 or not isinstance(data, list):
        raise RuntimeError(f"Failed to fetch steel catalog from {STEEL_CATALOG_URL} (HTTP {status})")
    try:
        cache_path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    except Exception:
        pass
    return data


def cmd_lookup(query: str, limit: int = 10, as_json: bool = False, refresh: bool = False) -> int:
    catalog = _load_steel_catalog(refresh=refresh)
    q = query.strip().lower().replace(" ", "").replace("×", "x")
    matches: list[dict[str, Any]] = []
    for row in catalog:
        if len(row) < 8:
            continue
        name, std, fam, area_mm2, zx_mm3, zx_in3, j_in4, cw_in6 = row[:8]
        norm = str(name).lower().replace(" ", "")
        if q in norm or q in str(std).lower() or q in str(fam).lower():
            exact = norm == q
            matches.append(
                {
                    "name": name,
                    "standard": std,
                    "family": fam,
                    "area_mm2": area_mm2,
                    "area_in2": round(float(area_mm2) / 645.16, 2),
                    "zx_mm3": zx_mm3,
                    "zx_in3": zx_in3,
                    "j_in4": j_in4,
                    "cw_in6": cw_in6,
                    "web_url": f"{DEFAULT_WEB_BASE}/steel/{_slugify_steel(str(name))}/",
                    "_exact": exact,
                }
            )
    matches.sort(key=lambda r: (not r["_exact"], len(str(r["name"])), str(r["name"])))
    shown = [{k: v for k, v in m.items() if k != "_exact"} for m in matches[: max(1, limit)]]
    if as_json:
        print(json.dumps({"query": query, "total_matches": len(matches), "results": shown}, indent=2))
        return 0
    if not shown:
        print(f"No steel sections matched '{query}' in 2,169 AISC/CISC/AS/JIS/EN/UKB shapes.")
        print(f"Browse full catalog: {DEFAULT_WEB_BASE}/steel/")
        return 1
    print(f"CivCalc Verify — Steel Lookup '{query}' ({len(matches)} matches across 2,169 AISC/CISC/AS/JIS/EN/UKB shapes)")
    print("-" * 98)
    print(f"{'Section':<18} {'Standard':<10} {'Area(in2)':>10} {'Area(mm2)':>10} {'Zx(in3)':>9} {'J(in4)':>9} {'Cw(in6)':>11}")
    print("-" * 98)
    for m in shown:
        print(
            f"{str(m['name']):<18} {str(m['standard']):<10} {m['area_in2']:>10.2f} "
            f"{float(m['area_mm2']):>10.1f} {float(m['zx_in3']):>9.2f} {float(m['j_in4']):>9.3f} {float(m['cw_in6']):>11.1f}"
        )
    print("-" * 98)
    print(f"Full AISC 360 / CSA S16 / Eurocode 3 flexure/shear/buckling page: {shown[0]['web_url']}")
    print(f"14 Free live-formula .xlsx/PDF/DOCX samples (no signup): {DEFAULT_WEB_BASE}/samples/")
    print(f"Starter-12 PE/CEng Excel Kit (14 .xlsx, $19 once):       {WORKBOOK_CHECKOUT_URL}")
    return 0


def cmd_list(pillar: str = "", as_json: bool = False, api_base: str = DEFAULT_API_BASE) -> int:
    status, data = _http_json(f"{api_base.rstrip('/')}/api/v1/calculators")
    if status != 200 or not isinstance(data, dict):
        print(json.dumps(data, indent=2), file=sys.stderr)
        return 1
    calcs = data.get("calculators") or []
    if pillar:
        pf = pillar.strip().lower()
        calcs = [c for c in calcs if pf in str(c.get("pillar", "")).lower() or pf in str(c.get("calculator", "")).lower()]
    if as_json:
        print(json.dumps({**data, "calculators": calcs, "filtered_count": len(calcs)}, indent=2))
        return 0
    print(f"CivCalc Verify v{data.get('core_version', '3.0.0')} — {len(calcs)} Deterministic Engineering Kernels (SI & US)")
    print("-" * 96)
    for c in calcs:
        name = c.get("calculator") or c.get("name") or ""
        dom = c.get("domain") or c.get("pillar") or ""
        stds = c.get("standards") or []
        code = ", ".join(str(s) for s in stds[:2]) if isinstance(stds, list) else str(stds)
        print(f"  {name:<44} | {dom:<18} | {code}")
    print("-" * 96)
    print(f"Coupled Chains: {', '.join(data.get('chains') or [])}")
    print(f"Free Samples:   {DEFAULT_WEB_BASE}/samples/")
    print(f"MCP Endpoint:   {DEFAULT_ENDPOINT}")
    return 0


def cmd_demo(calculator: str, params_json: str, unit_system: str, as_json: bool, api_base: str) -> int:
    if params_json:
        params = json.loads(params_json)
    else:
        params = DEFAULT_DEMO_PARAMS.get(calculator, {})
    u = unit_system.upper()
    status, data = _http_json(
        f"{api_base.rstrip('/')}/api/v1/demo/calculate/{calculator}?unit_system={u}",
        method="POST",
        payload=params,
    )
    if as_json or status != 200:
        print(json.dumps(data, indent=2, ensure_ascii=False), file=sys.stdout if status == 200 else sys.stderr)
        return 0 if status == 200 else 1
    print(json.dumps(data, indent=2, ensure_ascii=False))
    print(f"\n-> Free live-formula PE Excel samples: {DEFAULT_WEB_BASE}/samples/")
    print(f"-> Mint free 100-credit/mo API key:    civcalc register-free you@domain.com")
    return 0


def cmd_run(calculator: str, params_json: str, unit_system: str, api_key: str, api_base: str) -> int:
    params = json.loads(params_json)
    u = unit_system.upper()
    endpoint = (
        f"{api_base.rstrip('/')}/api/v1/calculate/{calculator}?unit_system={u}"
        if api_key
        else f"{api_base.rstrip('/')}/api/v1/demo/calculate/{calculator}?unit_system={u}"
    )
    status, data = _http_json(endpoint, method="POST", payload=params, api_key=api_key)
    print(json.dumps(data, indent=2, ensure_ascii=False), file=sys.stdout if status == 200 else sys.stderr)
    return 0 if status == 200 else 1


def cmd_audit(
    calculator: str,
    params_json: str,
    claimed_json: str,
    tolerance_pct: float,
    unit_system: str,
    api_key: str,
    api_base: str,
) -> int:
    body = {
        "calculator": calculator,
        "params": json.loads(params_json),
        "claimed_outputs": json.loads(claimed_json),
        "tolerance_pct": tolerance_pct,
        "unit_system": unit_system.upper(),
    }
    endpoint = (
        f"{api_base.rstrip('/')}/api/v1/audit"
        if api_key
        else f"{api_base.rstrip('/')}/api/v1/demo/audit"
    )
    status, data = _http_json(endpoint, method="POST", payload=body, api_key=api_key)
    print(json.dumps(data, indent=2, ensure_ascii=False), file=sys.stdout if status == 200 else sys.stderr)
    return 0 if status == 200 else 1


DEFAULT_BOOK_PRESETS: dict[str, dict[str, Any]] = {
    "rc_building": {
        "project_title": "4-Story RC Office — Load-Linked Gravity Submittal",
        "project_no": "STR-2027-01",
        "members": [
            {
                "member_ref": "BM-1",
                "title": "Continuous Girder FEM (2-Span)",
                "calculator": "calc_beam_mechanics",
                "unit_system": "SI",
                "params": {"spans_m": [6.0, 6.0], "e_mpa": 25000.0, "i_mm4": 4.0e9, "uniform_loads_kn_m": [20.0, 20.0]},
            },
            {
                "member_ref": "BM-2",
                "title": "ACI 318 RC Beam Flexure & Shear",
                "calculator": "calc_rc_beam_flexure_shear_401",
                "unit_system": "SI",
                "params": {"b_mm": 350.0, "h_mm": 600.0, "cover_mm": 40.0, "fc_mpa": 28.0, "fy_mpa": 420.0, "as_mm2": 1935.0, "mu_kn_m": 90.0, "vu_kn": 75.0, "av_mm2": 142.0, "stirrup_spacing_mm": 150.0},
                "load_links": [
                    {"source_ref": "BM-1", "source_output": "m_abs_max_kn_m", "target_param": "mu_kn_m", "multiplier": 1.6, "label": "Factored Girder M_max -> RC Beam Mu"},
                    {"source_ref": "BM-1", "source_output": "v_max_kn", "target_param": "vu_kn", "multiplier": 1.6, "label": "Factored Girder V_max -> RC Beam Vu"},
                ],
            },
            {
                "member_ref": "COL-1",
                "title": "ACI 318 RC Column P-M Interaction",
                "calculator": "calc_rc_column_pm_interaction_401",
                "unit_system": "SI",
                "params": {"b_mm": 500.0, "h_mm": 500.0, "cover_to_bar_center_mm": 65.0, "fc_mpa": 28.0, "fy_mpa": 420.0, "bar_layers": [{"depth_d_mm": 65.0, "area_mm2": 2036.0}, {"depth_d_mm": 435.0, "area_mm2": 2036.0}], "pu_kn": 1200.0, "mu_kn_m": 180.0},
                "load_links": [
                    {"source_ref": "BM-1", "source_output": "max_reaction_kn", "target_param": "pu_kn", "multiplier": 8.0, "label": "4-Story x 2-Bay Girder Reaction -> Column Pu"},
                ],
            },
            {
                "member_ref": "FTG-1",
                "title": "ACI 318 Spread Footing Punching",
                "calculator": "calc_rc_footing_punching_shear_401",
                "unit_system": "SI",
                "params": {"footing_lx_m": 3.0, "footing_ly_m": 3.0, "thickness_h_mm": 650.0, "cover_mm": 75.0, "col_cx_mm": 500.0, "col_cy_mm": 500.0, "fc_mpa": 28.0, "fy_mpa": 420.0, "pu_kn": 1380.0, "as_x_mm2_m": 1800.0},
                "load_links": [
                    {"source_ref": "COL-1", "source_output": "inputs.pu_kn", "target_param": "pu_kn", "multiplier": 1.15, "label": "Column Pu + 15% Self-Weight -> Footing Pu"},
                ],
            },
        ],
    },
    "bridge_scour": {
        "project_title": "Bridge Pier #3 — Load-Linked Hydraulics & Scour Package",
        "project_no": "BR-2027-03",
        "members": [
            {
                "member_ref": "CH-1",
                "title": "Approach Open Channel Flow",
                "calculator": "calc_open_channel_critical_and_normal",
                "unit_system": "SI",
                "params": {"q_cms": 12.0, "section_type": "rectangular", "bottom_width_m": 3.0, "bed_slope": 0.002, "manning_n": 0.015},
            },
            {
                "member_ref": "PIER-3",
                "title": "FHWA HEC-18 Bridge Pier Scour",
                "calculator": "calc_bridge_scour_hec18",
                "unit_system": "SI",
                "params": {"y1_m": 1.59, "v1_ms": 2.51, "pier_width_a_m": 1.8, "pier_length_l_m": 6.0, "nose_shape": "round"},
                "load_links": [
                    {"source_ref": "CH-1", "source_output": "y_normal_m", "target_param": "y1_m", "multiplier": 1.0, "label": "Approach yn -> Scour y1"},
                    {"source_ref": "CH-1", "source_output": "v_normal_ms", "target_param": "v1_ms", "multiplier": 1.0, "label": "Approach Vn -> Scour V1"},
                ],
            },
        ],
    },
    "wood_residential": {
        "project_title": "North American Residential Wood Framing — NDS-2024 Calculation Book",
        "project_no": "WD-2027-04",
        "members": [
            {
                "member_ref": "JOIST-1",
                "title": "2x10 DF-L No.2 Floor Joist (12 ft)",
                "calculator": "calc_wood_beam_nds",
                "unit_system": "US",
                "params": {"b_in": 1.5, "d_in": 9.25, "n_plies": 1, "span_ft": 12.0, "uniform_load_kip_ft": 0.075, "species_grade": "DF-L_No2"},
            },
            {
                "member_ref": "HDR-1",
                "title": "Double (2) 2x12 DF-L No.2 Window Header",
                "calculator": "calc_wood_beam_nds",
                "unit_system": "US",
                "params": {"b_in": 1.5, "d_in": 11.25, "n_plies": 2, "span_ft": 10.0, "uniform_load_kip_ft": 0.28, "species_grade": "DF-L_No2", "load_duration": "snow", "repetitive_member": False},
            },
            {
                "member_ref": "STUD-1",
                "title": "2x6 DF-L No.2 Exterior Wind Bearing Stud",
                "calculator": "calc_wood_column_stud_nds",
                "unit_system": "US",
                "params": {"b_in": 1.5, "d_in": 5.5, "unbraced_lx_ft": 10.0, "unbraced_ly_ft": 1.0, "applied_axial_kip": 2.5, "lateral_wind_psf": 25.0, "species_grade": "DF-L_No2"},
                "load_links": [
                    {"source_ref": "JOIST-1", "source_output": "end_reaction_kn", "target_param": "applied_axial_kn", "multiplier": 4.0, "label": "2-Story Roof + Floor Joist Reactions -> Stud P"},
                ],
            },
            {
                "member_ref": "SW-1",
                "title": "10 ft x 8 ft OSB Seismic Shear Wall & Hold-Down",
                "calculator": "calc_wood_shear_wall_nds_sdpws",
                "unit_system": "US",
                "params": {"wall_length_ft": 10.0, "wall_height_ft": 8.0, "sheathing_nail_spec": "OSB_15_32_8d_4in", "applied_shear_kip": 2.5, "dead_load_kip_ft": 0.25, "hold_down_cap_kip": 6.0},
            },
        ],
    },
    "steel_warehouse_full": {
        "project_title": "Steel Warehouse Gravity Load Path — Beam -> Shear Tab -> Column -> Base Plate -> Footing",
        "project_no": "STL-2027-01",
        "members": [
            {
                "member_ref": "BM-1",
                "title": "Roof Girder W24x76 (AISC 360 LTB & Shear)",
                "calculator": "calc_steel_beam_bending_shear_aisc",
                "unit_system": "US",
                "params": {"section_name": "W24x76", "d_in": 23.9, "bf_in": 8.99, "tf_in": 0.68, "tw_in": 0.44, "sx_in3": 176.0, "zx_in3": 200.0, "iy_in4": 82.5, "j_in4": 2.68, "cw_in6": 11100.0, "unbraced_lb_ft": 8.0, "fy_ksi": 50.0, "applied_mu_kip_ft": 380.0, "applied_vu_kip": 42.0},
            },
            {
                "member_ref": "CONN-1",
                "title": "AISC Shear Tab (4x 3/4 in A325-N + 1/4 in Weld)",
                "calculator": "calc_steel_connection_bolt_weld_aisc",
                "unit_system": "US",
                "params": {"bolt_grade": "A325_N", "n_bolts": 4},
                "load_links": [
                    {"source_ref": "BM-1", "source_output": "inputs.applied_vu_kn", "target_param": "vu_kn", "multiplier": 1.0, "label": "Beam End Shear Vu -> Shear Tab"},
                ],
            },
            {
                "member_ref": "COL-1",
                "title": "Steel Column W14x90 (14 ft, AISC E3)",
                "calculator": "calc_steel_column_strut_buckling",
                "unit_system": "US",
                "params": {"section_name": "W14x90", "area_in2": 26.5, "ix_in4": 999.0, "iy_in4": 362.0, "unbraced_lx_ft": 14.0, "unbraced_ly_ft": 14.0, "fy_ksi": 50.0, "delta_temp_c": 0.0},
                "load_links": [
                    {"source_ref": "CONN-1", "source_output": "reaction_transfer_out_kn", "target_param": "applied_axial_kn", "multiplier": 4.0, "label": "4 Framing Beams -> Column Axial Pu"},
                ],
            },
            {
                "member_ref": "BP-1",
                "title": "W14x90 Base Plate + 4x 1 in ACI 318 Anchors",
                "calculator": "calc_steel_base_plate_anchor_aci318",
                "unit_system": "US",
                "params": {"mu_kip_ft": 130.0, "vu_kip": 12.0},
                "load_links": [
                    {"source_ref": "COL-1", "source_output": "inputs.applied_axial_kn", "target_param": "pu_kn", "multiplier": 1.0, "label": "Column Axial Pu -> Base Plate Bearing"},
                ],
            },
            {
                "member_ref": "FTG-1",
                "title": "ACI 318 Spread Footing 10x10 ft (Punching)",
                "calculator": "calc_rc_footing_punching_shear_401",
                "unit_system": "US",
                "params": {"footing_lx_m": 10.0, "footing_ly_m": 10.0, "thickness_h_mm": 24.0, "cover_mm": 3.0, "col_cx_mm": 20.0, "col_cy_mm": 20.0, "fc_ksi": 4.0, "fy_ksi": 60.0, "as_x_mm2_m": 0.85},
                "load_links": [
                    {"source_ref": "BP-1", "source_output": "bearing_load_out_kn", "target_param": "pu_kn", "multiplier": 1.0, "label": "Base Plate Bearing -> Footing Pu"},
                ],
            },
        ],
    },
    "commercial_composite_core": {
        "project_title": "Commercial Composite Steel Floor + ACI 318 RC Core Shear Wall — Load-Linked Submittal",
        "project_no": "COM-2027-01",
        "members": [
            {
                "member_ref": "CB-1",
                "title": "Composite Floor Beam W18x35 (30 ft, 2 in Deck)",
                "calculator": "calc_steel_composite_beam_aisc",
                "unit_system": "US",
                "params": {"section_name": "W18x35", "span_ft": 30.0, "beam_spacing_ft": 10.0, "n_studs_half_span": 18, "applied_mu_kip_ft": 324.5, "applied_vu_kip": 31.92},
            },
            {
                "member_ref": "CONN-1",
                "title": "AISC Shear Tab (4x 3/4 in A325-N + 1/4 in Weld)",
                "calculator": "calc_steel_connection_bolt_weld_aisc",
                "unit_system": "US",
                "params": {"bolt_grade": "A325_N", "n_bolts": 4},
                "load_links": [
                    {"source_ref": "CB-1", "source_output": "end_reaction_out_kn", "target_param": "vu_kn", "multiplier": 1.0, "label": "Composite Beam End Shear Vu -> Shear Tab"},
                ],
            },
            {
                "member_ref": "COL-1",
                "title": "Steel Column W14x90 (14 ft, AISC E3)",
                "calculator": "calc_steel_column_strut_buckling",
                "unit_system": "US",
                "params": {"section_name": "W14x90", "area_in2": 26.5, "ix_in4": 999.0, "iy_in4": 362.0, "unbraced_lx_ft": 14.0, "unbraced_ly_ft": 14.0, "fy_ksi": 50.0, "delta_temp_c": 0.0},
                "load_links": [
                    {"source_ref": "CONN-1", "source_output": "reaction_transfer_out_kn", "target_param": "applied_axial_kn", "multiplier": 4.0, "label": "4 Floor Levels -> Column Axial Pu"},
                ],
            },
            {
                "member_ref": "BP-1",
                "title": "W14x90 Base Plate + 4x 1 in ACI 318 Anchors",
                "calculator": "calc_steel_base_plate_anchor_aci318",
                "unit_system": "US",
                "params": {"mu_kip_ft": 130.0, "vu_kip": 12.0},
                "load_links": [
                    {"source_ref": "COL-1", "source_output": "inputs.applied_axial_kn", "target_param": "pu_kn", "multiplier": 1.0, "label": "Column Axial Pu -> Base Plate Bearing"},
                ],
            },
            {
                "member_ref": "CSW-1",
                "title": "ACI 318 Ch. 18 Special RC Core Shear Wall (15 ft x 12 in)",
                "calculator": "calc_rc_shear_wall_aci318",
                "unit_system": "US",
                "params": {"lw_in": 177.2, "tw_in": 11.8, "hw_in": 472.4, "pu_kip": 540.0, "mu_kip_ft": 5530.0, "vu_kip": 303.5},
            },
        ],
    },
    "asce7_lateral_building_complete": {
        "project_title": "4-Story Seismic Building — ASCE 7-22 Lateral -> Shear Wall -> Beam-Column -> Base Plate -> Flat Slab",
        "project_no": "LAT-2027-50",
        "members": [
            {
                "member_ref": "LAT-1",
                "title": "ASCE 7-22 Seismic ELF & Wind MWFRS (4-Story SDC D)",
                "calculator": "calc_asce7_seismic_wind_loads",
                "unit_system": "US",
                "params": {"sds_g": 1.0, "sd1_g": 0.60, "n_stories": 4, "story_height_ft": 12.0, "typical_story_weight_kip": 1011.6, "wind_speed_mph": 115.0},
            },
            {
                "member_ref": "CSW-1",
                "title": "ACI 318 Ch. 18 RC Core Shear Wall (Linked from ASCE 7-22)",
                "calculator": "calc_rc_shear_wall_aci318",
                "unit_system": "US",
                "params": {"lw_in": 177.2, "tw_in": 11.8, "hw_in": 472.4, "pu_kip": 540.0, "mu_kip_ft": 5530.0},
                "load_links": [
                    {"source_ref": "LAT-1", "source_output": "single_line_shear_kn", "target_param": "vu_kn", "multiplier": 1.0, "label": "ASCE 7-22 Single-Line Shear -> RC Shear Wall Vu"},
                ],
            },
            {
                "member_ref": "BC-1",
                "title": "AISC 360-22 Ch. H Steel Beam-Column W14x90 (H1-1a + B1)",
                "calculator": "calc_steel_beam_column_aisc",
                "unit_system": "US",
                "params": {"section_name": "W14x90", "pu_kip": 247.3, "mux_kip_ft": 191.8, "muy_kip_ft": 33.2, "vu_kip": 31.5},
            },
            {
                "member_ref": "BP-1",
                "title": "W14x90 Base Plate + ACI 318 Ch. 17 Anchor Bolts",
                "calculator": "calc_steel_base_plate_anchor_aci318",
                "unit_system": "US",
                "params": {"mu_kip_ft": 130.0, "vu_kip": 12.0},
                "load_links": [
                    {"source_ref": "BC-1", "source_output": "inputs.pu_kn", "target_param": "pu_kn", "multiplier": 1.0, "label": "Beam-Column Pu -> Base Plate Bearing"},
                ],
            },
            {
                "member_ref": "FS-1",
                "title": "ACI 318-19 Flat Slab Punching & Stud Rails (9 in Slab)",
                "calculator": "calc_rc_two_way_slab_punching_aci318",
                "unit_system": "US",
                "params": {"column_location": "interior", "slab_thick_h_in": 9.0, "vu_kip": 116.9, "msc_kip_ft": 70.1},
            },
        ],
    },
    "eurocode_eu_steel_rc_frame": {
        "project_title": "Eurocode 2 & 3 (EN 1992 / EN 1993) Mixed Steel-RC Frame — EU/UK Calculation Book",
        "project_no": "EU-2027-01",
        "members": [
            {
                "member_ref": "EC3-B1",
                "title": "EN 1993-1-1 Floor Beam IPE300 S355 (Class 1 + LTB)",
                "calculator": "calc_eurocode3_steel_member_en1993",
                "unit_system": "SI",
                "params": {"section_name": "IPE300", "steel_grade": "S355", "span_m": 6.0, "lcr_y_m": 6.0, "lcr_z_m": 3.0, "ned_kn": 40.0, "my_ed_kn_m": 95.0, "vz_ed_kn": 75.0, "sls_udl_kn_m": 14.0},
            },
            {
                "member_ref": "EC3-C1",
                "title": "EN 1993-1-1 Steel Column HEB260 S355 (Linked from EC3-B1)",
                "calculator": "calc_eurocode3_steel_member_en1993",
                "unit_system": "SI",
                "params": {"section_name": "HEB260", "steel_grade": "S355", "span_m": 4.0, "lcr_y_m": 4.0, "lcr_z_m": 4.0, "my_ed_kn_m": 85.0, "vz_ed_kn": 45.0, "sls_udl_kn_m": 0.0},
                "load_links": [
                    {"source_ref": "EC3-B1", "source_output": "inputs.vz_ed_kn", "target_param": "ned_kn", "multiplier": 4.0, "label": "4-Story Beam Shear -> EC3 Column NEd"},
                ],
            },
            {
                "member_ref": "EC2-B1",
                "title": "EN 1992-1-1 RC Transfer Beam C30/37 (ULS + Crack Width wk)",
                "calculator": "calc_eurocode2_rc_beam_column_en1992",
                "unit_system": "SI",
                "params": {"b_mm": 300.0, "h_mm": 550.0, "fck_mpa": 30.0, "as_prov_mm2": 1571.0, "med_kn_m": 210.0, "ved_kn": 140.0, "span_m": 6.5},
            },
            {
                "member_ref": "EC2-C1",
                "title": "EN 1992-1-1 RC Column 400x400 C30/37 (Linked from EC2-B1)",
                "calculator": "calc_eurocode2_rc_beam_column_en1992",
                "unit_system": "SI",
                "params": {"b_mm": 400.0, "h_mm": 400.0, "fck_mpa": 30.0, "as_prov_mm2": 1608.0, "as_comp_mm2": 1608.0, "med_kn_m": 110.0, "ved_kn": 85.0, "span_m": 3.8},
                "load_links": [
                    {"source_ref": "EC2-B1", "source_output": "inputs.ved_kn", "target_param": "ned_kn", "multiplier": 6.0, "label": "RC Transfer Shear -> EC2 Column NEd"},
                ],
            },
        ],
    },
    "commercial_steel_cfs_envelope": {
        "project_title": "Commercial Steel Moment Frame + Cold-Formed Curtain Wall — DG4 & AISI S100 Book",
        "project_no": "MF-2027-01",
        "members": [
            {
                "member_ref": "EP-1",
                "title": "AISC DG4 4-Bolt Extended Moment End-Plate (W24x76)",
                "calculator": "calc_steel_moment_end_plate_aisc_dg4",
                "unit_system": "US",
                "params": {"end_plate_type": "4E", "beam_d_in": 23.9, "beam_bf_in": 8.99, "plate_bp_in": 10.0, "plate_tp_in": 1.0, "bolt_dia_in": 1.0, "mu_kip_ft": 309.78, "vu_kip": 40.47},
            },
            {
                "member_ref": "CFS-1",
                "title": "AISI S100 Exterior Wind Stud 600S162-54 (DSM)",
                "calculator": "calc_cfs_stud_joist_aisi_s100",
                "unit_system": "US",
                "params": {"section_name": "600S162-54", "fy_ksi": 50.0, "span_ft": 12.0, "stud_spacing_in": 16.0, "axial_pu_kip": 1.80, "lateral_wind_psf": 30.0},
            },
            {
                "member_ref": "BC-1",
                "title": "AISC 360-22 Ch. H Column W14x90 (Linked from EP-1)",
                "calculator": "calc_steel_beam_column_aisc",
                "unit_system": "US",
                "params": {"section_name": "W14x90", "pu_kip": 247.3, "muy_kip_ft": 33.2, "vu_kip": 31.5},
                "load_links": [
                    {"source_ref": "EP-1", "source_output": "inputs.mu_kn_m", "target_param": "mux_kn_m", "multiplier": 0.9, "label": "Moment End-Plate Mu -> Column Mux"},
                ],
            },
        ],
    },
    "seismic_rbs_csa_frame": {
        "project_title": "North American Seismic SMF & Canadian Steel Frame — AISC 358-22 RBS + CSA S16-24 Book",
        "project_no": "SMF-2027-44",
        "members": [
            {
                "member_ref": "RBS-1",
                "title": "AISC 358-22 Ch. 5 Exterior RBS Dogbone (W24x76 -> W14x159)",
                "calculator": "calc_aisc358_rbs_moment_connection",
                "unit_system": "SI",
                "params": {"beam_section": "W24x76", "column_section": "W14x159", "sidedness": "exterior", "bay_clear_span_m": 8.5, "story_height_m": 4.0, "gravity_shear_at_rbs_kn": 95.0, "col_axial_puc_kn": 1400.0},
            },
            {
                "member_ref": "CSA-B1",
                "title": "CSA S16-24 Floor Girder W460x74 350W (9.0 m Span)",
                "calculator": "calc_csa_s16_steel_member",
                "unit_system": "SI",
                "params": {"section_name": "W460x74", "steel_grade": "350W", "span_m": 9.0, "unbraced_lu_m": 3.0, "effective_klx_m": 9.0, "effective_kly_m": 3.0, "cf_axial_kn": 0.0, "mfx_kn_m": 360.0, "vf_shear_kn": 180.0, "service_w_kn_m": 14.0},
            },
            {
                "member_ref": "CSA-C1",
                "title": "CSA S16-24 Column W310x60 350W (Linked from Girder Shear)",
                "calculator": "calc_csa_s16_steel_member",
                "unit_system": "SI",
                "params": {"section_name": "W310x60", "steel_grade": "350W", "span_m": 4.0, "unbraced_lu_m": 4.0, "effective_klx_m": 4.0, "effective_kly_m": 4.0, "mfx_kn_m": 95.0, "vf_shear_kn": 60.0},
                "load_links": [
                    {"source_ref": "CSA-B1", "source_output": "inputs.vf_shear_kn", "target_param": "cf_axial_kn", "multiplier": 3.0, "label": "3-Story Girder Shear -> CSA Column Cf"},
                ],
            },
        ],
    },
    "eurocode_2_3_7_complete": {
        "project_title": "Complete Eurocode 2 + 3 + 7 Building & Geotech Submittal (EN 1992/1993/1997)",
        "project_no": "EC-2027-44",
        "members": [
            {
                "member_ref": "EC3-B1",
                "title": "EN 1993-1-1 Floor Beam IPE300 S355 (Class 1 + LTB)",
                "calculator": "calc_eurocode3_steel_member_en1993",
                "unit_system": "SI",
                "params": {"section_name": "IPE300", "steel_grade": "S355", "span_m": 6.0, "lcr_y_m": 6.0, "lcr_z_m": 3.0, "ned_kn": 40.0, "my_ed_kn_m": 95.0, "vz_ed_kn": 75.0, "sls_udl_kn_m": 14.0},
            },
            {
                "member_ref": "EC2-B1",
                "title": "EN 1992-1-1 RC Transfer Beam C30/37 (ULS + Crack Width wk)",
                "calculator": "calc_eurocode2_rc_beam_column_en1992",
                "unit_system": "SI",
                "params": {"b_mm": 300.0, "h_mm": 550.0, "fck_mpa": 30.0, "as_prov_mm2": 1571.0, "med_kn_m": 210.0, "ved_kn": 140.0, "span_m": 6.5},
            },
            {
                "member_ref": "EC7-P1",
                "title": "EN 1997-1 Axial Bored Pile 750 mm x 18 m (Linked from EC2 Transfer)",
                "calculator": "calc_eurocode7_pile_foundation_en1997",
                "unit_system": "SI",
                "params": {"pile_type": "bored", "soil_profile": "cohesive", "pile_diameter_m": 0.75, "pile_length_m": 18.0, "qk_variable_kn": 250.0, "cu_shaft_kpa": 65.0, "adhesion_alpha": 0.50},
                "load_links": [
                    {"source_ref": "EC2-B1", "source_output": "inputs.ved_kn", "target_param": "gk_permanent_kn", "multiplier": 5.0, "label": "5-Story RC Transfer Shear -> EC7 Pile Gk"},
                ],
            },
            {
                "member_ref": "EC7-W1",
                "title": "EN 1997-1 Cantilever Retaining Wall 4.5 m (GEO/Annex D/STR)",
                "calculator": "calc_eurocode7_retaining_wall_en1997",
                "unit_system": "SI",
                "params": {"wall_height_m": 4.5, "base_width_m": 3.2, "toe_width_m": 0.85, "stem_thickness_m": 0.40, "phi_backfill_k_deg": 32.0, "surcharge_qk_kpa": 10.0},
            },
        ],
    },
    "seismic_buep_ec5_v49": {
        "project_title": "v4.9 Frontier Package — AISC 358-22 BUEP/WUF-W Seismic Moment Connections + Eurocode 5 Timber",
        "project_no": "FR-2027-49",
        "members": [
            {
                "member_ref": "BUEP-1",
                "title": "AISC 358-22 Ch. 6 4ES Extended End-Plate (W24x76 -> W14x159)",
                "calculator": "calc_aisc358_buep_wufw_seismic_connection",
                "unit_system": "SI",
                "params": {"connection_type": "BSEEP_4ES", "beam_section": "W24x76", "column_section": "W14x159", "bay_clear_span_m": 8.5, "story_height_m": 4.0, "gravity_shear_kn": 80.0, "bolt_diameter_mm": 38.1, "end_plate_thickness_mm": 38.0, "end_plate_width_bp_mm": 260.0, "doubler_plate_thickness_mm": 12.0},
            },
            {
                "member_ref": "WUFW-1",
                "title": "AISC 358-22 Ch. 8 WUF-W Seismic Moment Connection (W24x76 -> W14x159)",
                "calculator": "calc_aisc358_buep_wufw_seismic_connection",
                "unit_system": "SI",
                "params": {"connection_type": "WUF_W", "beam_section": "W24x76", "column_section": "W14x159", "bay_clear_span_m": 8.5, "story_height_m": 4.0, "gravity_shear_kn": 80.0, "doubler_plate_thickness_mm": 12.0},
            },
            {
                "member_ref": "EC5-B1",
                "title": "Eurocode 5 (EN 1995-1-1) GL28h Glulam Floor Beam (6.0 m)",
                "calculator": "calc_eurocode5_timber_member_en1995",
                "unit_system": "SI",
                "params": {"timber_grade": "GL28h", "service_class": 1, "load_duration_class": "medium", "b_mm": 160.0, "h_mm": 480.0, "span_m": 6.0, "unbraced_lef_m": 2.0, "my_ed_kn_m": 60.0, "vz_ed_kn": 40.0, "nc_ed_kn": 0.0, "g_k_kn_m": 3.5, "q_k_kn_m": 4.5},
            },
            {
                "member_ref": "EC5-C1",
                "title": "Eurocode 5 (EN 1995-1-1) GL24h Timber Column (Linked from EC5-B1)",
                "calculator": "calc_eurocode5_timber_member_en1995",
                "unit_system": "SI",
                "params": {"timber_grade": "GL24h", "service_class": 1, "load_duration_class": "medium", "b_mm": 200.0, "h_mm": 200.0, "span_m": 3.6, "unbraced_lef_m": 3.6, "my_ed_kn_m": 4.0, "vz_ed_kn": 5.0, "g_k_kn_m": 0.0, "q_k_kn_m": 0.0},
                "load_links": [
                    {"source_ref": "EC5-B1", "source_output": "inputs.vz_ed_kn", "target_param": "nc_ed_kn", "multiplier": 2.0, "label": "Glulam Beam End Shear -> EC5 Timber Column NcEd"},
                ],
            },
        ],
    },
}


def _http_bytes(
    url: str,
    *,
    payload: dict[str, Any],
    api_key: str = "",
    timeout: int = 45,
) -> tuple[int, dict[str, str], bytes]:
    headers = {
        "User-Agent": USER_AGENT,
        "Content-Type": "application/json",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), method="POST", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as he:
        return he.code, dict(he.headers), he.read()


def _load_book_payload(file_path: str, preset: str) -> dict[str, Any]:
    if file_path:
        return json.loads(Path(file_path).read_text(encoding="utf-8"))
    if preset not in DEFAULT_BOOK_PRESETS:
        raise ValueError(f"Unknown preset '{preset}'. Choose from: {', '.join(sorted(DEFAULT_BOOK_PRESETS))}")
    return json.loads(json.dumps(DEFAULT_BOOK_PRESETS[preset]))


def cmd_book_summary(file_path: str, preset: str, api_base: str) -> int:
    payload = _load_book_payload(file_path, preset)
    status, data = _http_json(f"{api_base.rstrip('/')}/api/v1/demo/book/summary", method="POST", payload=payload, timeout=35)
    print(json.dumps(data, indent=2, ensure_ascii=False), file=sys.stdout if status == 200 else sys.stderr)
    return 0 if status == 200 else 1


def cmd_book_import(csv_path: str, unit_system: str, fmt: str, out_path: str, title: str, api_key: str, api_base: str) -> int:
    csv_text = Path(csv_path).read_text(encoding="utf-8-sig")
    body = {
        "csv_text": csv_text,
        "unit_system": unit_system.upper(),
        "project_title": title or f"FEM Import — {Path(csv_path).stem}",
    }
    endpoint = f"{api_base.rstrip('/')}/api/v1/book/import-csv" if api_key else f"{api_base.rstrip('/')}/api/v1/demo/book/import-csv"
    status, data = _http_json(endpoint, method="POST", payload=body, api_key=api_key, timeout=40)
    if status != 200 or not isinstance(data, dict):
        print(json.dumps(data, indent=2, ensure_ascii=False), file=sys.stderr)
        return 1
    if fmt == "summary":
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0
    if not api_key:
        print("Error: CIVCALC_API_KEY (or --api-key) is required to export PDF/Word Calculation Books.", file=sys.stderr)
        return 2
    if not out_path:
        out_path = f"{Path(csv_path).stem}_book.{fmt}"
    book_payload = {
        "project_title": body["project_title"],
        "members": data.get("members") or [],
    }
    st2, hdrs, raw = _http_bytes(f"{api_base.rstrip('/')}/api/v1/book/{fmt.lower()}", payload=book_payload, api_key=api_key)
    if st2 != 200:
        print(raw.decode("utf-8", errors="replace"), file=sys.stderr)
        return 1
    Path(out_path).write_bytes(raw)
    bid = hdrs.get("x-civcalc-bundle-id") or hdrs.get("X-CivCalc-Bundle-Id") or "OK"
    print(f"Imported {len(book_payload['members'])} members & exported {out_path} ({len(raw):,} bytes) | Bundle: {bid}")
    return 0


def cmd_book_export(file_path: str, preset: str, fmt: str, out_path: str, api_key: str, api_base: str) -> int:
    if not api_key:
        print("Error: CIVCALC_API_KEY (or --api-key) is required to export PDF/Word Calculation Books. Run `civcalc register-free you@domain.com` for 100 free credits/mo.", file=sys.stderr)
        return 2
    payload = _load_book_payload(file_path, preset)
    status, hdrs, raw = _http_bytes(f"{api_base.rstrip('/')}/api/v1/book/{fmt.lower()}", payload=payload, api_key=api_key)
    if status != 200:
        print(raw.decode("utf-8", errors="replace"), file=sys.stderr)
        return 1
    target = Path(out_path)
    target.write_bytes(raw)
    bid = hdrs.get("x-civcalc-bundle-id") or hdrs.get("X-CivCalc-Bundle-Id") or "OK"
    links = hdrs.get("x-civcalc-load-links") or hdrs.get("X-CivCalc-Load-Links") or "0"
    print(f"Exported {target} ({len(raw):,} bytes) | Bundle: {bid} | Load Links: {links}")
    return 0


def cmd_exhibit(calculator: str, params_json: str, fmt: str, out_path: str, unit_system: str, project_title: str, api_key: str, api_base: str) -> int:
    if not api_key:
        print("Error: CIVCALC_API_KEY (or --api-key) is required to export PDF/Word exhibits. Run `civcalc register-free you@domain.com` for 100 free credits/mo.", file=sys.stderr)
        return 2
    payload = {
        "calculator": calculator,
        "params": json.loads(params_json),
        "unit_system": unit_system.upper(),
        "project_title": project_title or f"CivCalc Exhibit — {calculator}",
    }
    status, hdrs, raw = _http_bytes(f"{api_base.rstrip('/')}/api/v1/exhibit/{fmt.lower()}", payload=payload, api_key=api_key)
    if status != 200:
        print(raw.decode("utf-8", errors="replace"), file=sys.stderr)
        return 1
    target = Path(out_path)
    target.write_bytes(raw)
    vid = hdrs.get("x-civcalc-verification-id") or hdrs.get("X-CivCalc-Verification-Id") or "OK"
    print(f"Exported {target} ({len(raw):,} bytes) | Receipt: {vid}")
    return 0


def register_free_key(email: str, api_base: str = DEFAULT_API_BASE) -> int:
    status, data = _http_json(
        f"{api_base.rstrip('/')}/api/v1/keys/register",
        method="POST",
        payload={"email": email},
    )
    print(json.dumps(data, indent=2, ensure_ascii=False), file=sys.stdout if status in (200, 201) else sys.stderr)
    return 0 if status in (200, 201) else 1


def _extract_jsonrpc_body(raw: str) -> str:
    stripped = raw.strip()
    if not stripped:
        return ""
    if stripped.startswith("{") or stripped.startswith("["):
        return stripped
    # Handle Server-Sent Events (text/event-stream) responses gracefully
    data_lines = []
    for ln in stripped.splitlines():
        if ln.startswith("data:"):
            payload = ln[5:].strip()
            if payload and payload != "[DONE]":
                data_lines.append(payload)
    return "\n".join(data_lines) if data_lines else stripped


def forward_stdio(endpoint: str, api_key: str) -> None:
    session_id = ""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "User-Agent": USER_AGENT,
        }
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        if session_id:
            headers["Mcp-Session-Id"] = session_id
        req = urllib.request.Request(endpoint, data=line.encode("utf-8"), method="POST", headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                sid = resp.headers.get("Mcp-Session-Id")
                if sid:
                    session_id = sid
                if resp.status == 202:
                    continue
                out = _extract_jsonrpc_body(resp.read().decode("utf-8", errors="replace"))
                if out:
                    sys.stdout.write(out + "\n")
                    sys.stdout.flush()
        except urllib.error.HTTPError as he:
            err_body = he.read().decode("utf-8", errors="replace")
            try:
                req_id = json.loads(line).get("id")
            except Exception:
                req_id = None
            err = {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32000, "message": f"HTTP {he.code}: {err_body[:400]}"},
            }
            sys.stdout.write(json.dumps(err) + "\n")
            sys.stdout.flush()
        except Exception as exc:
            err = {"jsonrpc": "2.0", "id": None, "error": {"code": -32000, "message": str(exc)}}
            sys.stdout.write(json.dumps(err) + "\n")
            sys.stdout.flush()


def cmd_hydro_cfd(
    mode: str,
    scenario: str,
    unit: str,
    params_json: str,
    out_dir: str,
    no_plot: bool = False,
) -> int:
    try:
        from civcalc_mcp import hydro_cfd_local as hc
    except ImportError as exc:
        print(
            f"HydroCFD local engine requires optional numerical extras ({exc}).\n"
            "Install locally (100% CPU, zero cloud uploads):\n"
            "  pip install 'inlux-civcalc[cfd]'",
            file=sys.stderr,
        )
        return 2
    try:
        extra = json.loads(params_json) if params_json.strip() else {}
        if not isinstance(extra, dict):
            raise ValueError("--params must be a JSON object")
    except Exception as exc:
        print(f"Invalid --params JSON: {exc}", file=sys.stderr)
        return 2
    if scenario.strip():
        extra["scenario"] = scenario.strip()
    extra["unit_system"] = unit.upper()
    extra["export_plot"] = not no_plot
    res = hc.dispatch_hydro_cfd(mode, extra, cloud_safe_cap=False, output_dir=out_dir)
    print(json.dumps({
        "engine": res.get("engine"),
        "solver_mode": res.get("solver_mode"),
        "unit_system": res.get("unit_system"),
        "grid": res.get("grid") or res.get("grid_3d"),
        "metrics_si": res.get("metrics_si"),
        "metrics_us": res.get("metrics_us"),
        "deliverables": res.get("deliverables"),
        "scope_notice": res.get("scope_notice"),
    }, indent=2))
    return 0


def cmd_swmm(
    ledger_path: str,
    rainfall: float,
    tailwater: float,
    unit: str,
    out_dir: str,
    no_plot: bool = False,
) -> int:
    try:
        from civcalc_mcp import hydro_cfd_local as hc
    except ImportError as exc:
        print(
            f"SWMM local engine requires optional numerical extras ({exc}).\n"
            "Install locally:\n"
            "  pip install 'inlux-civcalc[cfd]'",
            file=sys.stderr,
        )
        return 2
    u_norm = unit.upper()
    rain_mm_hr = rainfall * hc.IN_TO_MM if u_norm == "US" else rainfall
    tw_m = tailwater * hc.FT_TO_M if u_norm == "US" else tailwater
    ledger_csv = Path(ledger_path).read_text(encoding="utf-8") if ledger_path.strip() else ""
    res = hc.run_swmm_1d_dynamic(
        ledger_csv=ledger_csv,
        rainfall_mm_hr=rain_mm_hr,
        tailwater_el_m=tw_m,
        unit_system=u_norm,
        output_dir=out_dir,
        export_plot=not no_plot,
    )
    print(json.dumps({
        "engine": res.get("engine"),
        "solver_mode": res.get("solver_mode"),
        "used_native_pyswmm": res.get("used_native_pyswmm"),
        "unit_system": res.get("unit_system"),
        "metrics_si": res.get("metrics_si"),
        "metrics_us": res.get("metrics_us"),
        "deliverables": res.get("deliverables"),
        "scope_notice": res.get("scope_notice"),
    }, indent=2))
    return 0


def main_mcp(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="CivCalc Verify MCP Stdio-to-Streamable-HTTP Bridge")
    parser.add_argument("--version", action="version", version=f"inlux-civcalc {__version__}")
    parser.add_argument("--endpoint", default=os.environ.get("CIVCALC_MCP_URL", DEFAULT_ENDPOINT))
    parser.add_argument("--api-key", default=os.environ.get("CIVCALC_API_KEY", ""))
    parser.add_argument("--register-free", metavar="EMAIL", help="Register a free 100-credit/mo CivCalc API key")
    args = parser.parse_args(argv)

    if args.register_free:
        raise SystemExit(register_free_key(args.register_free))
    forward_stdio(args.endpoint, args.api_key)


def main(argv: list[str] | None = None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    # Backward compatibility: `civcalc --register-free ...` or `--endpoint ...`
    if not argv:
        argv = ["--help"]
    elif argv[0].startswith("--") and argv[0] not in ("-h", "--help", "--version"):
        main_mcp(argv)
        return

    parser = argparse.ArgumentParser(
        prog="civcalc",
        description="CivCalc Verify by INLUX — Deterministic Civil, Structural, Hydraulic, Geotech & Electrical CLI + MCP Bridge",
    )
    parser.add_argument("--version", action="version", version=f"inlux-civcalc {__version__}")
    sub = parser.add_subparsers(dest="command")

    p_lk = sub.add_parser("lookup", help="Look up AISC v16 / CISC / AS 4100 / JIS / EN / UKB steel section properties (2,169 shapes, free)")
    p_lk.add_argument("query", help="Section designation or family (e.g. W14x90, W310x60, HSS8x8, IPE300, UKB406, H350)")
    p_lk.add_argument("--limit", type=int, default=10, help="Max rows to display")
    p_lk.add_argument("--json", action="store_true", help="Output raw JSON")
    p_lk.add_argument("--refresh", action="store_true", help="Refresh cached 2,143-shape catalog")

    p_ls = sub.add_parser("list", help="List all 60 deterministic SI/US/Eurocode/CSA engineering kernels (free)")
    p_ls.add_argument("--pillar", default="", help="Filter by discipline (hydraulics, structural, geotech, electrical)")
    p_ls.add_argument("--json", action="store_true", help="Output raw JSON")
    p_ls.add_argument("--api-base", default=os.environ.get("CIVCALC_API_BASE", DEFAULT_API_BASE))

    p_dm = sub.add_parser("demo", help="Run a free zero-auth SHA-256 verified calculation")
    p_dm.add_argument("calculator", nargs="?", default="calc_bridge_scour_hec18", help="Calculator ID")
    p_dm.add_argument("--params", default="", help="JSON parameter object")
    p_dm.add_argument("--unit", default="SI", choices=["SI", "US", "si", "us"])
    p_dm.add_argument("--json", action="store_true")
    p_dm.add_argument("--api-base", default=os.environ.get("CIVCALC_API_BASE", DEFAULT_API_BASE))

    p_rn = sub.add_parser("run", help="Run a verified engineering kernel (uses CIVCALC_API_KEY if set, else demo)")
    p_rn.add_argument("calculator", help="Exact calculator name (run `civcalc list` to browse)")
    p_rn.add_argument("--params", required=True, help="JSON parameter object")
    p_rn.add_argument("--unit", default="SI", choices=["SI", "US", "si", "us"])
    p_rn.add_argument("--api-key", default=os.environ.get("CIVCALC_API_KEY", ""))
    p_rn.add_argument("--api-base", default=os.environ.get("CIVCALC_API_BASE", DEFAULT_API_BASE))

    p_au = sub.add_parser("audit", help="Adversarially verify an LLM or contractor engineering claim (SHA-256 receipt)")
    p_au.add_argument("calculator", help="Exact calculator name")
    p_au.add_argument("--params", required=True, help="JSON input parameters")
    p_au.add_argument("--claimed", required=True, help="JSON claimed output dict to audit")
    p_au.add_argument("--tolerance", type=float, default=2.0, help="Pass tolerance percent (default 2.0)")
    p_au.add_argument("--unit", default="SI", choices=["SI", "US", "si", "us"])
    p_au.add_argument("--api-key", default=os.environ.get("CIVCALC_API_KEY", ""))
    p_au.add_argument("--api-base", default=os.environ.get("CIVCALC_API_BASE", DEFAULT_API_BASE))

    p_bs = sub.add_parser("book-summary", help="Verify a Load-Linked Multi-Member Calculation Book (free, no key)")
    p_bs.add_argument("--file", default="", help="Path to book JSON payload (optional; uses --preset if omitted)")
    p_bs.add_argument("--preset", default="rc_building", choices=sorted(DEFAULT_BOOK_PRESETS.keys()))
    p_bs.add_argument("--api-base", default=os.environ.get("CIVCALC_API_BASE", DEFAULT_API_BASE))

    p_bi = sub.add_parser("book-import", help="Import ETABS / STAAD.Pro / SAP2000 CSV/TSV force table into a Calculation Book")
    p_bi.add_argument("csv_file", help="Path to exported CSV/TSV member force table")
    p_bi.add_argument("--unit", default="AUTO", choices=["AUTO", "SI", "US", "auto", "si", "us"])
    p_bi.add_argument("--format", default="summary", choices=["summary", "pdf", "docx"])
    p_bi.add_argument("--out", default="", help="Output file path when --format pdf or docx")
    p_bi.add_argument("--title", default="", help="Project title for cover sheet")
    p_bi.add_argument("--api-key", default=os.environ.get("CIVCALC_API_KEY", ""))
    p_bi.add_argument("--api-base", default=os.environ.get("CIVCALC_API_BASE", DEFAULT_API_BASE))

    p_be = sub.add_parser("book-export", help="Export Load-Linked Multi-Member PE Calculation Book as PDF or Word (.docx)")
    p_be.add_argument("--file", default="", help="Path to book JSON payload (optional; uses --preset if omitted)")
    p_be.add_argument("--preset", default="rc_building", choices=sorted(DEFAULT_BOOK_PRESETS.keys()))
    p_be.add_argument("--format", default="pdf", choices=["pdf", "docx"])
    p_be.add_argument("--out", required=True, help="Output file path (.pdf or .docx)")
    p_be.add_argument("--api-key", default=os.environ.get("CIVCALC_API_KEY", ""))
    p_be.add_argument("--api-base", default=os.environ.get("CIVCALC_API_BASE", DEFAULT_API_BASE))

    p_ex = sub.add_parser("exhibit", help="Export single-member PE PDF or Editable Word (.docx) with embedded vector diagram")
    p_ex.add_argument("calculator", help="Exact calculator name")
    p_ex.add_argument("--params", required=True, help="JSON parameter object")
    p_ex.add_argument("--format", default="pdf", choices=["pdf", "docx"])
    p_ex.add_argument("--out", required=True, help="Output file path (.pdf or .docx)")
    p_ex.add_argument("--unit", default="SI", choices=["SI", "US", "si", "us"])
    p_ex.add_argument("--title", default="", help="Project title on submittal header")
    p_ex.add_argument("--api-key", default=os.environ.get("CIVCALC_API_KEY", ""))
    p_ex.add_argument("--api-base", default=os.environ.get("CIVCALC_API_BASE", DEFAULT_API_BASE))

    p_rg = sub.add_parser("register-free", help="Mint a free 100-credit/mo CivCalc API key")
    p_rg.add_argument("email", help="Email address for your free API key")
    p_rg.add_argument("--api-base", default=os.environ.get("CIVCALC_API_BASE", DEFAULT_API_BASE))

    p_mc = sub.add_parser("mcp", help="Run MCP JSON-RPC 2.0 stdio bridge for Claude Desktop / Cursor / Windsurf")
    p_mc.add_argument("--endpoint", default=os.environ.get("CIVCALC_MCP_URL", DEFAULT_ENDPOINT))
    p_mc.add_argument("--api-key", default=os.environ.get("CIVCALC_API_KEY", ""))

    p_hc = sub.add_parser("hydro-cfd", help="Run 100%% local CPU 2D/3D LBM-LES Visual CFD or SKM Cross-Section (requires `pip install inlux-civcalc[cfd]`)")
    p_hc.add_argument("--mode", default="cfd_2d", choices=["skm_2d", "cfd_2d", "cfd_3d"], help="HydroCFD solver mode")
    p_hc.add_argument("--scenario", default="", help="Preset scenario (e.g. bridge_pier_vortex, spur_dike_eddy, confluence_eddy, bridge_pier_3d_scour, drop_structure_3d_stilling, culvert_intake_3d_vortex)")
    p_hc.add_argument("--unit", default="SI", choices=["SI", "US", "si", "us"])
    p_hc.add_argument("--params", default="{}", help="Optional JSON dict overriding length_m, width_m, depth_m, u_inlet_ms, custom_obstacles, etc.")
    p_hc.add_argument("--out-dir", default="civcalc_hydro_cfd_out", help="Local directory for 300 DPI PNG/PDF plates, ParaView .vtk & OpenFOAM .zip")
    p_hc.add_argument("--no-plot", action="store_true", help="Skip 300 DPI matplotlib rendering")

    p_sw = sub.add_parser("swmm", help="Run 100%% local CPU EPA SWMM 5.2 Dynamic Wave / Standard-Step 1D culvert & HGL model")
    p_sw.add_argument("--ledger", default="", help="Optional path to drainage conduit CSV ledger")
    p_sw.add_argument("--rainfall", type=float, default=75.0, help="Design storm peak intensity (mm/hr in SI; in/hr in US)")
    p_sw.add_argument("--tailwater", type=float, default=2.60, help="Fixed outfall tailwater elevation (m in SI; ft in US)")
    p_sw.add_argument("--unit", default="SI", choices=["SI", "US", "si", "us"])
    p_sw.add_argument("--out-dir", default="civcalc_swmm_out", help="Local directory for EPA SWMM 5.2 .inp & 300 DPI HGL plate")
    p_sw.add_argument("--no-plot", action="store_true", help="Skip 300 DPI matplotlib rendering")

    args = parser.parse_args(argv)
    if args.command == "lookup":
        raise SystemExit(cmd_lookup(args.query, limit=args.limit, as_json=args.json, refresh=args.refresh))
    if args.command == "list":
        raise SystemExit(cmd_list(pillar=args.pillar, as_json=args.json, api_base=args.api_base))
    if args.command == "demo":
        raise SystemExit(cmd_demo(args.calculator, args.params, args.unit, args.json, args.api_base))
    if args.command == "run":
        raise SystemExit(cmd_run(args.calculator, args.params, args.unit, args.api_key, args.api_base))
    if args.command == "audit":
        raise SystemExit(cmd_audit(args.calculator, args.params, args.claimed, args.tolerance, args.unit, args.api_key, args.api_base))
    if args.command == "book-summary":
        raise SystemExit(cmd_book_summary(args.file, args.preset, args.api_base))
    if args.command == "book-import":
        raise SystemExit(cmd_book_import(args.csv_file, args.unit, args.format, args.out, args.title, args.api_key, args.api_base))
    if args.command == "book-export":
        raise SystemExit(cmd_book_export(args.file, args.preset, args.format, args.out, args.api_key, args.api_base))
    if args.command == "exhibit":
        raise SystemExit(cmd_exhibit(args.calculator, args.params, args.format, args.out, args.unit, args.title, args.api_key, args.api_base))
    if args.command == "register-free":
        raise SystemExit(register_free_key(args.email, api_base=args.api_base))
    if args.command == "hydro-cfd":
        raise SystemExit(cmd_hydro_cfd(args.mode, args.scenario, args.unit, args.params, args.out_dir, no_plot=args.no_plot))
    if args.command == "swmm":
        raise SystemExit(cmd_swmm(args.ledger, args.rainfall, args.tailwater, args.unit, args.out_dir, no_plot=args.no_plot))
    if args.command == "mcp":
        forward_stdio(args.endpoint, args.api_key)
        return
    parser.print_help()


if __name__ == "__main__":
    main()
