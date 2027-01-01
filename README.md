<!-- mcp-name: com.sitepulsefoundry.calc/civcalc-verify -->

# CivCalc Verify by INLUX (`inlux-civcalc`)

[![PyPI version](https://img.shields.io/pypi/v/inlux-civcalc.svg)](https://pypi.org/project/inlux-civcalc/)
[![Official MCP Registry](https://img.shields.io/badge/MCP%20Registry-ACTIVE-10b981)](https://registry.modelcontextprotocol.io/v0.1/servers?search=com.sitepulsefoundry.calc/civcalc-verify)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-3776ab.svg)](https://www.python.org/)

**Deterministic Civil, Structural, Hydraulic, Geotechnical & Electrical Engineering Verification Layer + MCP Server for AI Agents & Licensed Engineers.**

Stop LLMs from hallucinating AISC steel section properties (`J`, `Cw`, `Zx`), AISC 360-22 Ch. I composite steel beams (`Qn`/`I_LB`), ACI 318-19 Ch. 18 RC shear walls (`SBE`), AISC Design Guide 1 base plates, ACI 318 Ch. 17 anchor bolts, ANSI/AWC NDS-2024 wood beams/studs/shear walls, FHWA HEC-18 bridge scour, or IEC 60364 cable derating. **CivCalc Verify v4.2** pairs **2,113 locked AISC v16 / JIS / EN steel shapes**, **16 NDS-2024 lumber capacity sheets**, and an **ETABS / STAAD.Pro / SAP2000 CSV batch importer** with **50 bidirectional SI/US physics kernels** (incl. **ASCE 7-22 Seismic ELF & Wind MWFRS**, **AISC 360-22 Ch. H Steel Beam-Column**, **TMS 402-22 Reinforced CMU Wall**, **AISC DG11 Floor Vibration**, **ACI 318-19 Flat Slab Punching & Stud Rails**, **AISC Ch. I Composite Beams**, **ACI 318 Ch. 18 RC Shear Walls & SBE**, **AISC DG1 Base Plates & Anchors**, and **NDS-2024 Wood**) and tamper-evident **SHA-256 verification receipts**.

- **Live Web Calculators, 558 Steel Sheets & 16 NDS Wood Tables**: https://calc.sitepulsefoundry.com/
- **ETABS/STAAD CSV Importer & Full-Building Load-Linked Calculation Book Bundler (PDF & Word `.docx`)**: https://calc.sitepulsefoundry.com/book/
- **8 Free Zero-Watermark Specimens (PDF Book, Word Book, 6 `.xlsx` incl. ASCE 7-22 Seismic/Wind, Composite Steel Beam, Base Plate/Anchor Bolts & NDS Wood — Zero Signup)**: https://calc.sitepulsefoundry.com/samples/
- **50-in-1 Unlocked PE Excel Workbook Pack (52 `.xlsx` Files + 1,000 Credits — $19 One-Time, Save $1,170/yr vs ClearCalcs / $1,500/yr vs HILTI PROFIS)**: https://buy.polar.sh/polar_cl_KJeGLVkunFjeAiYxpR3DW4Il8lyp6LwVfDMto0ms4q6
- **Remote Streamable HTTP MCP Endpoint (9 Tools)**: `https://mcp.sitepulsefoundry.com/mcp`
- **Official Global MCP Registry ID**: `com.sitepulsefoundry.calc/civcalc-verify`

---

## 30-Second Quickstart (Zero Dependencies)

```bash
pip install inlux-civcalc
```

Run immediately with **zero API key required**:

```bash
# 1. Instant lookup across 2,113 AISC v16 / JIS / EN steel shapes (US + SI)
civcalc lookup W14x90
civcalc lookup HSS8x8x1/2

# 2. List all 50 deterministic SI/US engineering kernels & 4 coupled chains
civcalc list

# 3. Run a live SHA-256 verified ASCE 7-22 Seismic/Wind, AISC Beam-Column, or Composite Beam check
civcalc demo calc_asce7_seismic_wind_loads --unit US
civcalc demo calc_steel_beam_column_aisc --unit US
civcalc demo calc_steel_composite_beam_aisc --unit US

# 4. Catch an LLM hallucination (-47.85% error on pier scour)
civcalc audit calc_bridge_scour_hec18 \
  --params '{"y1_m":4.0,"v1_ms":2.5,"pier_width_a_m":1.8,"pier_length_l_m":6.0,"nose_shape":"round"}' \
  --claimed '{"pier_scour_m":1.84}'

# 5. Verify ASCE 7-22 Lateral Building, Commercial Composite + Core Wall, or Steel Warehouse Book (free!)
civcalc book-summary --preset asce7_lateral_building_complete
civcalc book-summary --preset commercial_composite_core

# 6. Import an ETABS / STAAD.Pro / SAP2000 CSV force table & export a Vector PDF / Word Book
civcalc book-import etabs_forces.csv --format pdf --out Frame_Calc_Book.pdf

# 7. Export a numbered PE PDF or Editable Word (.docx) Calculation Book with embedded vector diagrams
civcalc book-export --preset rc_building --format pdf --out RC_Gravity_Book.pdf
civcalc book-export --preset rc_building --format docx --out RC_Gravity_Book.docx
```

Mint a free **100-credit/month API key** anytime:

```bash
civcalc register-free you@domain.com
```

---

## Connect to Claude Desktop, Cursor, Windsurf & AI Agents

### Option A — Remote Streamable HTTP MCP (Zero Local Install)

```json
{
  "mcpServers": {
    "civcalc-verify": {
      "url": "https://mcp.sitepulsefoundry.com/mcp",
      "headers": {
        "Authorization": "Bearer YOUR_CIVCALC_API_KEY"
      }
    }
  }
}
```

### Option B — Local Stdio MCP Bridge (`inlux-civcalc`)

```json
{
  "mcpServers": {
    "civcalc-verify": {
      "command": "uvx",
      "args": ["--from", "inlux-civcalc", "civcalc-mcp"],
      "env": {
        "CIVCALC_API_KEY": "YOUR_CIVCALC_API_KEY"
      }
    }
  }
}
```

---

## Proven Against Real LLM Engineering Hallucinations (12/12 Benchmark)

| Case | Code / Domain | Common LLM Failure Mode | CivCalc Ground Truth |
| :--- | :--- | :--- | :--- |
| `B01` | FHWA HEC-18 Skew Pier Scour | Omits skew amplification `K2` | `pier_scour_m = 4.32 m` |
| `B02` | FHWA HEC-18 US Customary | Mixes `g = 9.81 m/s²` with `ft/s` | `3.5254 m` (`0.0000%` SI/US drift) |
| `B03` | ACI 318-19 High-Strength Beam | Hardcodes `beta1 = 0.85` at 42 MPa | `phi*Mn = 477.38 kN·m` |
| `B04` | ACI 318-19 Deep Spread Footing | Omits Sec. 22.5.5.1.3 `lambda_s` | `lambda_s = 0.630943` |
| `B06` | AISC 360-16 `W24x76` LTB | Hallucinates `J` & `Cw` by 20–300% | `phi*Mn = 772.85 kN·m` |
| `B09` | IEC 60364-5-52 Cable Sizing | Misses ambient × grouping derating | `70.0 mm²` Cu XLPE 90°C |
| `B11` | Adversarial Claim Audit | Blindly trusts fabricated memo value | `DISCREPANCY_FOUND (-47.85%)` |
| `B12` | 7-Step Stormwater Chain | Breaks mass balance across handoffs | `Q_out = 2.141 m³/s`, `D50 = 0.0313 m` |

Full benchmark JSON & runner included in [`benchmark/`](benchmark/).

---

## Free Verification Samples & Commercial Deliverables

Try before paying — inspect **7 genuine zero-watermark deliverables** directly (zero email required):
- **Free 4-Member Load-Linked PDF & Editable Word (`.docx`) Calculation Books + 5 Unlocked `.xlsx` Samples**: https://calc.sitepulsefoundry.com/samples/
- **Interactive Load-Linked Calculation Book Studio**: https://calc.sitepulsefoundry.com/book/
- **558 AISC / JIS / EN Steel + 16 NDS-2024 Wood Capacity Pages**: https://calc.sitepulsefoundry.com/steel/ | https://calc.sitepulsefoundry.com/wood/

Need complete PE-ready editable workbooks, Load-Linked Word/PDF Calculation Books, and high-volume MCP verification?

| Plan | Price | Included Deliverables | Checkout |
| :--- | :---: | :--- | :--- |
| **Free Tier** | `$0` | 100 MCP/API credits/mo (up to 4 full Multi-Member Books/mo), 2,113 steel lookup, 7 free specimens | `civcalc register-free you@domain.com` |
| **45-in-1 PE Excel Pack + 1,000 Credits** | **`$19` one-time** | All **47 live-formula `.xlsx` workbooks (1,100+ formulas, incl. Composite Beams, RC Shear Walls, Base Plates & NDS Wood, zero macros)** + 1,000 lifetime API/Book/MCP credits | [Get $19 Pack](https://buy.polar.sh/polar_cl_KJeGLVkunFjeAiYxpR3DW4Il8lyp6LwVfDMto0ms4q6) |
| **Builder Pro** | `$29 / mo` | 2,500 credits/mo + Load-Linked Vector PDF & editable `.docx` Calculation Books + 45-in-1 Excel Pack (47 `.xlsx`) | [Subscribe Pro](https://buy.polar.sh/polar_cl_88JFAvyadaaiFZ7eLlsfJgdUSmk83l6so4IEI0639UD) |
| **AEC AI Team** | `$99 / mo` | 15,000 credits/mo + 5 seats + 50-job atomic batch audit + 45-in-1 Excel Pack (47 `.xlsx`) | [Subscribe Team](https://buy.polar.sh/polar_cl_6dEOoZhp2vH2H1klV7Y5aDUqCWAZuBYbT5Rmy0F7Hd9) |

---

## Agent Skill (`SKILL.md`)

Drop [`SKILL.md`](SKILL.md) into Claude Code, Cursor, Codex, or Antigravity so your coding/engineering agent automatically routes steel tables, concrete/hydraulic/geotech calculations, and claim audits through deterministic SHA-256 verification.

## License

MIT License — see [LICENSE](LICENSE). Built by **INLUX** (`https://calc.sitepulsefoundry.com/`).
