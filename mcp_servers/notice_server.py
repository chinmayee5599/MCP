"""Formal Notice MCP Server (formal_notice_mcp)

India-First MCP server implementing JSON-RPC 2.0 over stdio for ACTION/WRITE operations.
Assembles and formats professional Indian residential tenant demand communications
only after explicit human approval. Never sends communications automatically.
"""

import sys
import json
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

MCP_PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "formal_notice_mcp"
SERVER_VERSION = "1.0.0-india"


def format_inr(amount: Optional[float]) -> str:
    """Formats numeric values in Indian Rupee grouping (e.g. ₹80,000, ₹1,20,000)."""
    if amount is None:
        return "[Amount Not Specified]"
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


TOOL_STAGE_FORMAL_DEMAND = {
    "name": "stage_formal_demand_letter",
    "description": (
        "ACTION/WRITE TOOL: Compiles a formal Indian tenant demand communication for refund of "
        "security deposit / disputed deductions using INR formatting and verified contractual/legal references. "
        "Requires explicit human approval before generation."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "tenant_name": {"type": "string", "description": "Full name of the tenant or placeholder"},
            "tenant_address": {"type": "string", "description": "Current correspondence address of tenant"},
            "landlord_name": {"type": "string", "description": "Full name of the landlord/owner or placeholder"},
            "landlord_address": {"type": "string", "description": "Address of landlord"},
            "property_address": {"type": "string", "description": "Address of the rented premises in India"},
            "lease_dates": {"type": "string", "description": "Tenancy/lease duration or move-in/move-out dates"},
            "move_out_date": {"type": "string", "description": "Date possession was handed over"},
            "security_deposit_inr": {"type": "number", "description": "Total security deposit paid in INR"},
            "amount_returned_inr": {"type": "number", "description": "Deposit amount already returned in INR"},
            "amount_withheld_inr": {"type": "number", "description": "Total amount withheld in INR"},
            "requested_refund_inr": {"type": "number", "description": "Requested refund amount in INR"},
            "disputed_deductions": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Itemized deduction findings and basis",
            },
            "legal_basis": {"type": "string", "description": "Verified contractual/legal basis summary"},
            "evidence_summary": {"type": "string", "description": "Summary of available supporting evidence"},
            "payment_details": {"type": "string", "description": "Optional bank transfer / UPI details for refund"},
            "demand_deadline_days": {"type": "integer", "description": "Reasonable response period in calendar days (default 14)"},
        },
        "required": ["requested_refund_inr", "disputed_deductions", "legal_basis"],
    },
}


