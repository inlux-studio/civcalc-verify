"""CivCalc Verify by INLUX — Zero-Dependency Engineering CLI & MCP Stdio Bridge.

Commands:
  civcalc lookup W14x90                  Instant 2,113-shape AISC/JIS/EN steel lookup (free, no key)
  civcalc list                           List all 38 SI/US engineering kernels & 4 chains (free)
  civcalc demo [calculator]              Run live SHA-256 verified demo calculation (free)
  civcalc audit <calc> --params --claimed  Audit an LLM/external engineering number against code truth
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
    cache_path = Path(tempfile.gettempdir()) / "inlux_civcalc_steel_catalog_v35.json"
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
        print(f"No steel sections matched '{query}' in 2,113 AISC/JIS/EN shapes.")
        print(f"Browse full catalog: {DEFAULT_WEB_BASE}/steel/")
        return 1
    print(f"CivCalc Verify — Steel Lookup '{query}' ({len(matches)} matches across 2,113 AISC/JIS/EN shapes)")
    print("-" * 98)
    print(f"{'Section':<18} {'Standard':<10} {'Area(in2)':>10} {'Area(mm2)':>10} {'Zx(in3)':>9} {'J(in4)':>9} {'Cw(in6)':>11}")
    print("-" * 98)
    for m in shown:
        print(
            f"{str(m['name']):<18} {str(m['standard']):<10} {m['area_in2']:>10.2f} "
            f"{float(m['area_mm2']):>10.1f} {float(m['zx_in3']):>9.2f} {float(m['j_in4']):>9.3f} {float(m['cw_in6']):>11.1f}"
        )
    print("-" * 98)
    print(f"Full AISC 360-16 flexure/shear/column buckling page: {shown[0]['web_url']}")
    print(f"Free live-formula .xlsx samples (no signup):         {DEFAULT_WEB_BASE}/samples/")
    print(f"38-in-1 PE Excel Workbook Pack ($19 one-time):       {WORKBOOK_CHECKOUT_URL}")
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
        params = DEFAULT_DEMO_PARAMS.get(calculator, DEFAULT_DEMO_PARAMS["calc_bridge_scour_hec18"])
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

    p_lk = sub.add_parser("lookup", help="Look up AISC v16 / JIS / EN steel section properties (2,113 shapes, free)")
    p_lk.add_argument("query", help="Section designation or family (e.g. W14x90, HSS8x8, IPE300, H350)")
    p_lk.add_argument("--limit", type=int, default=10, help="Max rows to display")
    p_lk.add_argument("--json", action="store_true", help="Output raw JSON")
    p_lk.add_argument("--refresh", action="store_true", help="Refresh cached 2,113-shape catalog")

    p_ls = sub.add_parser("list", help="List all 38 deterministic SI/US engineering kernels (free)")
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

    p_rg = sub.add_parser("register-free", help="Mint a free 100-credit/mo CivCalc API key")
    p_rg.add_argument("email", help="Email address for your free API key")
    p_rg.add_argument("--api-base", default=os.environ.get("CIVCALC_API_BASE", DEFAULT_API_BASE))

    p_mc = sub.add_parser("mcp", help="Run MCP JSON-RPC 2.0 stdio bridge for Claude Desktop / Cursor / Windsurf")
    p_mc.add_argument("--endpoint", default=os.environ.get("CIVCALC_MCP_URL", DEFAULT_ENDPOINT))
    p_mc.add_argument("--api-key", default=os.environ.get("CIVCALC_API_KEY", ""))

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
    if args.command == "register-free":
        raise SystemExit(register_free_key(args.email, api_base=args.api_base))
    if args.command == "mcp":
        forward_stdio(args.endpoint, args.api_key)
        return
    parser.print_help()


if __name__ == "__main__":
    main()
