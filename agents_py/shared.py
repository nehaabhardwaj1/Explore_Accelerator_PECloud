# agents_py/shared.py — constants shared across all pipeline agents
import os
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent

CLAUDE_MODEL      = os.environ.get("CLAUDE_MODEL", "claude-haiku-4-5-20251001")
CLAUDE_TIMEOUT_S  = int(os.environ.get("CLAUDE_TIMEOUT_S", "240"))  # env-driven; complex processes can take 100-150s

# Increment when any generation prompt changes so KDD rows carry the version
# that produced them — enables quality audits across prompt iterations.
PROMPT_VERSION = "1.2"  # 1.1 → 1.2: merged calls 1+2 into single generation pass (token reduction)

KDD_REQUIRED_FIELDS = [
    "kddId", "scopeItemId", "scopeItemName", "designQuestion",
    "fitGap", "complexity", "status", "module",
    "decisionOwner", "sapActivatePhase", "rationale", "impactActions", "notes",
]

# Cloud PE forbidden terms — single source of truth used by validation_agent and helpers
# Must never appear in generated KDD output
FORBIDDEN_TERMS = [
    "ABAP", "ECC", "R/3", "SE16", "SM30", "SE38", "SE80",
    "user exit", "BAdI", "CMOD", "SMOD",
    "on-premise", "on premise",
    "private cloud",
    "SAP GUI", "SAPGUI",
    "SM31", "SM34", "OBYC",
    "backend custom", "LSMW", "BDC", "batch input",
    "table maintenance",
]

# Alias used by helpers.py detect_on_prem() — same list, one source of truth
ONPREM_TERMS = FORBIDDEN_TERMS

# Cloud PE equivalents — used by validation agent to auto-fix output
AUTO_REPLACEMENTS = {
    "SAP GUI":        "SAP Fiori",
    "SAPGUI":         "SAP Fiori",
    "on-premise":     "Cloud PE",
    "on premise":     "Cloud PE",
    "private cloud":  "Cloud PE",
    "user exit":      "Key User Extension",
    "BAdI":           "BTP Extension",
    "SM30":           "SAP Fiori customizing app",
    "SM31":           "SAP Fiori customizing app",
    "SM34":           "SAP Fiori customizing app",
    "SE16":           "SAP Fiori Display app",
    "SE38":           "ABAP Cloud development",
    "SE80":           "ABAP Cloud development",
    "LSMW":           "SAP S/4HANA Migration Cockpit",
    "BDC":            "SAP S/4HANA Migration Cockpit",
    "batch input":    "SAP S/4HANA Migration Cockpit",
    "ABAP":           "ABAP Cloud",
    "backend custom": "Key User Extension or BTP Side-by-Side",
    "ECC":            "source system",
    "R/3":            "source system",
}

import re as _re

def correct_lob(process_name: str, catalog_lob: str) -> str:
    """SAP's businessProcessGroupName sometimes mis-tags cross-functional processes.
    Use the process name as a primary signal; fall back to catalog LOB."""
    n = (process_name or "").lower()
    if _re.search(r"\bproduc|manufactur|shop floor|production order|work order|\bmrp\b|capacity plan", n):
        return "Manufacturing"
    if _re.search(r"\bwarehouse\b|goods receipt|goods issue|transfer order|\bewm\b|\bwm\b|inbound delivery|outbound delivery", n):
        return "Supply Chain"
    if _re.search(r"\bpurchase order|purchas|procure|sourcing|supplier|vendor eval|\bariba\b|spend analys", n):
        return "Sourcing and Procurement"
    if _re.search(r"\bmaintenance\b|breakdown|corrective maint|preventive maint|equipment manage|plant maintenance", n):
        return "Asset Management"
    if _re.search(r"\bpayroll\b|talent|workforce|employee central|personnel|time management|hr master", n):
        return "Human Resources"
    if _re.search(r"project billing|project management|professional service|time.*expense|project.*revenue", n):
        return "Professional Services"
    if _re.search(r"treasury|cash management|bank account|payment factory|liquidity", n):
        return "Finance"
    if (_re.search(r"order-to-cash|quote.to.cash|\bcrm\b|lead manage", n) or
            (_re.search(r"customer order|opportunity", n) and
             not _re.search(r"project.based|accounting|procurement", n))):
        return "Sales"
    return catalog_lob or "Other"


LOB_MODULE = {
    "Finance":                                 "FIN",
    "FAC Finance and Controlling":             "FIN",
    "Sales":                                   "SD",
    "Sourcing and Procurement":                "MM",
    "Procurement":                             "MM",
    "Manufacturing":                           "PP",
    "Human Resources":                         "HCM",
    "Supply Chain":                            "SCM",
    "Asset Management":                        "PM",
    "Service":                                 "CS",
    "IT Management":                           "IT",
    "Professional Services":                   "PS",
    "R&D and Engineering":                     "RE",
    "Data Management":                         "DM",
    "Database and Data Management":            "DM",
    "Application Platform and Infrastructure": "IT",
    "Integration":                             "IT",
    "Solutions for Specific Industries":       "Cross",
    "VEV Vendor Evaluation":                   "MM",
    "Other":                                   "Cross",
}
