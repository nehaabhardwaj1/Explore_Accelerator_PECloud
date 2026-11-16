# Explore Accelerator — User Guide
**SAP S/4HANA Cloud Public Edition | Accenture SAP Practice**

---

## Table of Contents

1. [What Is the Explore Accelerator?](#1-what-is-the-explore-accelerator)
2. [System Requirements](#2-system-requirements)
3. [Installation — Step by Step](#3-installation--step-by-step)
4. [BPD Agent — Business Process Documentation](#4-bpd-agent--business-process-documentation)
5. [KDD Generator — Key Design Decisions](#5-kdd-generator--key-design-decisions)
6. [WRICEF Inventory — Custom Development Register](#6-wricef-inventory--custom-development-register)
7. [F2S Agent — Fit-to-Standard Workshop Deck](#7-f2s-agent--fit-to-standard-workshop-deck)
8. [BDCQ Enricher — Workshop Preparation](#8-bdcq-enricher--workshop-preparation)
9. [Understanding the Output Levels (L1–L5)](#9-understanding-the-output-levels-l1l5)
10. [Tips for Best Results](#10-tips-for-best-results)
11. [Cloud PE Rules — What to Expect](#11-cloud-pe-rules--what-to-expect)

---

## 1. What Is the Explore Accelerator?

The Explore Accelerator is an **AI-powered, Python-based application** built for SAP S/4HANA Cloud Public Edition implementation projects. Running locally on your laptop, it automates five major deliverables from the SAP Activate **Explore phase** — cutting days of manual work down to minutes.

**Technology:** Python 3 / FastAPI backend · Claude AI (Anthropic) · SAP official scope catalog (657 processes) · Google Chrome extension for data collection

| # | Deliverable | What It Produces | Time Saved |
|---|---|---|---|
| 1 | **BPD Agent** | Business Process Documentation — L2 to L5, BPMN swimlanes, FTS assessment, PDF & Word | 2–4 days → 20 min |
| 2 | **KDD Generator** | Key Design Decision log — 5-sheet Excel, 15 questions × 10 areas per scope item | 1–2 days → 30 min |
| 3 | **WRICEF Inventory** | Custom development register — typed, effort-sized, BTP-mapped, auto-built from KDD log | 4 hours → instant |
| 4 | **F2S Agent** | Fit-to-Standard Workshop PowerPoint deck — ready to run with the client | 1 day → 15 min |
| 5 | **BDCQ Enricher** | Workshop-ready BDCQ question briefs with country localisation and Cloud PE flags | 4 hours → 10 min |

All output strictly enforces **SAP S/4HANA Cloud Public Edition (Clean Core)** — no on-premise terminology, no custom ABAP, SAP Fiori apps only.

---

## 2. System Requirements

| Requirement | Minimum | Notes |
|---|---|---|
| **Operating System** | Windows 10 or Windows 11 | 64-bit |
| **Python** | 3.9 or higher | Must be on system PATH — see below |
| **Browser** | Google Chrome (any recent version) | Required for the Chrome extension and the application UI |
| **Internet** | Stable broadband | Required for AI generation (Claude API calls) |
| **Disk Space** | ~500 MB free | For Python virtual environment and dependencies |

**Checking your Python version:**
Open Command Prompt (`Win + R` → type `cmd` → Enter) and run:
```
python --version
```
You should see `Python 3.9.x` or higher. If Python is not installed or not found, download it from **python.org** — during installation, tick **"Add Python to PATH"**.

---

## 3. Installation — Step by Step

### Step 1 — Unzip the Package

You will have received the file **`ExploreAccelerator_SAP_S4HANA.zip`** from your project lead or the Accenture SAP Capability Network.

1. Right-click the zip file on your Desktop → **Extract All…**
2. Choose a permanent destination — recommended: `C:\Projects\ExploreAccelerator\`
3. Click **Extract**

You will now have a folder called `ExploreAccelerator_SAP_S4HANA` containing all the application files.

> **Important:** Do not run the application directly from inside the zip file. Always extract first and run from the extracted folder.

---

### Step 2 — Run First-Time Setup

This step creates a Python virtual environment and installs all required packages. **You only need to do this once.**

1. Open the extracted folder in File Explorer
2. Double-click **`SETUP.bat`**
3. A Command Prompt window opens and runs automatically — this may take 1–3 minutes while packages download
4. When complete you will see: `✅ Setup complete. Run START.bat to launch.`
5. Close the Command Prompt

> If you ever move the application folder to a different location on your computer, re-run `SETUP.bat` from the new location.

---

### Step 3 — Install the Chrome Extension

The Chrome extension is used to download SAP catalog and BDCQ data files from SAP online systems.

1. Open **Google Chrome**
2. Go to `chrome://extensions` in the address bar
3. Enable **Developer mode** — toggle in the top-right corner of the page
4. Click **Load unpacked**
5. Navigate to your extracted folder and select the **`SAPDeckAgent-ChromeExtension`** sub-folder
6. Click **Select Folder** — the Explore Accelerator icon (◉) appears in your Chrome toolbar

> **Alternative method:** If the sub-folder is not present, find `SAPDeckAgent-ChromeExtension.zip` in the extracted folder, extract it into a new sub-folder, then load that sub-folder using **Load unpacked**.

---

### Step 4 — Start the Application

1. Double-click **`START.bat`** in the extracted folder
2. A Command Prompt window opens showing server startup messages — **keep this window open** while you use the tool
3. Google Chrome opens automatically at **`http://localhost:3000`**
4. You should see the Explore Accelerator dashboard with the four agent cards

> If Chrome does not open automatically, go to `http://localhost:3000` manually.
> The Command Prompt must stay open — it is the Python server. Closing it stops the application.

**For every future session:** double-click `START.bat` → work → close the browser → close the Command Prompt.

---

### Data Files — What Each Agent Needs

Some agents need data files downloaded from SAP online systems using the Chrome extension. The catalog files ship pre-loaded in the zip. Re-export every 6 months (SAP updates in February and August).

| Agent | Required File | Where It Comes From | Action Needed |
|---|---|---|---|
| BPD Agent | `scope-catalog-f2s.json` | Included in zip | None — pre-loaded |
| KDD Generator | `scope-catalog.json` | SAP for Me Process Navigator | Download via extension if outdated |
| WRICEF Inventory | Built from KDD log | Automatic | None — generated from KDD |
| F2S Agent | `scope-catalog.json` + `bdcq/bdcq-questions.json` | SAP for Me + Roadmap Viewer | Download via extension if outdated |
| BDCQ Enricher | `bdcq/bdcq-questions.json` | SAP Roadmap Viewer + extension | Download per project |

**To refresh `scope-catalog.json`:**
Open SAP for Me Process Navigator in Chrome → click the extension icon → **Load Full Catalog** → **Save to Cartridge** → select the application folder.

**To refresh `bdcq/bdcq-questions.json`:**
Open SAP Roadmap Viewer in Chrome → Explore phase → Accelerators tab → click the extension icon → **Scan** → **Save BDCQ Files** → select the application folder.

---

## 4. BPD Agent — Business Process Documentation

The BPD Agent generates a complete, structured Business Process Document (BPD) covering five levels of SAP process hierarchy — from the high-level end-to-end flow down to individual Fiori app configuration steps. Output includes BPMN swimlane diagrams, a Fit-to-Standard assessment table, next steps, and risk register.

### Opening the BPD Agent

From the dashboard, click the **BPD Agent** card or the **BPD** tab in the navigation bar.

---

### Entering Project Details

| Field | What to Enter | Example |
|---|---|---|
| **Project Name** | Your internal project name | S4H Rollout Phase 1 |
| **Client** | Client or company name | ABC Manufacturing Ltd |
| **Module** | SAP functional area | Manufacturing |
| **Process Description** | Free-text description of the process | See guidance below |
| **Key Stakeholders** | Names or roles attending the workshop | Plant Manager, PP Lead, IT |
| **Integrations** | SAP modules or external systems connected | MM, QM, WM, SAP IBP |

**How to write a good Process Description**

The description is the single most important input — it grounds every section of the generated document. Invest 5 minutes writing a detailed description to save hours of editing later.

*Too vague — poor output:*
> "We need to document our manufacturing process."

*Specific — good output:*
> "Implement a full Plan-to-Stock cycle using Discrete Manufacturing for ABC Corp. MRP will generate Planned Orders based on Planned Independent Requirements (PIRs). The production planner converts planned orders to Production Orders. Shop floor confirmation is performed by production supervisors using SAP Fiori. Goods receipt posts automatically on final confirmation. Integration required with QM for goods inspection before unrestricted stock posting. Integration with SAP IBP for demand forecasting upstream."

Include: process type · key transactions · roles involved · integration points · any client-specific requirements or constraints.

---

### Auto-Fill from Description

After pasting or typing your description, the tool automatically (within ~3 seconds):
- **Detects the correct module** and sets the Module dropdown
- **Extracts project metadata** — fills project name and client if mentioned in the text
- **Suggests scope items** — pre-selects the most relevant SAP process IDs from the catalog

If the wrong module is auto-detected, correct it manually using the dropdown. Scope item suggestions will refresh automatically.

---

### Selecting Scope Items

Scope items are the official SAP process IDs (e.g., `BD6`, `J59`, `BJ5`) that ground the BPD in real SAP catalog content.

- Review pre-ticked suggestions and untick anything out of scope
- Use the **search box** to find items by ID (e.g., `BD6`) or keyword (e.g., `planned order`, `MRP`, `goods receipt`)
- Select **3 to 6 items** for the best balance of depth and generation speed

---

### Generating the BPD

Click **Generate BPD**. The Python pipeline runs through the following stages with a progress bar:

| Stage | What the AI Does | Typical Time |
|---|---|---|
| Catalog lookup | Pulls L1–L4 structure from the scope catalog | ~2 sec |
| L2 Overview | Process description, scope items, KPIs | 15–25 sec |
| L3 Process Areas | One area per scope item + BPMN swimlane layout | 20–40 sec |
| L4 Activities | Step-by-step user tasks per area | 20–40 sec |
| L5 Configuration | Fiori app configuration steps and paths | 15–25 sec |
| FTS Assessment | Fit-to-Standard rating per scope item | 15–25 sec |
| E2E Swimlane | Full end-to-end BPMN diagram | 10–20 sec |
| As-Is Process | Legacy/before-state swimlane | 10–20 sec |
| Next Steps | Action items, risks, sign-off table | 10–20 sec |

**Total: approximately 2–4 minutes** for 3–6 scope items.

---

### Reading the Output

**L2 — End-to-End Overview**
Top-level description covering what the process does, which scope items are included, and the key business KPIs it delivers.

**L3 — Process Areas**
One card per area (typically one per scope item), each showing: area description, primary role responsible, SAP Fiori apps used, inputs, outputs, and an interactive BPMN swimlane diagram.

**L4 — Activities**
Numbered step-by-step user tasks within each area — what the user does in the Fiori app and what the system does in response.

**L5 — Business Configuration**
The Fiori-based configuration steps required to enable the process. Each item shows the app name, configuration path, key settings, and purpose.

**E2E Swimlane**
Full end-to-end BPMN swimlane across all roles, from process trigger to completion.

**As-Is Process**
A separate swimlane documenting the current legacy or manual process, with pain points highlighted.

**Fit-to-Standard Assessment (FTS)**
Each scope item assessed as one of three outcomes:
- **FIT** — SAP standard covers the client requirement as delivered
- **PARTIAL FIT** — Standard covers most requirements; minor configuration needed
- **GAP** — Standard does not cover the requirement; a Cloud PE extension or process change is required

**Next Steps**
Prioritised action item table, risks and mitigations register, and a stakeholder sign-off table.

---

### Downloading Documents

After generation, two download buttons appear in the BPD toolbar:

**PDF** — Opens a print-ready version in a new browser tab. Use your browser's print dialog (`Ctrl+P`) and select **Save as PDF**. The PDF includes: cover page, Process Requirement traceability section (your input description), all L2–L5 sections, swimlane diagrams, and the full 8-column FTS table.

**Word (.doc)** — Downloads an editable Word document. Use this for client annotations, tracked changes, or incorporating the BPD into a larger project deliverable.

> The generated BPD is held in browser memory — **download your documents before navigating away or refreshing the page**, as data will be lost.

---

## 5. KDD Generator — Key Design Decisions

The KDD Generator produces a 5-sheet Excel workbook containing Key Design Decisions for your selected SAP scope items. This is the primary structured deliverable for Explore phase client workshops.

### Refreshing the Scope Catalog

The KDD Generator uses `scope-catalog.json`. If a warning banner appears saying your catalog may be outdated:
1. Open **SAP for Me Process Navigator** in Chrome
2. Click the Explore Accelerator extension icon
3. Click **Load Full Catalog** → **Save to Cartridge** → select the application folder

---

### Selecting Scope Items and Project Details

1. Browse or search for scope items by ID, name, or Line of Business
2. Tick the items you want KDDs generated for
3. Enter the **Client name** and **Project name** — these appear on the Excel cover sheet

---

### Generating the KDD Log

Click **Generate KDD**. The Python pipeline runs five stages per scope item:

| Stage | What Happens |
|---|---|
| **1 — Cache check** | Reuses any previously generated KDDs for the same scope item |
| **2 — Past decisions overlay** | Pre-fills answers from approved decisions on previous Accenture Cloud PE projects |
| **3 — Context parsing** | Extracts process description, benefits, and key features from the scope catalog |
| **4 — KDD generation** | Generates 15 design questions across 10 coverage areas using Claude AI |
| **5 — Cloud PE validation** | Auto-corrects any on-premise terminology before saving to the cache |

**The 10 KDD coverage areas generated per scope item:**

Fiori configuration · Master data setup · Approval workflow · Output management · Integration points · Reporting requirements · Authorisations & roles · Data migration · Organisational structure · Number ranges & document types

A badge (`⚙ 3 RICEF`) appears next to each completed scope item showing how many WRICEF objects were identified — these feed the WRICEF Inventory automatically.

---

### The KDD Editor

After generation, open the **KDD Editor** tab to review and enrich individual rows before finalising the log:

- Set or override **Fit/Gap** classification
- Assign **Decision Owner** and **Sign-off Status**
- Add **Decision Made** notes and **Action Items**
- Set **WRICEF Type** on Gap rows (W / R / I / C / E / F) — this populates the WRICEF Inventory
- Add a **RICEF ID** and **RICEF Title** for tracking
- Set **Effort Estimate** (S / M / L / XL)

---

### Downloading the Excel

Click **Download Excel**. The workbook contains five sheets:

| Sheet | Contents |
|---|---|
| **Cover** | Project name, client, generation date, scope item count, SAP release |
| **Instructions** | Facilitator guide — how to use the KDD log in workshops |
| **Scope Overview** | One row per scope item — process description, LOB, business benefits |
| **KDD Master Log** | All design questions with fit/gap, complexity, decision owner, SAP Activate phase, rationale, impact actions, WRICEF type |
| **Summary** | FIT / PARTIAL FIT / GAP counts by Line of Business, WRICEF type breakdown |

---

## 6. WRICEF Inventory — Custom Development Register

The WRICEF Inventory is automatically compiled from your KDD log. Every Gap and Partial Fit decision that requires custom development is classified by type, sized by effort, mapped to a BTP delivery service, and displayed in a filterable register.

> **WRICEF:** **W**orkflow · **R**eport · **I**nterface · **C**onversion · **E**xtension · **F**orm

In SAP S/4HANA Cloud Public Edition, all WRICEF items are delivered through **SAP BTP (Business Technology Platform)** or **Key User Extensions** — never via traditional ABAP or on-premise customisation methods.

---

### WRICEF Types and Cloud PE Delivery

| Type | What It Covers | Cloud PE Delivery Path |
|---|---|---|
| **W — Workflow** | Custom approval workflows, escalation rules, notifications | SAP Build Process Automation (BPA) on BTP |
| **R — Report** | Custom analytical reports, operational reports, dashboards | SAP Analytics Cloud, Embedded Analytics, CDS Views |
| **I — Interface** | Inbound/outbound integrations with external systems | SAP Integration Suite (API Management, iFlows) on BTP |
| **C — Conversion** | Data migration objects, legacy data loads | SAP S/4HANA Migration Cockpit, SAP Data Services |
| **E — Extension (RAP)** | UI extensions, field extensions, business logic | ABAP Cloud RESTful Application Programming Model |
| **E — Extension (CAPM)** | Side-by-side apps, microservices, new UIs | SAP Cloud Application Programming Model on BTP |
| **F — Form** | Output forms — invoices, POs, delivery notes, remittance | SAP Forms by Adobe, SAP Document Management |

---

### How WRICEF Items Are Populated

**Automatically** — During KDD generation, Gap and Partial Fit decisions are assigned a WRICEF type based on the nature of the requirement. The count is shown as a badge next to each completed scope item in the generation log.

**Manually via the KDD Editor** — For any Gap or Partial Fit row, set:
- **WRICEF Type** — W / R / I / C / E (RAP) / E (CAPM) / F
- **RICEF ID** — e.g., `RICEF-001` (for tracking and handover)
- **RICEF Title** — short descriptive name
- **Effort Estimate** — S (Small) / M (Medium) / L (Large) / XL (Extra Large)

---

### Viewing the Inventory — KDD Analysis Tab

Navigate to the **KDD Analysis** tab in the top menu.

**Summary Dashboard** (top of page):

| Tile | What It Shows |
|---|---|
| FIT | Count and % of decisions that are standard SAP fit |
| PARTIAL FIT | Decisions partially covered by standard |
| GAP | Decisions requiring custom development or process change |
| RICEF | Total WRICEF objects identified |
| Approved | KDD rows formally signed off |
| Decisions | % of rows with a recorded decision |

**WRICEF Effort Summary** — A tile grid showing item count per type (W / R / I / C / E / F), with a BTP guidance note listing which BTP services apply — useful for early solution architecture scoping.

**Scope Item Risk Table** — All scope items ranked by gap count and RAG (Red / Amber / Green) status. Use this to prioritise workshop time and identify high-risk areas.

**WRICEF Register Table** — Full filterable register, one row per WRICEF item:

| Column | Description |
|---|---|
| # | Row number |
| RICEF ID | Unique tracking ID (e.g., `RICEF-001`) |
| Type | Classification badge — colour-coded by WRICEF type |
| Title | Short descriptive name of the custom object |
| Scope Item | Source KDD scope item with FIT / GAP badge |
| Module | SAP functional module |
| Effort | S / M / L / XL — sorted largest first by default |
| Complexity | Low / Medium / High |
| Description | What the object needs to do |
| BTP Service | Recommended delivery service on BTP |

**Filters:** Type, Fit/Gap status, Module.

---

### Exporting the WRICEF Register

- The **KDD Excel** Summary sheet includes WRICEF counts by LOB and type
- For a standalone register: in the KDD Editor, filter rows where WRICEF Type is not blank, then **Export to Excel**

---

## 7. F2S Agent — Fit-to-Standard Workshop Deck

The F2S Agent generates a client-ready **Fit-to-Standard Workshop PowerPoint deck** for your selected scope items. It combines the SAP scope catalog, F2S process reference data, BDCQ workshop questions, and your KDD cache into a structured presentation you can deliver directly to the client.

### Opening the F2S Agent

From the dashboard, click the **F2S Workshop** card or tab.

---

### Entering Workshop Details

| Field | What to Enter | Example |
|---|---|---|
| **Workshop Title** | Title shown on the cover slide | Fit-to-Standard Workshop — Finance |
| **Client Name** | Client or company name | ABC Manufacturing Ltd |
| **Facilitator** | Consultant leading the workshop | Jane Smith |
| **Customer Process Owner** | Client-side process owner | John Davies |
| **Workshop Date** | Date of the session | 15 October 2026 |
| **Countries** | Countries in scope — for question localisation | United Kingdom, Germany |
| **SAP Release** | SAP release version | Auto-detected from your catalog |
| **Brand Colour** | Hex colour for the deck theme | #A100FF (Accenture purple — default) |

---

### Scope Item Preview

Enter your scope item IDs (comma-separated, e.g., `BD6, J59, BJ5`). Before generating, the tool displays a **preview table**:

| Column | What It Shows |
|---|---|
| ID | Scope item ID |
| Name | Official SAP process name |
| LOB | Line of Business |
| In Catalog | Whether the ID is found in your scope catalog |
| BDCQ Questions | L1 / L2 / L3 question counts from your BDCQ file |
| KDD Cached | Number of pre-generated KDD rows available for this item |

Use the preview to validate scope IDs and confirm content availability before committing to generation.

---

### Generating the Deck

Click **Generate Workshop Deck**. The Python backend:
1. Loads process data from the scope catalog per scope item
2. Matches BDCQ questions by scope item ID → LOB → domain (cascading fallback)
3. Retrieves any pre-generated KDD rows from the local cache
4. Applies country-specific localisation flags
5. Assembles slides and exports a `.pptx` file to the `output/` folder

**Generation time: 30–90 seconds** depending on scope item count.

---

### The Workshop Deck Contents

Click **Download PPTX** when generation completes. The deck contains:

- **Cover slide** — workshop title, client, facilitator, process owner, date, SAP release, brand colour
- **Agenda slide** — scope items list with LOB and process names
- **One section per scope item:**
  - Process overview and business benefits from the SAP catalog
  - BDCQ questions at L1 (strategic), L2 (process), and L3 (configuration) levels — formatted for client presentation
  - Pre-filled discussion points and reference answers from the KDD cache where available
  - Country-specific compliance notes (e.g., VAT, e-invoicing, withholding tax) where applicable
- **Sign-off slide** — stakeholder approval table with role, name, signature, and date columns

The deck requires no further editing for a standard workshop session.

---

### When to Use Which Tool

| Situation | Use |
|---|---|
| Discovery workshop — confirm fit/gap with client in real time | **F2S Agent** |
| Detailed process design documentation after the workshop | **BPD Agent** |
| Recording and tracking design decisions formally | **KDD Generator** |
| Sizing custom development objects | **WRICEF Inventory** |
| Preparing workshop questions with localisation context | **BDCQ Enricher** |

---

## 8. BDCQ Enricher — Workshop Preparation

The BDCQ Enricher reads the SAP Business Driven Configuration Questionnaire (BDCQ) questions and enriches them with three additional lenses to make them workshop-ready:

1. **Country localisation** — flags mandatory statutory items (VAT, GST, e-invoicing, withholding tax) with the specific legal basis and the standard Cloud PE configuration path
2. **Industry context** — adds vertical-specific sub-questions and emphasis notes for your client's industry (manufacturing, pharma, retail, professional services, etc.)
3. **Cloud PE constraints** — identifies where client expectations (custom reports, SM30 tables, user exits) differ from what Public Edition delivers and recommends the correct Cloud PE extension path

---

### Collecting the BDCQ Files

1. Open **SAP Roadmap Viewer** in Chrome
2. Go to the **Explore phase → Accelerators** tab
3. Click the Explore Accelerator extension icon in the Chrome toolbar
4. Click **Scan** → **Save BDCQ Files** → select the application folder
5. The file `bdcq/bdcq-questions.json` is created automatically

---

### Running the Enricher

In a Claude Code session, type:
```
/s4pc-bdcq-enricher
```

The agent prompts for:
- **Client country** — e.g., United Kingdom, Germany, India, Australia, UAE
- **Client industry** — e.g., Consumer Products, Pharmaceuticals, Retail, Professional Services, Utilities

**Output:** A structured workshop brief, one section per BDCQ question, with:
- Mandatory localisation flags (statutory requirements your client must configure)
- Industry-specific sub-questions and emphasis notes
- Cloud PE constraint warnings where client expectations differ from standard capability
- The recommended configuration or extension path for each constrained item

This brief tells the consultant not just *what to ask* in the workshop, but *what answer to expect and what to validate*.

---

## 9. Understanding the Output Levels (L1–L5)

All process documentation follows SAP's standard five-level process hierarchy:

| Level | Name | What It Describes | Example |
|---|---|---|---|
| **L1** | Line of Business | Overall SAP functional area | Manufacturing |
| **L2** | End-to-End Process | Complete business scenario | Plan-to-Stock |
| **L3** | Process Area | Logical grouping of activities within the scenario | Production Order Management |
| **L4** | Activity | A specific task performed by a user in a Fiori app | Convert Planned Order to Production Order |
| **L5** | Business Configuration | A Fiori-based configuration step that enables the activity | Set MRP Controller in Manage Production Orders app |

---

### BPMN 2.0 Swimlane Notation

The swimlane diagrams in the BPD use standard BPMN 2.0 notation:

| Symbol | Meaning |
|---|---|
| Rounded rectangle | User task — performed in a SAP Fiori app |
| Diamond | Gateway — decision point or branching |
| Thin-border circle | Start event |
| Thick-border circle | End event |
| Solid arrow | Sequence flow — direction of the process |
| Dashed arrow | Message flow — system-to-system or cross-pool communication |

---

## 10. Tips for Best Results

**Write a detailed process description (BPD Agent)**
The description feeds every section — a specific, multi-sentence paragraph produces significantly better L3 areas, swimlanes, and FTS assessments than a vague summary. Include process type, roles, integration points, and any client-specific nuance.

**Correct the module before reviewing scope items (BPD Agent)**
Auto-detection picks the module from your description. If it's wrong, correct it before reviewing suggestions — scope items are filtered by module, so the wrong module shows irrelevant items.

**Use 3–6 scope items (BPD Agent and KDD Generator)**
Fewer than 3 may miss key sub-processes. More than 6 increases generation time significantly and dilutes workshop focus. For large programmes, generate one BPD or KDD batch per functional area.

**Check the preview table before generating (F2S Agent)**
The preview confirms which scope IDs are valid and shows how many BDCQ questions are available. Items showing 0 scope-specific questions will use LOB-level questions instead — valid but less targeted.

**Enrich BDCQ questions before the F2S workshop**
Run the BDCQ Enricher to add country and industry context before generating the F2S deck. Use the enriched brief alongside the deck during the workshop.

**Set WRICEF type on all Gap rows (KDD Editor)**
The WRICEF Inventory only populates from rows where WRICEF Type is set. Review every Gap and Partial Fit row in the KDD Editor after generation and assign the correct type so the register is complete for solution architecture sizing.

**Review FTS assessments with the client**
The FTS table is a starting point, not a final answer. Some AI-assessed FITs may be gaps under specific client configuration constraints, and some GAPs may be resolved by standard config that the AI lacked context for. Validate every GAP and PARTIAL FIT in the workshop.

**Download documents immediately (BPD Agent)**
The BPD is held in browser memory and is lost if you navigate away or refresh the page. Always download PDF and Word exports before leaving the BPD Agent tab.

---

## 11. Cloud PE Rules — What to Expect

All agents in the Explore Accelerator strictly enforce **SAP S/4HANA Cloud Public Edition (Clean Core)** standards. The following never appear in any generated output:

| Forbidden Term | Why Excluded | Correct Cloud PE Alternative |
|---|---|---|
| ABAP customisation | Not permitted in Cloud PE standard tier | Key User Extensions or BTP Side-by-Side |
| User exits / BAdIs | Replaced by the SAP extension framework | BTP Side-by-Side Extensions |
| SAP GUI / SAPGUI | Cloud PE is a Fiori-only environment | SAP Fiori web apps |
| SM30 / SM31 / SM34 | Table maintenance transactions (not available) | Fiori-based customising apps |
| SE16 / SE38 / SE80 | ABAP workbench tools (not available) | ABAP Cloud development tools |
| On-premise | Different SAP deployment model | SAP S/4HANA Cloud Public Edition |
| ECC / R/3 | Legacy system names — avoid in Cloud PE context | "source system" or "legacy system" |
| LSMW / BDC / batch input | Legacy data migration tools | SAP S/4HANA Migration Cockpit |
| Private Cloud / Private Edition | A different SAP edition | SAP S/4HANA Cloud Public Edition |
| Table maintenance | SM30-style config approach | Fiori-based configuration via Manage Your Solution |

When a client requirement cannot be met by Cloud PE standard functionality, the tool flags it as **GAP** in the FTS assessment and the KDD log, and recommends the appropriate Cloud PE delivery path — Key User Extension, BTP Side-by-Side, or a standard SAP alternative process.

---

*Explore Accelerator | Accenture SAP Practice*
*Backend: Python 3 / FastAPI · AI: Claude (Anthropic) · Catalog: SAP for Me · Standards: SAP Activate / Clean Core*
*For support, contact the Accenture SAP Capability Network.*
