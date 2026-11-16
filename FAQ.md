# Explore Accelerator — Frequently Asked Questions
**SAP S/4HANA Cloud Public Edition | Accenture SAP Practice**

---

## General

**Q: What is the Explore Accelerator and who is it for?**
It is an AI-powered tool for Accenture SAP consultants working on SAP S/4HANA Cloud Public Edition implementations. It automates Business Process Documentation (BPD), Key Design Decisions (KDD), and BDCQ workshop preparation during the SAP Activate Explore phase. It is designed for functional consultants, solution architects, and project leads — no technical or coding knowledge is required.

---

**Q: Does this tool work for SAP S/4HANA On-Premise or Private Cloud?**
No. The Explore Accelerator is built exclusively for **SAP S/4HANA Cloud Public Edition** (formerly known as SAP S/4HANA Cloud). All output strictly follows Clean Core standards. On-premise configuration paths, custom ABAP, and traditional transactions (SE16, SM30, etc.) are never referenced.

---

**Q: Is the output AI-generated or does it come from SAP official content?**
Both. The process structure (L1 through L4 levels) is grounded in the **official SAP scope catalog** (657 processes from SAP for Me Process Navigator). The AI enriches this foundation with swimlane layouts, activity steps, configuration guidance, and FTS assessments — it does not invent the process hierarchy. This means the scope item IDs, process names, LOB groupings, and high-level flows always match SAP's own documentation.

---

**Q: How long does it take to generate a BPD?**
Typically **2–4 minutes** for 3–5 scope items. The time scales with the number of scope items selected. You can monitor progress via the status bar on screen.

---

**Q: Can I generate BPDs for multiple modules in one session?**
Each BPD generation is for one module at a time. If your project spans multiple modules (e.g., Manufacturing + Sourcing & Procurement), generate a separate BPD for each module and combine them in the final deliverable.

---

## BPD Agent

**Q: The auto-fill selected the wrong module. What should I do?**
Change the Module dropdown manually to the correct area. Once you change it, the scope item suggestions automatically refresh based on the new module. Any scope items pre-selected from the previous module will be cleared — review and re-select the relevant ones.

---

**Q: The auto-fill pre-selected scope items that are not relevant. Is that expected?**
The auto-selection is a suggestion, not a final answer. It scores scope items based on keyword overlap between your description and the scope catalog. Review the pre-selected items and untick anything that is not in scope. It is normal to remove 1–3 suggestions and add 1–2 that were missed.

---

**Q: I pasted my description but nothing happened — the form did not auto-fill.**
The auto-fill triggers approximately 1.2 seconds after you stop typing. If the form still does not fill after 5 seconds, check that:
- The server is running (you should see the status indicator as green at the top of the page)
- Your description is at least a few sentences long — very short inputs may not have enough context for extraction
- Try clicking somewhere else on the page after pasting to ensure the input event fires

---

**Q: The scope item search returns items from the wrong module. Why?**
When you type a scope item ID directly (e.g., `BD6`), the search returns exact matches regardless of module. When you type keywords, results are filtered by the currently selected module. If you are looking across all modules, you can type the scope ID directly.

---

**Q: Generation stopped partway through and showed an error. What do I do?**
Click **Generate BPD** again. The pipeline will pick up from where it left off using intermediate caching. If the error repeats, check:
1. The server is still running (check the terminal window that launched via `START.bat`)
2. Your internet connection is stable — the AI calls need network access
3. If the error message mentions "timed out", the AI took too long for a complex section. Try reducing the number of scope items and generating again.

---

**Q: The swimlane diagram looks empty or shows an error.**
Swimlane generation depends on the process having clearly defined roles and steps. If the generated L3 areas have very little content (unusual process scope items, or very generic descriptions), the swimlane may be sparse. Try enriching your description with more role-specific detail (e.g., "the production planner runs the MRP job, the shop floor supervisor confirms the production order").

---

**Q: The FTS assessment shows everything as FIT. Is that accurate?**
This can happen when the process description closely matches standard SAP functionality. The AI is conservative — it flags GAP only when there is a clear mismatch between the described requirement and what Cloud PE delivers out of the box. Review the GAP and PARTIAL FIT rows critically in your workshop. If you believe something should be flagged as a gap, you can note it manually in the Word document.