def execute_stage_formal_demand(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """Compiles an Indian-law-aware formal demand communication without fabricating missing details."""
    if not isinstance(arguments, dict):
        return {"isError": True, "error": "Invalid arguments: expected JSON object."}

    requested_refund = arguments.get("requested_refund_inr")
    if requested_refund is None:
        requested_refund = arguments.get("dispute_amount")

    deductions = arguments.get("disputed_deductions") or arguments.get("violations")
    legal_basis = arguments.get("legal_basis") or arguments.get("statutory_citation")

    if requested_refund is None or not isinstance(requested_refund, (int, float)) or requested_refund <= 0:
        return {"isError": True, "error": "Validation Error: 'requested_refund_inr' must be a positive number > 0."}

    if not deductions or not isinstance(deductions, list) or len(deductions) == 0:
        return {"isError": True, "error": "Validation Error: 'disputed_deductions' must be a non-empty list."}

    if not legal_basis or not isinstance(legal_basis, str):
        return {"isError": True, "error": "Validation Error: 'legal_basis' must be a non-empty string."}

    tenant_name = (arguments.get("tenant_name") or "").strip() or "[Tenant Full Name]"
    tenant_address = (arguments.get("tenant_address") or "").strip() or "[Tenant Current Correspondence Address]"
    landlord_name = (arguments.get("landlord_name") or "").strip() or "[Landlord / Owner Name]"
    landlord_address = (arguments.get("landlord_address") or "").strip() or "[Landlord Postal / Email Address]"
    property_address = (arguments.get("property_address") or arguments.get("rental_address") or "").strip() or "[Rented Property Address, City, State, PIN]"
    lease_dates = (arguments.get("lease_dates") or "").strip() or "[Move-In Date] to [Move-Out Date]"
    move_out_date = (arguments.get("move_out_date") or "").strip() or "[Move-Out Date]"

    dep_inr = arguments.get("security_deposit_inr")
    ret_inr = arguments.get("amount_returned_inr")
    withheld_inr = arguments.get("amount_withheld_inr")
    req_refund_float = float(requested_refund)

    evidence_summary = (arguments.get("evidence_summary") or "").strip() or "Supporting handover records, deposit payment proofs, and correspondence as applicable."
    payment_details = (arguments.get("payment_details") or "").strip() or "[Optional: Tenant Bank Account / IFSC / UPI ID for Refund Transfer]"
    demand_days = int(arguments.get("demand_deadline_days") or 14)

    today_str = datetime.now().strftime("%d %B %Y")
    response_due_date = (datetime.now() + timedelta(days=demand_days)).strftime("%d %B %Y")

    deductions_text = "\n".join([f"  - {d}" for d in deductions])

    letter_text = f"""
================================================================================
       FORMAL DEMAND FOR REFUND OF SECURITY DEPOSIT / DISPUTED DEDUCTIONS
================================================================================

Date: {today_str}
Mode of Delivery: [Registered Post / Speed Post / Email]

TO:
{landlord_name}
{landlord_address}

FROM:
{tenant_name}
{tenant_address}

SUBJECT: Formal Demand for Refund of Security Deposit / Disputed Deductions
         Premises: {property_address}

Dear {landlord_name},

I write with reference to my residential tenancy at {property_address} (Lease Period: {lease_dates}, possession handed over on {move_out_date}).

1. DEPOSIT & SETTLEMENT SUMMARY
  - Total Security Deposit Paid:      {format_inr(dep_inr)}
  - Amount Already Returned:          {format_inr(ret_inr)}
  - Total Amount Withheld:            {format_inr(withheld_inr)}
  - Disputed Refund Amount Requested: {format_inr(req_refund_float)}

2. DISPUTED DEDUCTIONS & ASSESSMENT
Based on the handover condition and available information, the following deductions require review and/or refund:
{deductions_text}

3. CONTRACTUAL & LEGAL BASIS
{legal_basis}

Under applicable Indian contract and property principles (including Section 108(B)(m) of the Transfer of Property Act, 1882 regarding reasonable wear and tear, and Sections 73–74 of the Indian Contract Act, 1872 regarding proof of actual loss/reasonable compensation), deductions cannot be made arbitrarily for ordinary wear and tear without verifiable basis or supporting repair invoices.

4. EVIDENCE SUMMARY
{evidence_summary}

5. REQUESTED ACTION & RESPONSE TIMELINE
I request you to either:
  (a) Refund the disputed sum of {format_inr(req_refund_float)} within {demand_days} days from receipt of this communication (by {response_due_date}); OR
  (b) Provide clear written justification along with supporting itemized third-party repair/service invoices and contractual clauses for any specific deduction you maintain is chargeable.

Refund Payment Details (if transferring electronically):
  {payment_details}

This notice is issued without prejudice to the tenant's rights and remedies available under the applicable agreement and law.

Yours sincerely,

________________________________________
{tenant_name}
Date: {today_str}
================================================================================
""".strip()

    return {
        "isError": False,
        "result": {
            "status": "STAGED_FORMAL_NOTICE",
            "document_title": "Formal Demand for Refund of Security Deposit / Disputed Deductions",
            "recipient": landlord_name,
            "tenant": tenant_name,
            "property_address": property_address,
            "requested_refund_inr": req_refund_float,
            "payment_deadline_days": demand_days,
            "payment_deadline_date": response_due_date,
            "full_letter_text": letter_text,
            "requires_human_approval": True,
            "timestamp": int(time.time()),
        },
    }


TOOLS = {
    "stage_formal_demand_letter": {
        "definition": TOOL_STAGE_FORMAL_DEMAND,
        "handler": execute_stage_formal_demand,
    }
}


def handle_initialize(params: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "protocolVersion": MCP_PROTOCOL_VERSION,
        "capabilities": {"tools": {"listChanged": False}},
        "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        "instructions": "India-first formal tenant demand communication staging MCP server.",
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
    sys.stderr.write(f"[{SERVER_NAME}] Starting India-First Formal Notice MCP Stdio Server v{SERVER_VERSION}...\n")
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
