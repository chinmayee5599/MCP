"""TenantShield AI Agent Core — India-First Orchestrator

Multi-Tool MCP Orchestration with Strict Human-in-the-Loop Governance:
1. EXTRACT: Calls 'extract_case_details' on tenancy_law_mcp
2. LEGAL/DEADLINE CHECK: Calls 'check_india_tenancy_deadlines' on tenancy_law_mcp
3. DEDUCTION ANALYSIS: Calls 'evaluate_wear_and_tear' per item on tenancy_law_mcp
4. EVIDENCE REVIEW: Calls 'assess_evidence' on tenancy_law_mcp
5. GATING: Halts execution at AWAITING_APPROVAL with 5 transparency disclosures
6. ACTION/WRITE: Upon explicit human approval, executes 'stage_formal_demand_letter' on formal_notice_mcp
"""

from enum import Enum
from typing import Any, Dict, List, Optional, Set
from pydantic import BaseModel, Field

from app.mcp_client import tenancy_mcp_client, notice_mcp_client
from app.action_manager import action_manager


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


class AgentStatus(str, Enum):
    IDLE = "IDLE"
    ANALYZING = "ANALYZING"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    AUTHORIZED = "AUTHORIZED"
    REJECTED = "REJECTED"
    RESOLVED = "RESOLVED"
    ERROR = "ERROR"


class ProposedAction(BaseModel):
    action_id: str = Field(default="", description="Unique identifier for the action proposal")
    action_type: str = Field(..., description="Action identifier: STAGE_LEGAL_DEMAND_LETTER")
    risk_level: str = Field(default="HIGH", description="Risk level: HIGH")
    target: str = Field(..., description="Entity affected by the action")
    requested_refund_inr: float = Field(default=0.0, description="Requested refund amount in INR")
    amount_withheld_inr: float = Field(default=0.0, description="Total amount withheld in INR")
    legal_basis: str = Field(..., description="Applicable contractual/legal basis summary")
    disputed_deductions: List[str] = Field(default_factory=list, description="Disputed deduction statements")
    description: str = Field(..., description="Action summary")

    # 5 Mandatory Transparency Disclosures
    what: str = Field(default="", description="What the AI proposes to do")
    why: str = Field(default="", description="Why the AI proposes this action")
    data_involved: Dict[str, Any] = Field(default_factory=dict, description="Data parameters involved")
    consequences_if_approved: str = Field(default="", description="What will happen if approved")
    what_will_not_happen: str = Field(default="", description="What will NOT happen")

    requires_approval: bool = True
    approved: bool = False
    editable_fields: List[str] = Field(default_factory=lambda: [
        "tenant_name",
        "tenant_address",
        "landlord_name",
        "landlord_address",
        "property_address",
        "lease_dates",
        "move_out_date",
        "payment_details",
        "demand_deadline_days",
    ])
    staged_document: Optional[Dict[str, Any]] = None


class AgentResponse(BaseModel):
    user_goal: str
    status: AgentStatus
    clarification_prompt: Optional[str] = None
    decision_summaries: List[str] = Field(default_factory=list)
    tools_invoked: List[Dict[str, Any]] = Field(default_factory=list)
    extracted_case: Dict[str, Any] = Field(default_factory=dict)
    deadline_check: Dict[str, Any] = Field(default_factory=dict)
    itemized_audits: List[Dict[str, Any]] = Field(default_factory=list)
    evidence_assessment: Dict[str, Any] = Field(default_factory=dict)
    findings: Dict[str, Any] = Field(default_factory=dict)
    proposed_action: Optional[ProposedAction] = None
    error: Optional[str] = None


