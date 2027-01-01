"""Unit tests for inlux-civcalc CLI & MCP bridge (compatible with unittest & pytest)."""
from __future__ import annotations

import subprocess
import sys
import unittest

from civcalc_mcp import __version__
from civcalc_mcp.cli import _extract_jsonrpc_body, _slugify_steel


class TestCivCalcCLI(unittest.TestCase):
    def test_version(self) -> None:
        self.assertEqual(__version__, "3.5.0")

    def test_slugify_steel(self) -> None:
        self.assertEqual(_slugify_steel("W14x90"), "w14x90")
        self.assertEqual(_slugify_steel("HSS8x8x1/2"), "hss8x8x1-2")

    def test_extract_jsonrpc_sse_and_plain(self) -> None:
        plain = '{"jsonrpc":"2.0","id":1,"result":{"ok":true}}'
        self.assertEqual(_extract_jsonrpc_body(plain), plain)
        sse = "event: message\ndata: " + plain + "\n\n"
        self.assertEqual(_extract_jsonrpc_body(sse), plain)

    def test_cli_help_and_version(self) -> None:
        r = subprocess.run([sys.executable, "-m", "civcalc_mcp.cli", "--version"], capture_output=True, text=True, check=True)
        self.assertIn("3.5.0", r.stdout + r.stderr)
        r2 = subprocess.run([sys.executable, "-m", "civcalc_mcp.cli", "--help"], capture_output=True, text=True, check=True)
        self.assertIn("lookup", r2.stdout)
        self.assertIn("mcp", r2.stdout)


if __name__ == "__main__":
    unittest.main()
