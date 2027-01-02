<!-- mcp-name: com.sitepulsefoundry.calc/civcalc-verify -->

# CivCalc Verify by INLUX (`inlux-civcalc`)

[![PyPI version](https://img.shields.io/pypi/v/inlux-civcalc.svg)](https://pypi.org/project/inlux-civcalc/)
[![Official MCP Registry](https://img.shields.io/badge/MCP%20Registry-ACTIVE-10b981)](https://registry.modelcontextprotocol.io/v0.1/servers?search=com.sitepulsefoundry.calc/civcalc-verify)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-3776ab.svg)](https://www.python.org/)

**Deterministic Civil, Structural, Hydraulic, Geotechnical & Electrical Engineering Verification Layer + MCP Server for AI Agents & Licensed Engineers.**

Stop LLMs from hallucinating AISC/CISC/EN/UKB steel section properties (`J`, `Cw`, `Zx`), **AISC 358-22 Ch. 5/6/8** RBS, BUEP/BSEEP (4E/4ES/8ES) & WUF-W seismic moment connections, **Eurocode 5 (EN 1995-1-1)** structural timber & glulam (C16–C30, GL24h–GL32h), **Eurocode 7 (EN 1997-1)** DA1/DA2 axial pile & cantilever retaining wall design, **Canadian CSA S16-24** steel beams/columns, **Eurocode 2 (EN 1992-1-1)** RC ULS/SLS crack widths, **Eurocode 3 (EN 1993-1-1)** steel LTB/Annex B buckling, **AISI S100** cold-formed steel, **AISC DG4/DG16** extended moment end-plates, composite beams, RC shear walls, NDS-2024 wood, FHWA HEC-18 bridge scour, or IEC 60364 cable derating. **CivCalc Verify v5.1** delivers **60 locked PE/CEng kernels (27-file SHA-256 manifest)**, **6-step substituted hand-calc PE PDF & editable Word (`.docx`) submittals** (zero code-variable leaks, zero float roundtrip dust, dimensioned vector diagrams, Firm Logo & Plan-Check Rev. 0 → Rev. 1 Redline Diff + Comment Response Log), **exact multi-point load & left/right overhang Euler-Bernoulli beam solver** (AISC 360 Steel & NDS-2024 Wood), **hardened multi-sheet dirty ETABS/RISA/STAAD/SAP2000 `.xlsx`/`.csv` importer** (auto force-table selection, `kip-in`/`kip-ft` per-column unit guard, blank-cell fill-down & accounting parentheses), **5-second zero-signup live beam check on all 588 `/steel/*` pages**, **1-Click 2,143-Shape Steel Quick-Swap** & **Auto-Size Lightest Section Optimizer** (7 modes with weight, USD & `kgCO2e` savings), **62/62 real Microsoft Excel COM-verified Dual-Unit (`SI` / `US`) unlocked `.xlsx` workbooks (`566` live physics formulas, `9/9` live Steel/CFS `INDEX/MATCH` dropdowns)**, Cloud Project Vault, and tamper-evident **SHA-256 verification receipts**.

- **Auto-Size Lightest Section Optimizer (7 Modes · Free Tryout)**: https://calc.sitepulsefoundry.com/autosize/
- **Live Web Calculators, 588 Steel Sheets (incl. CISC Metric), Eurocode 2/3/5/7 + CSA Hub & 16 NDS Wood Tables**: https://calc.sitepulsefoundry.com/ | https://calc.sitepulsefoundry.com/eurocode/
- **ETABS/STAAD CSV Importer & Full-Building Load-Linked Calculation Book Bundler (1-Click Steel Quick-Swap + Zero-Key Draft PDF + Clean Firm-Logo PDF/Word `.docx`)**: https://calc.sitepulsefoundry.com/book/
- **14 Free Zero-Watermark Specimens (PDF Book, Running-Header Word Book, 12 `.xlsx` incl. AISC 358 BUEP/WUF-W & Eurocode 5 — Zero Signup)**: https://calc.sitepulsefoundry.com/samples/
- **Builder Pro ($29/mo — ALL 62 Dual-Unit Excel Workbooks + 2027 Updates + Unlimited Firm-Logo PDF/Word Books + Auto-Size, Save $1,080/yr vs ClearCalcs)**: https://buy.polar.sh/polar_cl_88JFAvyadaaiFZ7eLlsfJgdUSmk83l6so4IEI0639UD
- **Starter-12 PE Excel Kit ($19 One-Time — 12 Flagship Dual-Unit `.xlsx` + 2,143 Steel DB + 1,000 Credits)**: https://buy.polar.sh/polar_cl_KJeGLVkunFjeAiYxpR3DW4Il8lyp6LwVfDMto0ms4q6
- **Remote Streamable HTTP MCP Endpoint (10 Tools incl. `civcalc_autosize_section`)**: `https://mcp.sitepulsefoundry.com/mcp`
- **Official Global MCP Registry ID**: `com.sitepulsefoundry.calc/civcalc-verify`

---

## 30-Second Quickstart (Zero Dependencies)

```bash
pip install inlux-civcalc
```

Run immediately with **zero API key required**:

```bash
# 1. Instant lookup across 2,143 AISC v16 / CISC Metric / JIS / EN 10365 / BS UKB steel shapes (US + SI)
civcalc lookup W14x90
civcalc lookup W310x60
civcalc lookup UKB406x178x60

# 2. List all 60 deterministic SI/US/Eurocode/CSA engineering kernels & 4 coupled chains
civcalc list

# 3. Run a live SHA-256 verified AISC 358 BUEP/WUF-W Seismic, Eurocode 5 Timber, Eurocode 7 Pile, or CSA S16 check
civcalc demo calc_aisc358_buep_wufw_seismic_connection --unit SI
civcalc demo calc_eurocode5_timber_member_en1995 --unit SI
civcalc demo calc_aisc358_rbs_moment_connection --unit SI
civcalc demo calc_eurocode7_pile_foundation_en1997 --unit SI

# 4. Catch an LLM hallucination (-47.85% error on pier scour)
civcalc audit calc_bridge_scour_hec18 \
  --params '{"y1_m":4.0,"v1_ms":2.5,"pier_width_a_m":1.8,"pier_length_l_m":6.0,"nose_shape":"round"}' \
  --claimed '{"pier_scour_m":1.84}'

# 5. Verify Seismic BUEP/WUF-W + Eurocode 5, Seismic RBS + CSA S16, or Complete Eurocode 2/3/5/7 Building Book (free!)
civcalc book-summary --preset seismic_buep_ec5_v49
civcalc book-summary --preset seismic_rbs_csa_frame
civcalc book-summary --preset eurocode_2_3_7_complete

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

Try before paying — inspect **14 genuine zero-watermark deliverables** directly (zero email required):
- **Free 4-Member Load-Linked PDF & Editable Word (`.docx`) Calculation Books + 12 Unlocked `.xlsx` Samples**: https://calc.sitepulsefoundry.com/samples/
- **Interactive Load-Linked Calculation Book Studio (1-Click 2,143-Shape Steel Quick-Swap)**: https://calc.sitepulsefoundry.com/book/
- **588 AISC / CISC / JIS / EN / UKB Steel + Eurocode 2/3/5/7 & CSA S16 Hub + 16 NDS-2024 Wood Pages**: https://calc.sitepulsefoundry.com/steel/ | https://calc.sitepulsefoundry.com/eurocode/ | https://calc.sitepulsefoundry.com/wood/

Need complete PE/CEng-ready editable workbooks, Load-Linked Word/PDF Calculation Books, and high-volume MCP verification?

| Plan | Price | Included Deliverables | Checkout |
| :--- | :---: | :--- | :--- |
| **Free Tier** | `$0` | 100 MCP/API credits/mo (up to 4 full Multi-Member Books/mo), 2,143 steel lookup, 14 free specimens | `civcalc register-free you@domain.com` |
| **Starter-12 PE/CEng Excel Kit + 1,000 Credits** | **`$19` one-time** | **12 Flagship Dual-Unit `.xlsx` workbooks + 2,143 Steel DB + Master Index (14 `.xlsx`, zero macros)** + 1,000 lifetime API/Book/MCP credits | [Get $19 Kit](https://buy.polar.sh/polar_cl_KJeGLVkunFjeAiYxpR3DW4Il8lyp6LwVfDMto0ms4q6) |
| **Builder Pro** | `$29 / mo` | 2,500 credits/mo + Unlimited Firm-Logo PDF & Running-Header `.docx` Books + **ALL 62/62 Dual-Unit `.xlsx` Workbooks (60 kernels, 9/9 Steel INDEX/MATCH, 2027 updates)** | [Subscribe Pro](https://buy.polar.sh/polar_cl_88JFAvyadaaiFZ7eLlsfJgdUSmk83l6so4IEI0639UD) |
| **AEC AI Team** | `$99 / mo` | 15,000 credits/mo + 5 seats + 50-job atomic batch audit + **Firm-Wide 62/62 Dual-Unit `.xlsx` Suite** | [Subscribe Team](https://buy.polar.sh/polar_cl_6dEOoZhp2vH2H1klV7Y5aDUqCWAZuBYbT5Rmy0F7Hd9) |

---

## Agent Skill (`SKILL.md`)

Drop [`SKILL.md`](SKILL.md) into Claude Code, Cursor, Codex, or Antigravity so your coding/engineering agent automatically routes steel tables, concrete/hydraulic/geotech calculations, and claim audits through deterministic SHA-256 verification.

## License

MIT License — see [LICENSE](LICENSE). Built by **INLUX** (`https://calc.sitepulsefoundry.com/`).