class TenantShieldAgent:
    """India-first intelligent agent orchestrating genuine MCP tools with safety safeguards."""

    MAX_TOOL_CALLS = 12

    def __init__(self, tenancy_client=None, notice_client=None, mcp_client=None):
        self.tenancy_client = tenancy_client or mcp_client or tenancy_mcp_client
        self.notice_client = notice_client or notice_mcp_client
        self._last_staged_action: Optional[ProposedAction] = None

    def _safe_call(self, tool_name: str, arguments: Dict[str, Any], tools_invoked: List[Dict[str, Any]], visited_calls: Set[str]) -> Optional[Dict[str, Any]]:
        """Invokes a READ/ANALYZE MCP tool with loop prevention and call-limit safeguards."""
        if len(tools_invoked) >= self.MAX_TOOL_CALLS:
            return {"isError": True, "error": "Maximum agent tool call limit reached."}

        sig = f"{tool_name}:{repr(sorted(arguments.items()))}"
        if sig in visited_calls:
            return None
        visited_calls.add(sig)

        try:
            res = self.tenancy_client.call_tool(tool_name, arguments)
            tools_invoked.append({
                "tool": tool_name,
                "server": "tenancy_law_mcp",
                "arguments": arguments,
                "isError": res.get("isError", False),
            })
            return res
        except Exception as e:
            tools_invoked.append({
                "tool": tool_name,
                "server": "tenancy_law_mcp",
                "arguments": arguments,
                "isError": True,
            })
            return {"isError": True, "error": f"MCP transport error: {str(e)}"}

    def run(self, user_goal: str, context: Optional[Dict[str, Any]] = None) -> AgentResponse:
        """Executes the complete India-first multi-tool MCP audit workflow."""
        context = context or {}
        decision_summaries: List[str] = []
        tools_invoked: List[Dict[str, Any]] = []
        itemized_audits: List[Dict[str, Any]] = []
        visited_calls: Set[str] = set()

        # 1. Input Validation
        if not user_goal or not user_goal.strip():
            return AgentResponse(
                user_goal=user_goal or "",
                status=AgentStatus.ERROR,
                decision_summaries=["Received empty dispute description. Cannot run audit."],
                error="Invalid Request: Please describe your tenancy/deposit dispute.",
            )

        # -----------------------------------------------------------------
        # STEP 1 (MCP Tool 1): extract_case_details
        # -----------------------------------------------------------------
        extract_args = {
            "case_text": user_goal,
            "state": context.get("state") or "",
            "city": context.get("city") or "",
            "pin_code": context.get("pin_code") or "",
            "move_out_date": context.get("move_out_date") or "",
        }
        extract_res = self._safe_call("extract_case_details", extract_args, tools_invoked, visited_calls)
        if not extract_res or extract_res.get("isError") or not isinstance(extract_res.get("data"), dict):
            err_msg = (extract_res or {}).get("error", "Failed to extract structured case details.")
            return AgentResponse(
                user_goal=user_goal,
                status=AgentStatus.ERROR,
                decision_summaries=[f"Could not extract tenancy details: {err_msg}"],
                tools_invoked=tools_invoked,
                error=err_msg,
            )

        case_data = extract_res["data"]

        # Merge optional numeric overrides from UI/context without inventing missing numbers
        if context.get("security_deposit_inr") is not None:
            case_data["security_deposit_inr"] = float(context["security_deposit_inr"])
        if context.get("amount_returned_inr") is not None:
            case_data["amount_returned_inr"] = float(context["amount_returned_inr"])
        if context.get("amount_withheld_inr") is not None:
            case_data["amount_withheld_inr"] = float(context["amount_withheld_inr"])

        state = case_data.get("state")
        city = case_data.get("city")
        deposit_inr = case_data.get("security_deposit_inr")
        returned_inr = case_data.get("amount_returned_inr")
        withheld_inr = case_data.get("amount_withheld_inr")
        deductions = case_data.get("deductions") or []

        # Missing location clarification
        if not state or not city:
            return AgentResponse(
                user_goal=user_goal,
                status=AgentStatus.NEEDS_CLARIFICATION,
                clarification_prompt="Which Indian state and city is the rental property located in?",
                decision_summaries=["Missing property location. Please specify the Indian state and city."],
                tools_invoked=tools_invoked,
                extracted_case=case_data,
                error="Which Indian state and city is the rental property located in?",
            )

        # Missing security deposit clarification
        if deposit_inr is None:
            return AgentResponse(
                user_goal=user_goal,
                status=AgentStatus.NEEDS_CLARIFICATION,
                clarification_prompt="What was the total security deposit amount (in INR) paid at the start of the tenancy?",
                decision_summaries=["Security deposit amount was not found. Please specify the deposit paid in ₹ (INR) before calculating disputed amounts."],
                tools_invoked=tools_invoked,
                extracted_case=case_data,
                error="Missing security deposit amount in INR.",
            )

        decision_summaries.append(
            f"Extracted case details for {city}, {state} (India): Security deposit {format_inr(deposit_inr)}, "
            f"returned {format_inr(returned_inr)}, withheld {format_inr(withheld_inr)}."
        )

        # -----------------------------------------------------------------
        # STEP 2 (MCP Tool 2): check_india_tenancy_deadlines
        # -----------------------------------------------------------------
        agreement_deadline = (context.get("rental_agreement_deadline") or "").strip()
        deadline_args = {
            "state": state,
            "city": city,
            "move_out_date": case_data.get("move_out_date") or "",
            "deposit_amount": deposit_inr,
            "amount_returned": returned_inr if returned_inr is not None else 0.0,
            "amount_withheld": withheld_inr if withheld_inr is not None else 0.0,
            "rental_agreement_deadline": agreement_deadline,
            "relevant_case_facts": user_goal[:500],
        }
        deadline_res = self._safe_call("check_india_tenancy_deadlines", deadline_args, tools_invoked, visited_calls)
        if not deadline_res or deadline_res.get("isError") or not isinstance(deadline_res.get("data"), dict):
            err_msg = (deadline_res or {}).get("error", "Unable to determine applicable legal rules.")
            return AgentResponse(
                user_goal=user_goal,
                status=AgentStatus.ERROR,
                decision_summaries=[
                    "Unable to confidently determine the applicable legal rule. Please review your rental agreement and verify the applicable local/state requirements."
                ],
                tools_invoked=tools_invoked,
                extracted_case=case_data,
                error=err_msg,
            )

        deadline_data = deadline_res["data"]
        decision_summaries.append(deadline_data.get("explanation", ""))

        # -----------------------------------------------------------------
        # STEP 3 (MCP Tool 3): evaluate_wear_and_tear per deduction
        # -----------------------------------------------------------------
        evidence_items = context.get("evidence_items") or []
        evidence_notes = (context.get("evidence_notes") or "").strip()

        # If no deduction line items parsed but money withheld, audit generic withheld deduction
        audit_targets = deductions if deductions else (
            [{"category": "Unspecified deposit deduction", "claimed_amount_inr": withheld_inr, "amount_specified": withheld_inr is not None}]
            if (withheld_inr or 0) > 0 else []
        )

        disputable_total = 0.0
        has_unitemized = False
        disputed_statements: List[str] = []

        tenancy_months = case_data.get("tenancy_months")
        age_cond = f"{int(tenancy_months)} months occupancy" if tenancy_months else "Tenancy duration not specified"

        for d in audit_targets:
            cat = d.get("category", "Deduction")
            amt = d.get("claimed_amount_inr")
            if amt is None:
                has_unitemized = True

            wear_args = {
                "item": cat,
                "deduction_amount": amt,
                "age_condition": age_cond,
                "description": user_goal[:300],
                "tenant_evidence": evidence_items,
                "property_type": case_data.get("property_type", "Residential"),
            }
            wear_res = self._safe_call("evaluate_wear_and_tear", wear_args, tools_invoked, visited_calls)
            if wear_res and not wear_res.get("isError") and isinstance(wear_res.get("data"), dict):
                w_data = wear_res["data"]
                itemized_audits.append(w_data)
                est_disp = w_data.get("estimated_disputed_amount_inr")
                if isinstance(est_disp, (int, float)) and est_disp > 0:
                    disputable_total += float(est_disp)
                    disputed_statements.append(
                        f"{cat} ({format_inr(amt)} claimed; {format_inr(est_disp)} potentially disputable): "
                        f"{w_data.get('classification')} — {w_data.get('short_assessment')}"
                    )
                else:
                    disputed_statements.append(
                        f"{cat} ({format_inr(amt)}): {w_data.get('classification')} — {w_data.get('status_label')}"
                    )
                decision_summaries.append(
                    f"Analyzed '{cat}' ({format_inr(amt)}): classified as '{w_data.get('classification')}' ({w_data.get('status_badge')})."
                )
            else:
                decision_summaries.append(f"Deduction analysis unavailable for '{cat}'; marked for manual verification.")

        # If landlord withheld money without itemizing per-item amounts, flag remaining withheld balance as disputable pending invoices
        if has_unitemized and (withheld_inr or 0) > 0 and disputable_total == 0:
            disputable_total = float(withheld_inr)
            decision_summaries.append(
                f"Withheld sum of {format_inr(withheld_inr)} lacks itemized breakup; full amount marked potentially disputable pending supporting invoices."
            )

        # -----------------------------------------------------------------
        # STEP 4 (MCP Tool 4): assess_evidence
        # -----------------------------------------------------------------
        ev_args = {
            "evidence_items": evidence_items,
            "evidence_notes": evidence_notes,
            "deduction_categories": [d.get("category", "") for d in audit_targets],
        }
        ev_res = self._safe_call("assess_evidence", ev_args, tools_invoked, visited_calls)
        evidence_data = ev_res.get("data", {}) if (ev_res and not ev_res.get("isError")) else {
            "evidence_strength": "Missing",
            "missing_recommended_evidence": ["Rental agreement", "Move-out photos", "Deduction statement"],
            "recommendations": ["Gather available agreement copies, receipts, and handover photos."],
        }

        ev_strength = evidence_data.get("evidence_strength", "Missing")
        decision_summaries.append(f"Evidence assessment completed: overall evidence strength is '{ev_strength}'.")

        # -----------------------------------------------------------------
        # STEP 5: Synthesis & Action Staging (HALT at Approval Gate)
        # -----------------------------------------------------------------
        effective_withheld = float(withheld_inr) if withheld_inr is not None else 0.0
        requested_refund = round(disputable_total, 2) if disputable_total > 0 else effective_withheld

        # Ensure requested refund does not exceed withheld deposit unless specified
        if effective_withheld > 0 and requested_refund > effective_withheld:
            requested_refund = effective_withheld

        proposed_action = None
        if requested_refund > 0:
            legal_basis_text = (
                f"Applicable basis: {deadline_data.get('applicable_basis', 'Requires verification')} "
                f"({state} residential tenancy principles; Transfer of Property Act, 1882 s.108(B)(m); "
                f"Indian Contract Act, 1872 s.73–74)."
            )

            decision_summaries.append(
                f"Recommended action: Prepare a formal demand notice for {format_inr(requested_refund)} "
                f"seeking refund of potentially disputable deductions and/or itemized vendor invoices. Human approval is required."
            )

            what_desc = (
                f"Draft and compile a formal Indian tenant demand notice requesting refund of {format_inr(requested_refund)} "
                f"(out of {format_inr(effective_withheld)} withheld) and itemized proof of deductions."
            )
            why_desc = (
                f"{deadline_data.get('explanation', '')} Additionally, {len(itemized_audits)} deduction item(s) were reviewed "
                f"under ordinary wear-and-tear and Contract Act substantiation standards."
            )
            consequences = (
                f"Generates an editable, exportable (PDF / DOCX / TXT) formal demand notice ready for your review. "
                f"Allows a {14}-day reasonable response period without prejudice to your legal remedies."
            )
            w_not_happen = (
                "TenantShield will NOT automatically send messages or emails to your landlord, will NOT file court or police complaints, "
                "and will NOT make binding legal claims on your behalf."
            )

            prop_addr_parts = [p for p in [city, state, case_data.get("pin_code"), "India"] if p]
            default_prop_addr = ", ".join(prop_addr_parts)

            ev_names = [r["item"] for r in evidence_data.get("recognized_evidence", [])]
            ev_summary_str = (
                f"Evidence Strength: {ev_strength}. Available records: {', '.join(ev_names)}."
                if ev_names
                else f"Evidence Strength: {ev_strength}. Supporting records to be attached by tenant as applicable."
            )

            action_prop = action_manager.create_proposal(
                action_type="STAGE_LEGAL_DEMAND_LETTER",
                target="Landlord / Property Owner",
                what=what_desc,
                why=why_desc,
                data_involved={
                    "country": "India",
                    "state": state,
                    "city": city,
                    "property_address": default_prop_addr,
                    "tenant_name": case_data.get("tenant_name") or "",
                    "move_out_date": case_data.get("move_out_date") or "[Move-Out Date]",
                    "security_deposit_inr": deposit_inr,
                    "amount_returned_inr": returned_inr,
                    "amount_withheld_inr": effective_withheld,
                    "requested_refund_inr": requested_refund,
                    "disputed_deductions": disputed_statements if disputed_statements else ["Disputed withholding of security deposit without verified repair invoices."],
                    "legal_basis": legal_basis_text,
                    "evidence_summary": ev_summary_str,
                    "demand_deadline_days": 14,
                },
                consequences_if_approved=consequences,
                what_will_not_happen=w_not_happen,
                risk_level="HIGH",
            )

            proposed_action = ProposedAction(
                action_id=action_prop.action_id,
                action_type="STAGE_LEGAL_DEMAND_LETTER",
                risk_level="HIGH",
                target="Landlord / Property Owner",
                requested_refund_inr=requested_refund,
                amount_withheld_inr=effective_withheld,
                legal_basis=legal_basis_text,
                disputed_deductions=action_prop.data_involved["disputed_deductions"],
                description=f"Prepare formal Indian tenant demand notice requesting {format_inr(requested_refund)} refund / itemization.",
                what=what_desc,
                why=why_desc,
                data_involved=action_prop.data_involved,
                consequences_if_approved=consequences,
                what_will_not_happen=w_not_happen,
                requires_approval=True,
                approved=False,
            )
            self._last_staged_action = proposed_action
            final_status = AgentStatus.AWAITING_APPROVAL
        else:
            decision_summaries.append("No withheld deposit or disputable deduction balance identified.")
            final_status = AgentStatus.RESOLVED

        return AgentResponse(
            user_goal=user_goal,
            status=final_status,
            decision_summaries=decision_summaries,
            tools_invoked=tools_invoked,
            extracted_case=case_data,
            deadline_check=deadline_data,
            itemized_audits=itemized_audits,
            evidence_assessment=evidence_data,
            findings={
                "country": "India",
                "state": state,
                "city": city,
                "move_out_date": case_data.get("move_out_date"),
                "security_deposit_inr": deposit_inr,
                "amount_returned_inr": returned_inr if returned_inr is not None else 0.0,
                "amount_withheld_inr": effective_withheld,
                "potentially_disputable_inr": requested_refund,
                "legal_basis": deadline_data.get("applicable_basis", "Requires verification"),
                "deadline_status": deadline_data.get("status"),
                "evidence_strength": ev_strength,
            },
            proposed_action=proposed_action,
        )

    def execute_action(
        self,
        action_type: str,
        approved: bool,
        user_overrides: Optional[Dict[str, Any]] = None,
        action_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """ACTION/WRITE EXECUTION: Safely delegated to ActionManager with idempotency."""
        act_id = action_id or (self._last_staged_action.action_id if self._last_staged_action else None)

        if not approved:
            if act_id:
                action_manager.reject_action(act_id, reason="Declined by user.")
            return {
                "success": False,
                "status": "REJECTED_BY_USER",
                "message": "Action cancelled by user. No notice finalized.",
                "approved": False,
            }

        if not act_id:
            return {
                "success": False,
                "status": "ERROR",
                "message": "No staged action available to authorize.",
                "approved": False,
            }

        result = action_manager.approve_and_execute(act_id, user_overrides=user_overrides)
        if result.get("success"):
            result["status"] = "AUTHORIZED_AND_COMPILED"
            if self._last_staged_action:
                self._last_staged_action.approved = True
                self._last_staged_action.staged_document = result.get("document")

        return result

    def reject_action(self, action_id: Optional[str] = None, reason: Optional[str] = None) -> Dict[str, Any]:
        act_id = action_id or (self._last_staged_action.action_id if self._last_staged_action else None)
        if not act_id:
            return {"success": False, "status": "ERROR", "message": "No active action found to reject."}
        return action_manager.reject_action(act_id, reason=reason)

    def cancel_action(self, action_id: Optional[str] = None) -> Dict[str, Any]:
        act_id = action_id or (self._last_staged_action.action_id if self._last_staged_action else None)
        if not act_id:
            return {"success": False, "status": "ERROR", "message": "No active action found to cancel."}
        return action_manager.cancel_action(act_id)


agent = TenantShieldAgent()
