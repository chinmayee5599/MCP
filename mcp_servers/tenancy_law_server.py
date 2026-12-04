"""Tenancy Law & Evidence MCP Server (tenancy_law_mcp)

India-First Model Context Protocol (MCP) server implementing JSON-RPC 2.0 over stdio.
Provides deterministic READ / ANALYZE tools for Indian tenancy disputes:
  1. extract_case_details
  2. check_india_tenancy_deadlines
  3. evaluate_wear_and_tear
  4. assess_evidence
"""

import sys
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

MCP_PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "tenancy_law_mcp"
SERVER_VERSION = "1.0.0-india"

BASE_DIR = Path(__file__).resolve().parent.parent
INDIA_LAWS_FILE = BASE_DIR / "test_data" / "india_laws.json"


def load_laws_database() -> Dict[str, Any]:
    """Loads the Indian tenancy frameworks, state notes, benchmarks, and evidence rules."""
    if not INDIA_LAWS_FILE.exists():
        return {
            "central_frameworks": [],
            "states": {},
            "city_to_state": {},
            "wear_and_tear_benchmarks": {},
            "evidence_catalogue": {},
        }
    with open(INDIA_LAWS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


LAWS_DB = load_laws_database()


def format_inr(amount: Optional[float]) -> str:
    """Formats numeric values in Indian Rupee grouping (e.g. ₹80,000, ₹1,20,000)."""
    if amount is None:
        return "Not specified"
    neg = amount < 0
    val = abs(float(amount))
    has_paise = abs(val - round(val)) >= 0.005
    if has_paise:
        int_part, dec_part = f"{val:.2f}".split(".")
    else:
        int_part = str(int(round(val)))
        dec_part = ""

    if len(int_part) <= 3:
        grouped = int_part
    else:
        last3 = int_part[-3:]
        rest = int_part[:-3]
        pairs = []
        while len(rest) > 2:
            pairs.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            pairs.append(rest)
        grouped = ",".join(reversed(pairs)) + "," + last3

    prefix = "-₹" if neg else "₹"
    return f"{prefix}{grouped}.{dec_part}" if dec_part else f"{prefix}{grouped}"


def _parse_indian_number(num_str: str) -> Optional[float]:
    try:
        return float(num_str.replace(",", "").strip())
    except (ValueError, AttributeError):
        return None


def _parse_date_string(text: str) -> Tuple[Optional[str], Optional[str]]:
    """Extracts date and returns (DD-MM-YYYY, YYYY-MM-DD)."""
    # Try formats like '1 November 2026', '01 Nov 2026', '01-11-2026', '2026-11-01'
    m1 = re.search(
        r"\b(\d{1,2})(?:st|nd|rd|th)?\s+"
        r"(January|February|March|April|May|June|July|August|September|October|November|December|"
        r"Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\s+"
        r"(\d{4})\b",
        text,
        re.IGNORECASE,
    )
    if m1:
        day, mon, yr = int(m1.group(1)), m1.group(2), int(m1.group(3))
        mon_map = {
            "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
            "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
            "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
            "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
        }
        m_num = mon_map.get(mon.lower())
        if m_num:
            try:
                dt = datetime(yr, m_num, day)
                return dt.strftime("%d-%m-%Y"), dt.strftime("%Y-%m-%d")
            except ValueError:
                pass

    m2 = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", text)
    if m2:
        try:
            dt = datetime(int(m2.group(1)), int(m2.group(2)), int(m2.group(3)))
            return dt.strftime("%d-%m-%Y"), dt.strftime("%Y-%m-%d")
        except ValueError:
            pass

    m3 = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", text)
    if m3:
        try:
            dt = datetime(int(m3.group(3)), int(m3.group(2)), int(m3.group(1)))
            return dt.strftime("%d-%m-%Y"), dt.strftime("%Y-%m-%d")
        except ValueError:
            pass

    return None, None


def _resolve_location(text: str, explicit_state: Optional[str], explicit_city: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    states_db = LAWS_DB.get("states", {})
    city_map = LAWS_DB.get("city_to_state", {})
    lowered = text.lower()

    resolved_city = explicit_city.strip() if explicit_city and explicit_city.strip() else None
    resolved_state = explicit_state.strip() if explicit_state and explicit_state.strip() else None

    if not resolved_city:
        for city_kw, st_key in city_map.items():
            if re.search(r"\b" + re.escape(city_kw) + r"\b", lowered):
                resolved_city = city_kw.title()
                if city_kw == "bangalore":
                    resolved_city = "Bengaluru"
                elif city_kw == "cochin":
                    resolved_city = "Kochi"
                elif city_kw == "gurgaon":
                    resolved_city = "Gurugram"
                if not resolved_state:
                    resolved_state = states_db.get(st_key, {}).get("display_name", st_key.title())
                break

    if not resolved_state:
        for st_key, st_data in states_db.items():
            if re.search(r"\b" + re.escape(st_key) + r"\b", lowered):
                resolved_state = st_data.get("display_name", st_key.title())
                break
    else:
        # Normalize state display name if matched
        st_lower = resolved_state.lower()
        if st_lower in states_db:
            resolved_state = states_db[st_lower].get("display_name", resolved_state)
        elif st_lower in city_map:
            resolved_state = states_db[city_map[st_lower]].get("display_name", resolved_state)

    return resolved_state, resolved_city


# -------------------------------------------------------------------------
# Tool 1: extract_case_details (READ / EXTRACT)
# -------------------------------------------------------------------------

TOOL_EXTRACT_CASE_DETAILS = {
    "name": "extract_case_details",
    "description": (
        "Extracts structured Indian tenancy case facts from plain English text and optional form fields: "
        "state, city, move-out date, INR security deposit, returned amount, withheld amount, and deductions."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "case_text": {"type": "string", "description": "Tenant's plain English dispute description"},
            "state": {"type": "string", "description": "Optional explicit Indian State/UT"},
            "city": {"type": "string", "description": "Optional explicit Indian City"},
            "pin_code": {"type": "string", "description": "Optional Indian PIN code"},
            "move_out_date": {"type": "string", "description": "Optional explicit move-out date"},
        },
        "required": ["case_text"],
    },
}


def execute_extract_case_details(arguments: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(arguments, dict):
        return {"isError": True, "error": "Invalid arguments: expected JSON object."}

    case_text = arguments.get("case_text", "")
    if not isinstance(case_text, str) or not case_text.strip():
        return {"isError": True, "error": "Validation Error: 'case_text' must be a non-empty string."}

    state, city = _resolve_location(
        case_text,
        arguments.get("state"),
        arguments.get("city"),
    )
    pin_code = (arguments.get("pin_code") or "").strip() or None
    if not pin_code:
        pin_m = re.search(r"\b([1-9][0-9]{5})\b", case_text)
        if pin_m:
            pin_code = pin_m.group(1)

    explicit_move_out = arguments.get("move_out_date")
    move_out_display, move_out_iso = _parse_date_string(explicit_move_out or case_text)
    if not move_out_display and explicit_move_out:
        move_out_display = explicit_move_out.strip()

    # Extract tenancy duration in months
    tenancy_months: Optional[float] = None
    yr_m = re.search(r"(\d+(?:\.\d+)?)\s*(?:years?|yrs?)", case_text, re.IGNORECASE)
    mo_m = re.search(r"(\d+(?:\.\d+)?)\s*(?:months?|mos?)", case_text, re.IGNORECASE)
    if yr_m:
        tenancy_months = round(float(yr_m.group(1)) * 12.0, 1)
    elif mo_m:
        tenancy_months = round(float(mo_m.group(1)), 1)

    # Extract INR financial figures without inventing values
    deposit_inr: Optional[float] = None
    returned_inr: Optional[float] = None
    withheld_inr: Optional[float] = None

    curr_pattern = r"(?:₹|Rs\.?|INR)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)"

    dep_m = re.search(
        r"(?:paid|deposit(?:ed)?(?:\s+amount)?|security\s+deposit(?:\s+of)?)\s*(?:of|was|is|:)?\s*" + curr_pattern,
        case_text,
        re.IGNORECASE,
    )
    if not dep_m:
        dep_m = re.search(curr_pattern + r"\s*(?:as\s+)?(?:security\s+)?deposit", case_text, re.IGNORECASE)
    if dep_m:
        deposit_inr = _parse_indian_number(dep_m.group(1))

    ret_m = re.search(
        r"(?:returned|refunded|paid\s+back|received\s+back)\s*(?:only\s+)?(?:of|was|is|:)?\s*" + curr_pattern,
        case_text,
        re.IGNORECASE,
    )
    if ret_m:
        returned_inr = _parse_indian_number(ret_m.group(1))

    withheld_m = re.search(
        r"(?:withheld|deducted|kept|retained)\s*(?:a\s+sum\s+of\s+)?(?:of|was|is|:)?\s*" + curr_pattern,
        case_text,
        re.IGNORECASE,
    )
    if withheld_m:
        withheld_inr = _parse_indian_number(withheld_m.group(1))

    # Derive consistent totals only if supported by provided amounts
    if deposit_inr is not None and returned_inr is not None and withheld_inr is None:
        withheld_inr = max(0.0, round(deposit_inr - returned_inr, 2))
    elif deposit_inr is not None and withheld_inr is not None and returned_inr is None:
        returned_inr = max(0.0, round(deposit_inr - withheld_inr, 2))

    # Extract itemized deductions
    deductions: List[Dict[str, Any]] = []
    seen_cats = set()

    # Pattern A: Category — ₹10,000 or Category: ₹10,000 or ₹10,000 for Category
    item_patterns = [
        r"([A-Za-z][A-Za-z\s/&]{2,35}?)\s*(?:[-—–:]|\()\s*" + curr_pattern + r"\)?",
        curr_pattern + r"\s+(?:for|towards|on)\s+([A-Za-z][A-Za-z\s/&]{2,35}?)(?:,|\.|;|\band\b|$)",
    ]
    ignore_words = {"security deposit", "deposit", "returned", "refunded", "withheld", "deducted", "paid", "landlord returned", "amount returned"}

    for idx, pat in enumerate(item_patterns):
        for m in re.finditer(pat, case_text, re.IGNORECASE):
            if idx == 0:
                raw_cat, raw_amt = m.group(1).strip(), m.group(2)
            else:
                raw_amt, raw_cat = m.group(1), m.group(2).strip()
                prefix_ctx = case_text[max(0, m.start() - 25):m.start()].lower()
                tail_ctx = case_text[max(0, m.end() - 4):m.end() + 45]
                if any(w in prefix_ctx for w in ("deducted", "withheld", "kept", "retained")) and re.search(
                    r"(?:,|and)\s+[A-Za-z]", tail_ctx, re.IGNORECASE
                ):
                    if not re.search(r"(?:,|and)\s*(?:₹|Rs\.?|INR)", tail_ctx, re.IGNORECASE):
                        continue

            cat_clean = re.sub(r"^(?:and|for|towards|a|an|the)\s+", "", raw_cat, flags=re.IGNORECASE).strip()
            cat_lower = cat_clean.lower()
            if not cat_clean or any(iw in cat_lower for iw in ignore_words):
                continue

            amt = _parse_indian_number(raw_amt)
            if amt is not None and amt > 0 and cat_lower not in seen_cats:
                seen_cats.add(cat_lower)
                deductions.append({
                    "category": cat_clean[0].upper() + cat_clean[1:],
                    "claimed_amount_inr": amt,
                    "amount_specified": True,
                })

    # Pattern B: Unitemized list of deduction reasons ("deducted ₹25,000 for painting, cleaning and a damaged cupboard")
    if not deductions:
        reason_m = re.search(
            r"(?:deducted|withheld|charged)\s+(?:[^.\n]*?\bfor\b)\s+([^.\n]+)",
            case_text,
            re.IGNORECASE,
        )
        if reason_m:
            clause = reason_m.group(1)
            parts = re.split(r",|\band\b", clause, flags=re.IGNORECASE)
            for part in parts:
                clean = re.sub(r"^(?:a|an|the)\s+", "", part.strip(), flags=re.IGNORECASE).strip(" .;")
                if len(clean) >= 3 and clean.lower() not in seen_cats:
                    seen_cats.add(clean.lower())
                    deductions.append({
                        "category": clean[0].upper() + clean[1:],
                        "claimed_amount_inr": None,
                        "amount_specified": False,
                    })

    # If withheld amount known and sum of itemized deductions equals withheld, keep exact;
    # if single deduction with no amount but withheld known, still mark amount_specified carefully
    if withheld_inr is None and deductions:
        known_sum = sum(d["claimed_amount_inr"] for d in deductions if d["claimed_amount_inr"] is not None)
        if known_sum > 0:
            withheld_inr = known_sum
            if deposit_inr is not None and returned_inr is None:
                returned_inr = max(0.0, round(deposit_inr - withheld_inr, 2))

    # Extract landlord/tenant names if explicitly written (e.g. "Tenant: Ananya Sharma")
    tenant_name = None
    tn_m = re.search(r"\b(?:tenant|my name is|i am)\s*[:\-]?\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})", case_text)
    if tn_m and tn_m.group(1).lower() not in {"india", "bengaluru", "karnataka", "mumbai", "delhi"}:
        tenant_name = tn_m.group(1).strip()

    missing_fields = []
    if not state or not city:
        missing_fields.append("location")
    if deposit_inr is None:
        missing_fields.append("security_deposit_inr")

    return {
        "isError": False,
        "result": {
            "country": "India",
            "state": state,
            "city": city,
            "pin_code": pin_code,
            "property_type": "Residential",
            "tenant_name": tenant_name,
            "move_in_date": None,
            "move_out_date": move_out_display,
            "move_out_date_iso": move_out_iso,
            "tenancy_months": tenancy_months,
            "security_deposit_inr": deposit_inr,
            "amount_returned_inr": returned_inr,
            "amount_withheld_inr": withheld_inr,
            "deductions": deductions,
            "missing_fields": missing_fields,
        },
    }


# -------------------------------------------------------------------------
# Tool 2: check_india_tenancy_deadlines (READ)
# -------------------------------------------------------------------------

TOOL_CHECK_INDIA_DEADLINES = {
    "name": "check_india_tenancy_deadlines",
    "description": (
        "Checks applicable Indian legal frameworks (Transfer of Property Act 1882, Indian Contract Act 1872, "
        "state tenancy rules) and contractual deposit return deadlines without fabricating any nationwide statutory deadline."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "state": {"type": "string", "description": "Indian State or UT (e.g. 'Karnataka', 'Maharashtra')"},
            "city": {"type": "string", "description": "Indian City (e.g. 'Bengaluru', 'Mumbai')"},
            "move_out_date": {"type": "string", "description": "Move-out date if known"},
            "deposit_amount": {"type": "number", "description": "Security deposit amount in INR"},
            "amount_returned": {"type": "number", "description": "Amount returned in INR"},
            "amount_withheld": {"type": "number", "description": "Amount withheld in INR"},
            "rental_agreement_deadline": {"type": "string", "description": "Stated return deadline in rental agreement (e.g. '15 days' or null)"},
            "relevant_case_facts": {"type": "string", "description": "Summary of relevant tenancy facts"},
        },
        "required": ["state"],
    },
}


def execute_check_india_deadlines(arguments: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(arguments, dict):
        return {"isError": True, "error": "Invalid arguments: expected JSON object."}

    raw_state = (arguments.get("state") or "").strip()
    raw_city = (arguments.get("city") or "").strip()
    agreement_deadline = (arguments.get("rental_agreement_deadline") or "").strip()

    if not raw_state and not raw_city:
        return {
            "isError": True,
            "error": "Which Indian state and city is the rental property located in?",
        }

    states_db = LAWS_DB.get("states", {})
    city_map = LAWS_DB.get("city_to_state", {})

    state_key = raw_state.lower()
    if state_key not in states_db and raw_city:
        state_key = city_map.get(raw_city.lower(), state_key)
    if state_key == "delhi (nct)":
        state_key = "delhi"

    state_info = states_db.get(state_key)
    central_frameworks = LAWS_DB.get("central_frameworks", [])

    relevant_sources = [
        {
            "name": f["name"],
            "section": f["section"],
            "basis_type": f["basis_type"],
            "summary": f["summary"],
        }
        for f in central_frameworks
    ]

    if state_info:
        relevant_sources.insert(0, {
            "name": state_info["applicable_legislation"],
            "section": "State Framework (Applicability depends on lease/rent threshold)",
            "basis_type": "Requires verification",
            "summary": state_info["deposit_cap_note"],
        })

    # Honest contractual vs statutory deadline check (NEVER fabricate a nationwide deadline)
    if agreement_deadline:
        return {
            "isError": False,
            "result": {
                "status": "review_required",
                "state": state_info["display_name"] if state_info else raw_state,
                "city": raw_city or "Not specified",
                "applicable_basis": "Contractual",
                "deadline_found": True,
                "deadline": agreement_deadline,
                "deadline_source": "Stated rental/lease agreement clause (Contractual obligation)",
                "statutory_note": (
                    state_info["statutory_deadline_note"]
                    if state_info
                    else "No single nationwide statutory deadline exists in India; contractual terms govern subject to local tenancy laws."
                ),
                "explanation": (
                    f"Based on the rental agreement return timeline provided ({agreement_deadline}), "
                    f"the landlord has a contractual obligation under the Indian Contract Act, 1872 to settle the deposit "
                    f"within {agreement_deadline} of vacant handover, subject to verification of the executed lease clause."
                ),
                "confidence": "high",
                "legal_frameworks": relevant_sources,
            },
        }

    # When no explicit contractual deadline was provided: follow Section 3 strictly
    return {
        "isError": False,
        "result": {
            "status": "no_clear_statutory_deadline_found",
            "state": state_info["display_name"] if state_info else (raw_state or "India"),
            "city": raw_city or "Not specified",
            "applicable_basis": "Requires verification",
            "deadline_found": False,
            "deadline": None,
            "deadline_source": "Rental agreement & applicable state/local rules",
            "statutory_note": state_info["statutory_deadline_note"] if state_info else "",
            "explanation": (
                "No single nationwide statutory deadline could be confidently established from the available information. "
                "The rental agreement and applicable local/state rules should be reviewed."
            ),
            "confidence": "low",
            "legal_frameworks": relevant_sources,
        },
    }


# -------------------------------------------------------------------------
# Tool 3: evaluate_wear_and_tear (READ / ANALYZE)
# -------------------------------------------------------------------------

TOOL_EVALUATE_WEAR_AND_TEAR = {
    "name": "evaluate_wear_and_tear",
    "description": (
        "Evaluates a landlord's deposit deduction in INR against Indian tenancy standards "
        "(Transfer of Property Act 1882 s.108(B)(m), Indian Contract Act 1872 s.73/74), "
        "handover condition, tenancy duration, and evidence without prematurely declaring deductions illegal."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "item": {"type": "string", "description": "Deduction item name (e.g. 'Painting', 'Cleaning', 'Damaged cupboard')"},
            "deduction_amount": {"type": ["number", "null"], "description": "Claimed deduction amount in INR (null if unitemized)"},
            "age_condition": {"type": "string", "description": "Tenancy duration or condition notes"},
            "description": {"type": "string", "description": "Context about the item"},
            "tenant_evidence": {"type": "array", "items": {"type": "string"}, "description": "List of evidence items tenant possesses"},
            "landlord_explanation": {"type": "string", "description": "Explanation/invoices provided by landlord if any"},
            "property_type": {"type": "string", "description": "Residential or Commercial"},
            "lease_terms": {"type": "string", "description": "Relevant lease terms if specified"},
        },
        "required": ["item"],
    },
}


def execute_evaluate_wear_and_tear(arguments: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(arguments, dict):
        return {"isError": True, "error": "Invalid arguments: expected JSON object."}

    item = (arguments.get("item") or arguments.get("item_category") or "").strip()
    if not item:
        return {"isError": True, "error": "Validation Error: 'item' must be a non-empty string."}

    raw_amt = arguments.get("deduction_amount")
    if raw_amt is None:
        raw_amt = arguments.get("amount")
    claimed_amt: Optional[float] = float(raw_amt) if isinstance(raw_amt, (int, float)) else None

    if claimed_amt is not None and claimed_amt < 0:
        return {"isError": True, "error": "Validation Error: 'deduction_amount' cannot be negative."}

    evidence_list = [str(e).lower() for e in (arguments.get("tenant_evidence") or [])]
    has_photos = any("photo" in e or "video" in e or "inspection" in e for e in evidence_list)
    has_invoices = any("repair invoice" in e or "cleaning invoice" in e for e in evidence_list)
    has_agreement = any("rental agreement" in e for e in evidence_list)

    benchmarks = LAWS_DB.get("wear_and_tear_benchmarks", {})
    item_lower = item.lower()
    matched_key = None
    matched_benchmark = None

    for key, b in benchmarks.items():
        if key in item_lower or any(re.search(r"\b" + re.escape(kw) + r"\b", item_lower) for kw in b.get("keywords", [])):
            matched_key = key
            matched_benchmark = b
            break

    if matched_key == "painting":
        classification = "Likely ordinary wear and tear"
        status_label = "Potentially disputable"
        status_badge = "Review"
        legal_basis = "Statutory & Contractual (Transfer of Property Act s.108(B)(m))"
        short_assessment = "Possible ordinary wear (verify lease painting clause)"
        reasoning = (
            f"{matched_benchmark['typical_wear_factors']} Under Indian Contract Act s.73/74, "
            "even where repainting is claimed, the landlord must show actual loss or an enforceable agreement clause."
        )
        # Estimate potentially disputable portion conservatively based on evidence/uncertainty
        if claimed_amt is not None:
            est_disputable = round(claimed_amt * 1.0, 2) if has_photos else round(claimed_amt * 0.8, 2)
        else:
            est_disputable = None

    elif matched_key == "cleaning":
        classification = "Likely ordinary wear and tear"
        status_label = "Potentially disputable"
        status_badge = "Review"
        legal_basis = "Contractual & General guidance"
        short_assessment = "Depends on handover condition & invoices"
        reasoning = (
            f"{matched_benchmark['typical_wear_factors']} Routine turnover cleaning is generally disputable "
            "unless backed by actual cleaning invoices showing premises were left beyond broom-clean condition."
        )
        if claimed_amt is not None:
            est_disputable = round(claimed_amt * 1.0, 2) if has_photos else round(claimed_amt * 1.0, 2)
        else:
            est_disputable = None

    elif matched_key == "cupboard_or_furniture":
        classification = "Potentially chargeable damage"
        status_label = "Evidence needed"
        status_badge = "Evidence needed"
        legal_basis = "Contractual / Requires verification (Indian Contract Act s.73/74)"
        short_assessment = "Potential damage (verify age, photos & repair bill)"
        reasoning = (
            f"{matched_benchmark['typical_wear_factors']} Physical damage to a cupboard/fixture may be chargeable if "
            "caused beyond ordinary use, but the deduction must be substantiated by actual repair bills and depreciation, not arbitrary estimates."
        )
        # Partial/unverified portion if repair invoice or photos are missing (e.g. 50% disputed until invoice proved, or 30% depreciation buffer)
        if claimed_amt is not None:
            est_disputable = 0.0 if (has_invoices and not has_photos) else round(claimed_amt * 0.5, 2)
            # Note: If neither photos nor repair invoice exists, tenant can legitimately demand itemization/depreciation review (e.g. 30-50%)
        else:
            est_disputable = None

    elif matched_key == "plumbing_or_electrical":
        classification = "Insufficient information"
        status_label = "Potentially disputable"
        status_badge = "Review"
        legal_basis = "General guidance & Transfer of Property Act s.108"
        short_assessment = "Age-related fixture wear vs misuse"
        reasoning = matched_benchmark["typical_wear_factors"]
        est_disputable = round(claimed_amt * 0.5, 2) if claimed_amt is not None else None

    else:
        classification = "Insufficient information"
        status_label = "Requires verification"
        status_badge = "Evidence needed"
        legal_basis = "Requires verification"
        short_assessment = "Requires itemized bill & handover proof"
        reasoning = (
            f"No specific wear-and-tear benchmark matched '{item}'. Under Indian Contract Act, 1872 (Sections 73–74), "
            "landlord deductions should be supported by verifiable loss and actual invoices."
        )
        est_disputable = round(claimed_amt * 0.5, 2) if claimed_amt is not None else None

    evidence_needed = (
        matched_benchmark.get("evidence_required", [])
        if matched_benchmark
        else ["Rental agreement", "Move-in and move-out photos", "Vendor repair invoice"]
    )
    if not has_agreement and "Rental agreement" not in evidence_needed:
        evidence_needed.append("Rental agreement")

    return {
        "isError": False,
        "result": {
            "item": item,
            "claimed_amount_inr": claimed_amt,
            "classification": classification,
            "status_label": status_label,
            "status_badge": status_badge,
            "legal_basis": legal_basis,
            "short_assessment": short_assessment,
            "reasoning": reasoning,
            "evidence_needed": evidence_needed,
            "estimated_disputed_amount_inr": est_disputable,
        },
    }


# -------------------------------------------------------------------------
# Tool 4: assess_evidence (READ / ANALYZE)
# -------------------------------------------------------------------------

TOOL_ASSESS_EVIDENCE = {
    "name": "assess_evidence",
    "description": (
        "Evaluates tenant-submitted evidence items (rental agreement, receipts, move-in/move-out photos, messages, invoices) "
        "to determine overall evidence strength (Strong / Moderate / Weak / Missing) and highlight evidentiary gaps."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "evidence_items": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of available evidence categories",
            },
            "evidence_notes": {
                "type": "string",
                "description": "Optional additional description of tenant evidence",
            },
            "deduction_categories": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Categories of deductions claimed by landlord",
            },
        },
        "required": ["evidence_items"],
    },
}