---

**Q: Can I edit the generated BPD before downloading?**
The on-screen output is not directly editable. Download the **Word document** (.doc) and edit it in Microsoft Word — you can add, remove, or modify any section, add client comments, or apply your firm's document template.

---

**Q: The PDF looks different from the Word document. Which one should I use?**
Use **PDF** for sharing with clients in read-only format (presentations, email attachments, formal sign-off). Use **Word** when you need to annotate, track changes, or incorporate the content into a larger document. The content is the same in both — the formatting differs slightly due to the different rendering engines.

---

**Q: I navigated away from the BPD Agent and my generated document is gone. Can I recover it?**
No — the generated BPD is held in browser memory and is lost when you navigate away or refresh. Always download your PDF and Word documents immediately after generation before doing anything else.

---

**Q: Can I generate a BPD for a custom process that is not in the SAP scope catalog?**
The tool is optimised for standard SAP scope items. If you select scope items that are close to your process (even if not an exact match) and provide a detailed description, the AI will adapt the output accordingly. For highly custom processes with no analogous standard scope item, the output quality will be lower.

---

## KDD Generator

**Q: How do I know if my scope-catalog.json is up to date?**
The tool checks the SAP release embedded in the catalog and compares it to the current expected release. SAP releases a new version every February and August. If your catalog is more than 6 months old, a warning banner appears — click it to see which release your catalog is on. Re-export the catalog from SAP for Me Process Navigator using the Chrome extension to get the latest version.

---

**Q: The KDD log has some answers pre-filled already. Where did those come from?**
Pre-filled answers come from the **past decisions library** — a curated set of approved design decisions from previous Accenture SAP Cloud PE projects. These are grounded in real client decisions and represent common patterns. Review each pre-filled answer to confirm it is appropriate for your specific client context before presenting in a workshop.

---

**Q: Some KDD rows say "RICEF" in the notes. What does that mean?**
RICEF stands for Reports, Interfaces, Conversions, Extensions, and Forms — the traditional classification for custom development work. The KDD Generator automatically classifies GAP and PARTIAL FIT decisions by RICEF type so the project team can estimate custom development effort. In Cloud PE, RICEF items are delivered via SAP BTP or Key User Extensions, not traditional ABAP.

---

**Q: Can I generate KDDs for the same scope item twice to get different output?**
Yes, but the cache means you will get the same output unless you clear the cache first. To regenerate a specific item, go to **Settings → Clear KDD Cache** and clear the relevant entries. Then regenerate.

---

**Q: The Excel file downloaded but some cells are empty. Is that a problem?**
A small number of empty cells is normal — not every design question applies to every process. Fields like "Integration Impact" or "Output Format" may be blank for processes that have no outputs or integrations. If entire rows are empty (KDD ID but no content), this may indicate a generation error for that item — try regenerating just those scope items individually.

---

## F2S Agent

**Q: What is the difference between the F2S Agent and the BPD Agent?**
The F2S Agent generates a **workshop facilitation deck** — a PowerPoint presentation you run with the client to discover their requirements and confirm fit or gap against SAP standard. The BPD Agent generates **process documentation** — a detailed L2-to-L5 design document you produce after the workshop to record the agreed process. Use F2S first to run the discovery workshop, then use BPD to document the outcome.

---

**Q: The preview table shows 0 BDCQ questions for a scope item. Will the deck still work?**
Yes. When no questions are matched by scope item ID, the tool automatically falls back to questions at the LOB (Line of Business) level, then at the full domain level. The deck will still contain relevant questions — they are just drawn from the broader LOB pool rather than being specific to that exact scope item. To get more targeted questions, ensure your `bdcq/bdcq-questions.json` file is up to date by re-downloading it from SAP Roadmap Viewer.

---

**Q: What does the "Countries" field do in the F2S Agent?**
Entering one or more countries enables localisation of the workshop questions. For example, entering "United Kingdom" flags VAT-relevant questions as mandatory, and "Germany" flags e-invoicing and GoBD compliance questions. Multiple countries can be entered for multi-country rollouts — the deck will note which questions are country-specific and which are global.

