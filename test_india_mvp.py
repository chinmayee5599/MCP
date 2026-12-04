"""TenantShield India-First Comprehensive End-to-End Verification Suite

Verifies:
1. MCP Tool Discovery over stdio (extract_case_details, check_india_tenancy_deadlines,
   evaluate_wear_and_tear, assess_evidence, stage_formal_demand_letter)
2. Bengaluru Sample Case (Ananya Sharma: ₹80,000 deposit, ₹55,000 returned, ₹25,000 withheld)
   - Accurate INR extraction & Indian number grouping
   - Honest non-fabrication of nationwide statutory deadlines
   - Non-dogmatic wear-and-tear & evidence evaluation (does not claim all ₹25,000 is illegal)
3. Mumbai Contractual Case (Rohan Kulkarni: ₹1,20,000 deposit, 15-day contractual deadline)
4. Missing information handling (missing location, missing deposit, unitemized deductions)
5. Human Approval Gate, Security Gate, Duplicate Execution Protection, Rejection
6. Final Indian Demand Notice + PDF & DOCX export verification
7. Zero US/California/USD leakage in live output & UI
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.config import settings
from app.mcp_client import tenancy_mcp_client, notice_mcp_client, MCPRegistry
from app.main import (
    index,
    health_check,
    system_status,
    list_mcp_tools,
    execute_mcp_tool,
    run_agent_audit,
    approve_agent_action,
    reject_agent_action,
    export_notice_pdf,
    export_notice_docx,
    AgentAuditRequest,
    HumanApprovalRequest,
    MCPToolExecutionRequest,
    DocumentExportRequest,
)
from app.agent import AgentStatus, format_inr


def run_tests():
    print("=" * 70)
    print(" TENANTSHIELD (INDIA-FIRST) - END-TO-END VERIFICATION SUITE")
    print("=" * 70)

    passed = 0
    total = 8

    # ---------------------------------------------------------------------
    # Test 1: INR Formatting & UI India-First Verification
    # ---------------------------------------------------------------------
    print("\n--- Test 1: Indian Number Grouping & India-First UI Markup ---")
    assert format_inr(80000) == "₹80,000"
    assert format_inr(120000) == "₹1,20,000"
    assert format_inr(1000000) == "₹10,00,000"
    assert format_inr(18500) == "₹18,500"

    html = Path(index().path).read_text(encoding="utf-8")
    assert "India" in html and "INR" in html
    assert "Bengaluru" in html
    assert "preset-bengaluru-btn" in html
    assert "preset-mumbai-btn" in html
    assert "Small Claims Court" not in html
    assert "California Civil Code" not in html
    assert "download-pdf-btn" in html and "download-docx-btn" in html
    assert "does not constitute legal advice or create an advocate-client relationship" in html
    print("  [✓] INR grouping, India UI elements, PDF/DOCX export controls, and disclaimer verified.")
    passed += 1

    # ---------------------------------------------------------------------
    # Test 2: MCP Tool Discovery Over Stdio
    # ---------------------------------------------------------------------
    print("\n--- Test 2: Stdio MCP Tool Discovery ---")
    status = system_status()
    assert status["mcp_active"] is True
    assert status["region"] == "India"
    assert status["currency"] == "INR"
    tools = status["registered_mcp_tools"]
    for expected in [
        "extract_case_details",
        "check_india_tenancy_deadlines",
        "evaluate_wear_and_tear",
        "assess_evidence",
        "stage_formal_demand_letter",
    ]:
        assert expected in tools, f"Missing expected MCP tool: {expected}"
    print(f"  [✓] Active MCP stdio tools discovered: {tools}")
    passed += 1

    # ---------------------------------------------------------------------
    # Test 3: Bengaluru Demo Case (Ananya Sharma — Exact Workflow)
    # ---------------------------------------------------------------------
    print("\n--- Test 3: Bengaluru Demo Case (Ananya Sharma — ₹80,000 Deposit) ---")
    blr_text = (
        "My name is Ananya Sharma. I lived in my Bengaluru apartment for 2 years and moved out on 1 November 2026. "
        "I paid ₹80,000 as security deposit. My landlord returned ₹55,000 and deducted ₹25,000: "
        "Painting — ₹10,000, Cleaning — ₹5,000, Cupboard damage — ₹10,000. "
        "I believe the painting and cleaning are normal wear and tear."
    )
    blr_res = run_agent_audit(AgentAuditRequest(
        user_goal=blr_text,
        context={
            "state": "Karnataka",
            "city": "Bengaluru",
            "pin_code": "560038",
            "move_out_date": "01-11-2026",
            "evidence_items": ["Rental agreement", "Bank transaction", "Landlord messages", "Deduction statement"],
        },
    ))

    assert blr_res.status == AgentStatus.AWAITING_APPROVAL
    assert blr_res.extracted_case["country"] == "India"
    assert blr_res.extracted_case["state"] == "Karnataka"
    assert blr_res.extracted_case["city"] == "Bengaluru"
    assert blr_res.findings["security_deposit_inr"] == 80000.0
    assert blr_res.findings["amount_returned_inr"] == 55000.0
    assert blr_res.findings["amount_withheld_inr"] == 25000.0
    assert blr_res.findings["potentially_disputable_inr"] == 18000.0

    # Verify non-fabrication of nationwide statutory deadline
    assert blr_res.deadline_check["status"] == "no_clear_statutory_deadline_found"
    assert "No single nationwide statutory deadline could be confidently established" in blr_res.deadline_check["explanation"]

    # Verify non-dogmatic assessment (Cupboard requires evidence, does not blindly label everything illegal)
    assert len(blr_res.itemized_audits) == 3
    cupboard_audit = [a for a in blr_res.itemized_audits if "cupboard" in a["item"].lower()][0]
    assert cupboard_audit["classification"] == "Potentially chargeable damage"
    assert cupboard_audit["status_badge"] == "Evidence needed"
    assert blr_res.evidence_assessment["evidence_strength"] in ("Moderate", "Strong")
    print("  [✓] Bengaluru case extracted ₹80k/₹55k/₹25k/₹18k, verified honest deadlines, and assessed cupboard evidence.")
    passed += 1

    # ---------------------------------------------------------------------
    # Test 4: Mumbai Contractual Case (Leave & License with 15-day Clause)
    # ---------------------------------------------------------------------
    print("\n--- Test 4: Mumbai Leave & License Case (Contractual Deadline) ---")
    mum_text = (
        "My name is Rohan Kulkarni. I vacated my flat in Mumbai on 15 October 2026. "
        "I paid ₹1,20,000 security deposit. The licensor returned ₹1,01,500 and deducted ₹18,500: "
        "Painting — ₹12,500 and Cleaning — ₹6,000."
    )
    mum_res = run_agent_audit(AgentAuditRequest(
        user_goal=mum_text,
        context={
            "state": "Maharashtra",
            "city": "Mumbai",
            "rental_agreement_deadline": "15 days",
            "evidence_items": ["Rental agreement", "Bank transaction", "Move-out photos", "Handover records"],
        },
    ))
    assert mum_res.status == AgentStatus.AWAITING_APPROVAL
    assert mum_res.deadline_check["status"] == "review_required"
    assert mum_res.deadline_check["applicable_basis"] == "Contractual"
    assert mum_res.deadline_check["deadline_found"] is True
    assert mum_res.findings["security_deposit_inr"] == 120000.0
    assert mum_res.findings["amount_withheld_inr"] == 18500.0
    print("  [✓] Mumbai contractual case recognized 15-day Leave & License clause and ₹1,20,000 deposit.")
    passed += 1

    # ---------------------------------------------------------------------
    # Test 5: Missing Location, Missing Deposit, Unitemized Deductions
    # ---------------------------------------------------------------------
    print("\n--- Test 5: Incomplete Data & Non-Hallucination Safeguards ---")
    no_loc = run_agent_audit(AgentAuditRequest(
        user_goal="I paid ₹50,000 security deposit and my landlord deducted ₹10,000 for painting."
    ))
    assert no_loc.status == AgentStatus.NEEDS_CLARIFICATION
    assert "Which Indian state and city is the rental property located in?" in no_loc.clarification_prompt

    no_dep = run_agent_audit(AgentAuditRequest(
        user_goal="I lived in Chennai, Tamil Nadu and my landlord deducted ₹8,000 for cleaning."
    ))
    assert no_dep.status == AgentStatus.NEEDS_CLARIFICATION

    unitemized = run_agent_audit(AgentAuditRequest(
        user_goal=(
            "I moved out of my Bengaluru apartment on 1 November 2026. I paid ₹80,000 as security deposit. "
            "My landlord returned ₹55,000 and deducted ₹25,000 for painting, cleaning and a damaged cupboard."
        ),
        context={"state": "Karnataka", "city": "Bengaluru"},
    ))
    assert len(unitemized.extracted_case["deductions"]) == 3
    # Crucially, amounts should NOT be invented for unitemized items!
    assert all(d["claimed_amount_inr"] is None for d in unitemized.extracted_case["deductions"])
    print("  [✓] Missing location, missing deposit, and unitemized deduction non-hallucination verified.")
    passed += 1

    # ---------------------------------------------------------------------
    # Test 6: Security Gate & Rejection Flow
    # ---------------------------------------------------------------------
    print("\n--- Test 6: Security Gate & Safe Rejection Flow ---")
    blocked = execute_mcp_tool(MCPToolExecutionRequest(
        tool_name="stage_formal_demand_letter",
        arguments={"requested_refund_inr": 18000, "disputed_deductions": ["Painting"], "legal_basis": "Contractual"},
    ))
    assert blocked.isError is True
    assert "Security Gate" in blocked.error

    rej = reject_agent_action(HumanApprovalRequest(
        action_id=mum_res.proposed_action.action_id,
        reason="User decided to discuss amicably first",
    ))
    assert rej["success"] is True and rej["status"] == "REJECTED"
    print("  [✓] Direct write execution blocked; rejection completed with zero side-effects.")
    passed += 1

    # ---------------------------------------------------------------------
    # Test 7: Human Approval -> Indian Demand Notice Generation & No Double-Click
    # ---------------------------------------------------------------------
    print("\n--- Test 7: Human Approval -> Indian Demand Notice + Double-Click Lock ---")
    act_id = blr_res.proposed_action.action_id
    app_res = approve_agent_action(HumanApprovalRequest(
        action_id=act_id,
        action_type="STAGE_LEGAL_DEMAND_LETTER",
        approved=True,
        user_overrides={
            "tenant_name": "Ananya Sharma",
            "tenant_address": "Apt 4B, Indiranagar, Bengaluru 560038",
            "landlord_name": "Rajesh Nair",
            "landlord_address": "12 MG Road, Bengaluru 560001",
            "property_address": "Flat 302, Greenview Apartments, Bengaluru, Karnataka 560038",
            "lease_dates": "01-11-2024 to 01-11-2026",
            "demand_deadline_days": 14,
        },
    ))
    assert app_res["success"] is True
    letter = app_res["document"]["full_letter_text"]
    assert "FORMAL DEMAND FOR REFUND OF SECURITY DEPOSIT" in letter
    assert "₹80,000" in letter
    assert "₹55,000" in letter
    assert "₹25,000" in letter
    assert "₹18,000" in letter
    assert "without prejudice" in letter.lower()
    assert "Transfer of Property Act, 1882" in letter
    assert "California" not in letter
    assert "Small Claims Court" not in letter
    assert "$" not in letter

    # Second click must be blocked
    dup_res = approve_agent_action(HumanApprovalRequest(action_id=act_id, approved=True))
    assert dup_res["success"] is False
    assert dup_res["status"] == "INVALID_STATE"
    print("  [✓] Approved Indian demand notice generated cleanly and protected against duplicate execution.")
    passed += 1

    # ---------------------------------------------------------------------
    # Test 8: PDF & DOCX Notice Binary Export Verification
    # ---------------------------------------------------------------------
    print("\n--- Test 8: PDF & DOCX Demand Notice Export ---")
    pdf_resp = export_notice_pdf(DocumentExportRequest(notice_text=letter))
    assert pdf_resp.media_type == "application/pdf"
    assert pdf_resp.body.startswith(b"%PDF-")

    docx_resp = export_notice_docx(DocumentExportRequest(notice_text=letter))
    assert "wordprocessingml" in docx_resp.media_type
    assert docx_resp.body.startswith(b"PK")
    print(f"  [✓] Exported valid PDF ({len(pdf_resp.body)} bytes) and DOCX ({len(docx_resp.body)} bytes).")
    passed += 1

    print("\n" + "=" * 70)
    print(f" ALL {passed}/{total} INDIA-FIRST E2E VERIFICATION TESTS PASSED!")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(run_tests())