def execute_assess_evidence(arguments: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(arguments, dict):
        return {"isError": True, "error": "Invalid arguments: expected JSON object."}

    raw_items = arguments.get("evidence_items") or []
    notes = (arguments.get("evidence_notes") or "").strip()
    deduction_cats = arguments.get("deduction_categories") or []

    catalogue = LAWS_DB.get("evidence_catalogue", {})
    score = 0
    recognized = []
    missing_critical = []

    lower_items = {str(x).strip().lower(): str(x).strip() for x in raw_items if str(x).strip()}

    for cat_name, meta in catalogue.items():
        if cat_name.lower() in lower_items:
            score += meta.get("weight", 10)
            recognized.append({"item": cat_name, "role": meta.get("role", "")})
        else:
            if cat_name in ("Rental agreement", "Bank transaction", "Move-out photos", "Deduction statement", "Repair invoices"):
                missing_critical.append(cat_name)

    if notes and len(notes) > 10:
        score += 10

    if score >= 55:
        strength = "Strong"
    elif score >= 30:
        strength = "Moderate"
    elif score > 0:
        strength = "Weak"
    else:
        strength = "Missing"

    guidance = []
    if "Rental agreement" in missing_critical:
        guidance.append("Locate the executed rental/leave-and-license agreement to confirm notice/painting/handover clauses.")
    if "Move-out photos" in missing_critical:
        guidance.append("Gather any handover photographs, walkthrough videos, or society gate/handover messages showing condition.")
    if "Repair invoices" in missing_critical:
        guidance.append("Request itemized vendor invoices from the landlord for any repair/damage deduction claimed.")

    if not guidance:
        guidance.append("Core evidentiary foundation is available; preserve original digital timestamps and bank references.")

    return {
        "isError": False,
        "result": {
            "evidence_strength": strength,
            "score": min(score, 100),
            "provided_count": len(recognized),
            "recognized_evidence": recognized,
            "missing_recommended_evidence": missing_critical,
            "recommendations": guidance,
            "evaluated_against_categories": deduction_cats,
        },
    }


# -------------------------------------------------------------------------
# Tool Registry & JSON-RPC Server Loop
# -------------------------------------------------------------------------

TOOLS = {
    "extract_case_details": {
        "definition": TOOL_EXTRACT_CASE_DETAILS,
        "handler": execute_extract_case_details,
    },
    "check_india_tenancy_deadlines": {
        "definition": TOOL_CHECK_INDIA_DEADLINES,
        "handler": execute_check_india_deadlines,
    },
    "evaluate_wear_and_tear": {
        "definition": TOOL_EVALUATE_WEAR_AND_TEAR,
        "handler": execute_evaluate_wear_and_tear,
    },
    "assess_evidence": {
        "definition": TOOL_ASSESS_EVIDENCE,
        "handler": execute_assess_evidence,
    },
}


def handle_initialize(params: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "protocolVersion": MCP_PROTOCOL_VERSION,
        "capabilities": {"tools": {"listChanged": False}},
        "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        "instructions": "India-first residential tenancy & security deposit MCP intelligence server.",
    }


def handle_tools_list(params: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    return {"tools": [tool["definition"] for tool in TOOLS.values()]}


def handle_tools_call(params: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not params or not isinstance(params, dict):
        return {"content": [{"type": "text", "text": "Error: Missing parameters for tools/call"}], "isError": True}

    tool_name = params.get("name")
    arguments = params.get("arguments", {})

    if tool_name not in TOOLS:
        return {"content": [{"type": "text", "text": f"Error: Tool '{tool_name}' not found."}], "isError": True}

    execution_result = TOOLS[tool_name]["handler"](arguments)
    if execution_result.get("isError"):
        return {"content": [{"type": "text", "text": execution_result["error"]}], "isError": True}

    return {
        "content": [{"type": "text", "text": json.dumps(execution_result["result"], indent=2)}],
        "isError": False,
    }


def process_json_rpc(request_str: str) -> Optional[str]:
    try:
        request = json.loads(request_str)
    except json.JSONDecodeError as e:
        return json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {str(e)}"}})

    if not isinstance(request, dict) or request.get("jsonrpc") != "2.0":
        req_id = request.get("id") if isinstance(request, dict) else None
        return json.dumps({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32600, "message": "Invalid Request"}})

    req_id = request.get("id")
    method = request.get("method")
    params = request.get("params")

    if req_id is None:
        return None

    try:
        if method == "initialize":
            result = handle_initialize(params)
        elif method == "tools/list":
            result = handle_tools_list(params)
        elif method == "tools/call":
            result = handle_tools_call(params)
        elif method == "ping":
            result = {}
        else:
            return json.dumps({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: '{method}'"}})
        return json.dumps({"jsonrpc": "2.0", "id": req_id, "result": result})
    except Exception as e:
        return json.dumps({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32603, "message": f"Internal RPC error: {str(e)}"}})


def run_stdio_server():
    sys.stderr.write(f"[{SERVER_NAME}] Starting India-First MCP Stdio Server v{SERVER_VERSION}...\n")
    sys.stderr.flush()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        response = process_json_rpc(line)
        if response:
            sys.stdout.write(response + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    run_stdio_server()