---

**Q: The F2S deck does not include questions for one of my scope items. Why?**
Check the preview table before generating — if a scope item shows "Not in catalog" it means the ID is not found in either the scope catalog or the F2S index. Verify the scope item ID is correct (IDs are case-sensitive and must match the SAP catalog format exactly, e.g., `BD6` not `bd6`). If the ID is correct, your catalog may be outdated — re-export from SAP for Me Process Navigator.

---

**Q: Can I change the brand colour in the deck?**
Yes. The **Brand Colour** field accepts any hex colour code (e.g., `#A100FF` for Accenture purple, `#0070F3` for a blue theme). The colour is applied to the cover slide, section headers, and table header rows throughout the deck. The default is Accenture purple (`#A100FF`).

---

**Q: How long does the F2S deck take to generate?**
Typically 30–90 seconds for 3–6 scope items. The generation time scales with the number of scope items and the volume of BDCQ questions available for each item. The status bar shows progress during generation.

---

## BDCQ Enricher

**Q: Where do I get the BDCQ questions from?**
The BDCQ questions are published by SAP in the Roadmap Viewer. Use the Explore Accelerator Chrome extension to scan and save them:
1. Open SAP Roadmap Viewer in Chrome
2. Navigate to the Explore phase, Accelerators tab
3. Click the extension icon → Scan → Save BDCQ Files
4. Select the project folder — the file `bdcq/bdcq-questions.json` is created

---

**Q: The BDCQ enricher does not know my country's specific tax rules. What should I do?**
The tool covers statutory requirements for the most common implementation countries (US, UK, Germany, France, Netherlands, Australia, India, UAE, Saudi Arabia, Singapore, and others). If your country is not listed or has recently changed its regulations, add a note in the workshop brief and verify the specific requirements with your local SAP tax consultant.

---

**Q: The enriched BDCQ flagged several items as MANDATORY. What does that mean?**
MANDATORY items are statutory requirements — legal obligations your client must configure correctly regardless of their preference. These are typically tax-related (VAT, GST, withholding tax, e-invoicing) or local regulatory requirements (GDPR data residency, country-specific payment formats). These should be prioritised in the workshop and signed off by the client's finance or legal team.

---

## Technical & Access

**Q: The application does not start when I run START.bat.**
Check the following:
1. Python is installed — open a command prompt and type `python --version` (should show 3.9 or higher)
2. The `SETUP.bat` was run first to create the virtual environment
3. Port 3000 is not in use by another application — check by opening `http://localhost:3000` in a browser; if something else responds, stop that application first
4. Look at the terminal window opened by `START.bat` for red error messages — these describe the specific issue

---

**Q: Can multiple people use the tool at the same time?**
The application runs locally on a single laptop. For team use, one team member runs the server and shares their screen, or each consultant runs their own local instance. There is no shared server deployment in the current release.

---

**Q: Is the generated content confidential? Does it get sent to external servers?**
The tool sends your prompts to Anthropic's Claude AI API (via the local Claude CLI) to generate content. Your prompt text, including the process description and client name, is sent to Anthropic's infrastructure. Do not include highly sensitive personal data, unreleased financial results, or content covered by client NDA that prohibits sharing with third-party AI services. Refer to your engagement's data handling guidelines.

---

**Q: The Chrome extension is not showing up in my browser.**
Check that:
1. Developer mode is enabled in `chrome://extensions`
2. The extension was loaded from the correct folder (`SAPDeckAgent_v27/` directory, not the zip file)
3. The extension does not show any error badge — if it does, click on it to see the error detail

---

**Q: How do I update the tool when a new version is released?**
Pull the latest code from the project repository and re-run `SETUP.bat` to pick up any new Python dependencies. Your existing `scope-catalog.json` and `bdcq/bdcq-questions.json` files are preserved — you do not need to re-export them unless they are outdated.

---

*Explore Accelerator | Accenture SAP Practice | SAP S/4HANA Cloud Public Edition*
*For support, contact the Accenture SAP Capability Network.*
