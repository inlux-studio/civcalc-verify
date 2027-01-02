"""Unit tests for inlux-civcalc CLI & MCP bridge (compatible with unittest & pytest)."""
from __future__ import annotations

import re
import subprocess
import sys
import unittest
from pathlib import Path

from civcalc_mcp import __version__
from civcalc_mcp.cli import _extract_jsonrpc_body, _slugify_steel


def _read_pyproject_version() -> str:
    pyproject_path = Path(__file__).resolve().parents[1] / "pyproject.toml"
    raw = pyproject_path.read_text(encoding="utf-8")
    try:
        import tomllib

        return str(tomllib.loads(raw)["project"]["version"])
    except ModuleNotFoundError:
        match = re.search(r'(?ms)^\[project\].*?^version\s*=\s*"([^"]+)"', raw)
        if not match:
            raise AssertionError("Could not parse [project].version from pyproject.toml")
        return match.group(1)


class TestCivCalcCLI(unittest.TestCase):
    def test_version(self) -> None:
        expected = _read_pyproject_version()
        self.assertTrue(expected)
        self.assertEqual(__version__, expected)

    def test_slugify_steel(self) -> None:
        self.assertEqual(_slugify_steel("W14x90"), "w14x90")
        self.assertEqual(_slugify_steel("HSS8x8x1/2"), "hss8x8x1-2")

    def test_extract_jsonrpc_sse_and_plain(self) -> None:
        plain = '{"jsonrpc":"2.0","id":1,"result":{"ok":true}}'
        self.assertEqual(_extract_jsonrpc_body(plain), plain)
        sse = "event: message\ndata: " + plain + "\n\n"
        self.assertEqual(_extract_jsonrpc_body(sse), plain)

    def test_cli_help_and_version(self) -> None:
        expected = _read_pyproject_version()
        r = subprocess.run([sys.executable, "-m", "civcalc_mcp.cli", "--version"], capture_output=True, text=True, check=True)
        self.assertIn(expected, r.stdout + r.stderr)
        r2 = subprocess.run([sys.executable, "-m", "civcalc_mcp.cli", "--help"], capture_output=True, text=True, check=True)
        self.assertIn("lookup", r2.stdout)
        self.assertIn("book-summary", r2.stdout)
        self.assertIn("book-import", r2.stdout)
        self.assertIn("book-export", r2.stdout)
        self.assertIn("exhibit", r2.stdout)
        self.assertIn("hydro-cfd", r2.stdout)
        self.assertIn("swmm", r2.stdout)
        self.assertIn("mcp", r2.stdout)

    def test_hydro_cfd_local_if_extras_installed(self) -> None:
        try:
            import numpy  # noqa: F401
            import scipy  # noqa: F401
        except ImportError:
            self.skipTest("Optional [cfd] extras not installed in minimal CI")
        import tempfile
        from civcalc_mcp import hydro_cfd_local as hc

        with tempfile.TemporaryDirectory() as td:
            res = hc.run_swmm_1d_dynamic(unit_system="US", output_dir=td, export_plot=False)
            self.assertEqual(res["unit_system"], "US")
            self.assertIn("[OPTIONS]", res["inp_baseline_text"])
            self.assertGreater(res["metrics_us"]["baseline_peak_outfall_q_cfs"], 0.0)

    def test_book_presets_have_load_links(self) -> None:
        from civcalc_mcp.cli import _load_book_payload

        rc = _load_book_payload("", "rc_building")
        self.assertEqual(len(rc["members"]), 4)
        self.assertTrue(any(m.get("load_links") for m in rc["members"]))
        br = _load_book_payload("", "bridge_scour")
        self.assertEqual(len(br["members"]), 2)
        self.assertTrue(any(m.get("load_links") for m in br["members"]))
        wd = _load_book_payload("", "wood_residential")
        self.assertEqual(len(wd["members"]), 4)
        self.assertTrue(any(m.get("load_links") for m in wd["members"]))
        sw = _load_book_payload("", "steel_warehouse_full")
        self.assertEqual(len(sw["members"]), 5)
        self.assertEqual(sum(len(m.get("load_links") or []) for m in sw["members"]), 4)
        cc = _load_book_payload("", "commercial_composite_core")
        self.assertEqual(len(cc["members"]), 5)
        self.assertEqual(sum(len(m.get("load_links") or []) for m in cc["members"]), 3)
        eu = _load_book_payload("", "eurocode_eu_steel_rc_frame")
        self.assertEqual(len(eu["members"]), 4)
        self.assertEqual(sum(len(m.get("load_links") or []) for m in eu["members"]), 2)
        cfs = _load_book_payload("", "commercial_steel_cfs_envelope")
        self.assertEqual(len(cfs["members"]), 3)
        self.assertEqual(sum(len(m.get("load_links") or []) for m in cfs["members"]), 1)
        rbs = _load_book_payload("", "seismic_rbs_csa_frame")
        self.assertEqual(len(rbs["members"]), 3)
        self.assertEqual(sum(len(m.get("load_links") or []) for m in rbs["members"]), 1)
        ec7 = _load_book_payload("", "eurocode_2_3_7_complete")
        self.assertEqual(len(ec7["members"]), 4)
        self.assertEqual(sum(len(m.get("load_links") or []) for m in ec7["members"]), 1)


if __name__ == "__main__":
    unittest.main()
