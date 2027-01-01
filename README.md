<!-- mcp-name: com.sitepulsefoundry.calc/civcalc-verify -->

# CivCalc Verify by INLUX (`inlux-civcalc`)

[![PyPI version](https://img.shields.io/pypi/v/inlux-civcalc.svg)](https://pypi.org/project/inlux-civcalc/)
[![Official MCP Registry](https://img.shields.io/badge/MCP%20Registry-ACTIVE-10b981)](https://registry.modelcontextprotocol.io/v0.1/servers?search=com.sitepulsefoundry.calc/civcalc-verify)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-3776ab.svg)](https://www.python.org/)

**Deterministic Civil, Structural, Hydraulic, Geotechnical & Electrical Engineering Verification Layer + MCP Server for AI Agents & Licensed Engineers.**

Stop LLMs from hallucinating AISC/EN/UKB steel section properties (`J`, `Cw`, `Zx`), **Eurocode 2 (EN 1992-1-1)** RC ULS/SLS crack widths (`wk`), **Eurocode 3 (EN 1993-1-1)** steel LTB/Annex B buckling (`Mb,Rd`), **AISI S100** cold-formed steel Direct Strength Method (`Pnl`/`Mnd`), **AISC DG4/DG16** extended moment end-plates (`4E`/`4ES`/`8ES`), AISC 360-22 Ch. I composite beams, ACI 318-19 Ch. 18 RC shear walls, NDS-2024 wood, FHWA HEC-18 bridge scour, or IEC 60364 cable derating. **CivCalc Verify v4.3** pairs **2,127 locked AISC v16 / JIS / EN 10365 / BS UKB steel shapes**, **16 SSMA cold-formed steel profiles**, **16 NDS-2024 lumber capacity sheets**, and an **ETABS / STAAD.Pro / SAP2000 CSV batch importer** with **54 bidirectional SI/US/Eurocode physics kernels** and tamper-evident **SHA-256 verification receipts**.

- **Live Web Calculators, 572 Steel Sheets, Eurocode Hub & 16 NDS Wood Tables**: https://calc.sitepulsefoundry.com/ | https://calc.sitepulsefoundry.com/eurocode/
- **ETABS/STAAD CSV Importer & Full-Building Load-Linked Calculation Book Bundler (PDF & Word `.docx`)**: https://calc.sitepulsefoundry.com/book/
- **10 Free Zero-Watermark Specimens (PDF Book, Word Book, 8 `.xlsx` incl. Eurocode 3 EN 1993, AISI S100 CFS, ASCE 7-22, Composite Steel Beam, Base Plate & NDS Wood — Zero Signup)**: https://calc.sitepulsefoundry.com/samples/
- **54-in-1 Unlocked PE/CEng Excel Workbook Pack (56 `.xlsx` Files + 1,000 Credits — $19 One-Time, Save $1,170/yr vs ClearCalcs / $1,500/yr vs HILTI PROFIS)**: https://buy.polar.sh/polar_cl_KJeGLVkunFjeAiYxpR3DW4Il8lyp6LwVfDMto0ms4q6
- **Remote Streamable HTTP MCP Endpoint (9 Tools)**: `https://mcp.sitepulsefoundry.com/mcp`
- **Official Global MCP Registry ID**: `com.sitepulsefoundry.calc/civcalc-verify`

---

## 30-Second Quickstart (Zero Dependencies)

```bash
pip install inlux-civcalc
```

Run immediately with **zero API key required**:

```bash
# 1. Instant lookup across 2,127 AISC v16 / JIS / EN 10365 / BS UKB steel shapes (US + SI)
civcalc lookup W14x90
civcalc lookup UKB406x178x60

# 2. List all 54 deterministic SI/US/Eurocode engineering kernels & 4 coupled chains
civcalc list

# 3. Run a live SHA-256 verified Eurocode 3, AISI S100 CFS, AISC DG4 Moment End-Plate, or ASCE 7-22 check
civcalc demo calc_eurocode3_steel_member_en1993 --unit SI
civcalc demo calc_cfs_stud_joist_aisi_s100 --unit US
civcalc demo calc_steel_moment_end_plate_aisc_dg4 --unit US

# 4. Catch an LLM hallucination (-47.85% error on pier scour)
civcalc audit calc_bridge_scour_hec18 \
  --params '{"y1_m":4.0,"v1_ms":2.5,"pier_width_a_m":1.8,"pier_length_l_m":6.0,"nose_shape":"round"}' \
  --claimed '{"pier_scour_m":1.84}'

# 5. Verify Eurocode 2/3 EU Frame, Steel Moment + CFS, or ASCE 7-22 Lateral Building Book (free!)
civcalc book-summary --preset eurocode_eu_steel_rc_frame
civcalc book-summary --preset commercial_steel_cfs_envelope
civcalc book-summary --preset asce7_lateral_building_complete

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

Try before paying — inspect **10 genuine zero-watermark deliverables** directly (zero email required):
- **Free 4-Member Load-Linked PDF & Editable Word (`.docx`) Calculation Books + 8 Unlocked `.xlsx` Samples**: https://calc.sitepulsefoundry.com/samples/
- **Interactive Load-Linked Calculation Book Studio**: https://calc.sitepulsefoundry.com/book/
- **572 AISC / JIS / EN / UKB Steel + Eurocode 2/3 Hub + 16 NDS-2024 Wood Pages**: https://calc.sitepulsefoundry.com/steel/ | https://calc.sitepulsefoundry.com/eurocode/ | https://calc.sitepulsefoundry.com/wood/

Need complete PE/CEng-ready editable workbooks, Load-Linked Word/PDF Calculation Books, and high-volume MCP verification?

| Plan | Price | Included Deliverables | Checkout |
| :--- | :---: | :--- | :--- |
| **Free Tier** | `$0` | 100 MCP/API credits/mo (up to 4 full Multi-Member Books/mo), 2,127 steel lookup, 10 free specimens | `civcalc register-free you@domain.com` |
| **54-in-1 PE/CEng Excel Pack + 1,000 Credits** | **`$19` one-time** | All **56 live-formula `.xlsx` workbooks (1,144+ formulas, incl. Eurocode 2/3, AISI S100 CFS, AISC DG4, ASCE 7-22 & NDS Wood, zero macros)** + 1,000 lifetime API/Book/MCP credits | [Get $19 Pack](https://buy.polar.sh/polar_cl_KJeGLVkunFjeAiYxpR3DW4Il8lyp6LwVfDMto0ms4q6) |
| **Builder Pro** | `$29 / mo` | 2,500 credits/mo + Load-Linked Vector PDF & editable `.docx` Calculation Books + 54-in-1 Excel Pack (56 `.xlsx`) | [Subscribe Pro](https://buy.polar.sh/polar_cl_88JFAvyadaaiFZ7eLlsfJgdUSmk83l6so4IEI0639UD) |
| **AEC AI Team** | `$99 / mo` | 15,000 credits/mo + 5 seats + 50-job atomic batch audit + 54-in-1 Excel Pack (56 `.xlsx`) | [Subscribe Team](https://buy.polar.sh/polar_cl_6dEOoZhp2vH2H1klV7Y5aDUqCWAZuBYbT5Rmy0F7Hd9) |

---

## Agent Skill (`SKILL.md`)

Drop [`SKILL.md`](SKILL.md) into Claude Code, Cursor, Codex, or Antigravity so your coding/engineering agent automatically routes steel tables, concrete/hydraulic/geotech calculations, and claim audits through deterministic SHA-256 verification.

## License

MIT License — see [LICENSE](LICENSE). Built by **INLUX** (`https://calc.sitepulsefoundry.com/`).
