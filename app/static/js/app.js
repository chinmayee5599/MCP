/**
 * TenantShield Frontend Client Application — India-First Edition
 *
 * Orchestrates and visualizes the India-first MCP workflow:
 * 1. Understanding (extract_case_details via tenancy_law_mcp stdio)
 * 2. Legal Check (check_india_tenancy_deadlines via tenancy_law_mcp stdio)
 * 3. Deduction & Evidence Analysis (evaluate_wear_and_tear + assess_evidence)
 * 4. Human Gate (Halts execution pending explicit human approval)
 * 5. Final Notice (stage_formal_demand_letter via formal_notice_mcp stdio)
 *    + Inline Edit + Copy + Export PDF / DOCX / TXT
 */

// Application State
let currentAuditResponse = null;
let currentActionId = null;
let currentActionType = "STAGE_LEGAL_DEMAND_LETTER";
let isAuditing = false;
let isAuthorizing = false;
let isEditingDoc = false;

// -----------------------------------------------------------------------------
// Indian Rupee (INR) Formatting Helper
// -----------------------------------------------------------------------------

function formatINR(amount) {
    if (amount === null || amount === undefined || isNaN(Number(amount))) {
        return "Not specified";
    }
    const num = Number(amount);
    const hasPaise = Math.abs(num - Math.round(num)) >= 0.005;
    return num.toLocaleString("en-IN", {
        style: "currency",
        currency: "INR",
        minimumFractionDigits: hasPaise ? 2 : 0,
        maximumFractionDigits: hasPaise ? 2 : 0,
    });
}

// -----------------------------------------------------------------------------
// MCP Server & Backend Health Probe
// -----------------------------------------------------------------------------

async function checkBackendAndMCPStatus() {
    const mcpStatusDot = document.getElementById('mcp-status-dot');
    const mcpStatusText = document.getElementById('mcp-status-text');

    try {
        const response = await fetch('/api/status');
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();

        if (data.mcp_active) {
            if (mcpStatusDot) mcpStatusDot.className = 'w-2.5 h-2.5 rounded-full bg-emerald-400';
            if (mcpStatusText) {
                const count = data.registered_mcp_tools ? data.registered_mcp_tools.length : 5;
                mcpStatusText.textContent = `MCP Active (2 stdio servers, ${count} tools)`;
                mcpStatusText.className = 'text-emerald-400 font-medium';
            }
        } else {
            if (mcpStatusDot) mcpStatusDot.className = 'w-2.5 h-2.5 rounded-full bg-amber-400 animate-pulse';
            if (mcpStatusText) {
                mcpStatusText.textContent = 'MCP Servers Initializing...';
                mcpStatusText.className = 'text-amber-300 font-medium';
            }
        }
    } catch (error) {
        console.error('Failed to probe MCP / backend status:', error);
        if (mcpStatusDot) mcpStatusDot.className = 'w-2.5 h-2.5 rounded-full bg-rose-500';
        if (mcpStatusText) {
            mcpStatusText.textContent = 'Backend / MCP Disconnected';
            mcpStatusText.className = 'text-rose-400 font-medium';
        }
    }
}

// Global alias for foundation test suite compatibility
function checkBackendStatus() {
    return checkBackendAndMCPStatus();
}

// -----------------------------------------------------------------------------
// Evidence Selection Counter
// -----------------------------------------------------------------------------

function getSelectedEvidence() {
    const checkboxes = document.querySelectorAll('.evidence-checkbox:checked');
    return Array.from(checkboxes).map(cb => cb.value);
}

function updateEvidenceCounter() {
    const pill = document.getElementById('evidence-count-pill');
    const selected = getSelectedEvidence();
    if (pill) {
        pill.textContent = `${selected.length} selected`;
    }
}

// -----------------------------------------------------------------------------
// Visual Stepper & Tool Log Controller
// -----------------------------------------------------------------------------

function setToolPillState(elementId, state, label) {
    const el = document.getElementById(elementId);
    if (!el) return;
    if (state === 'pending') {
        el.textContent = `○ ${label}`;
        el.className = 'px-2 py-0.5 rounded bg-slate-950 border border-slate-800 text-slate-400';
    } else if (state === 'running') {
        el.textContent = `⟳ ${label}`;
        el.className = 'px-2 py-0.5 rounded bg-amber-950/40 border border-amber-500/50 text-amber-300 animate-pulse';
    } else if (state === 'done') {
        el.textContent = `✓ ${label}`;
        el.className = 'px-2 py-0.5 rounded bg-emerald-950/40 border border-emerald-500/40 text-emerald-300';
    } else if (state === 'gated') {
        el.textContent = `⏸ ${label}`;
        el.className = 'px-2 py-0.5 rounded bg-amber-950/40 border border-amber-500/50 text-amber-300 font-semibold';
    } else if (state === 'error') {
        el.textContent = `✕ ${label}`;
        el.className = 'px-2 py-0.5 rounded bg-rose-950/40 border border-rose-500/50 text-rose-300';
    }
}

function updateStepperState(stepNumber, state, customDesc = null, customStatus = null) {
    const card = document.getElementById(`step-card-${stepNumber}`);
    if (!card) return;

    const dot = card.querySelector('.step-dot');
    const desc = card.querySelector('.step-desc');
    const status = card.querySelector('.step-status');

    if (customDesc && desc) {
        desc.textContent = customDesc;
    }

    card.className = 'p-3.5 rounded-xl border transition-all text-xs flex flex-col justify-between';

    if (state === 'pending') {
        card.classList.add('border-slate-800', 'bg-slate-950/60');
        if (dot) dot.className = 'w-2 h-2 rounded-full bg-slate-600 step-dot';
        if (status) {
            status.textContent = customStatus || 'IDLE';
            status.className = 'text-slate-500 font-semibold step-status';
        }
    } else if (state === 'active') {
        card.classList.add('border-amber-500/60', 'bg-amber-950/20', 'step-glow-amber', 'ring-1', 'ring-amber-500/40');
        if (dot) dot.className = 'w-2 h-2 rounded-full bg-amber-400 animate-ping step-dot';
        if (status) {
            status.textContent = customStatus || 'PROCESSING';
            status.className = 'text-amber-300 font-bold step-status animate-pulse';
        }
    } else if (state === 'completed') {
        card.classList.add('border-emerald-500/50', 'bg-emerald-950/20', 'step-glow-emerald');
        if (dot) dot.className = 'w-2 h-2 rounded-full bg-emerald-400 step-dot';
        if (status) {
            status.textContent = customStatus || '✓ VERIFIED';
            status.className = 'text-emerald-400 font-semibold step-status';
        }
    } else if (state === 'gated') {
        card.classList.add('border-amber-400/90', 'bg-amber-950/40', 'ring-2', 'ring-amber-400/50', 'step-glow-amber');
        if (dot) dot.className = 'w-2.5 h-2.5 rounded-full bg-amber-400 animate-pulse step-dot';
        if (status) {
            status.textContent = customStatus || '🔒 AWAITING APPROVAL';
            status.className = 'text-amber-300 font-bold step-status';
        }
    } else if (state === 'authorized') {
        card.classList.add('border-emerald-500/60', 'bg-emerald-950/30', 'step-glow-emerald');
        if (dot) dot.className = 'w-2 h-2 rounded-full bg-emerald-400 step-dot';
        if (status) {
            status.textContent = customStatus || '🔓 AUTHORIZED';
            status.className = 'text-emerald-300 font-bold step-status';
        }
    } else if (state === 'rejected') {
        card.classList.add('border-rose-800/80', 'bg-rose-950/20');
        if (dot) dot.className = 'w-2 h-2 rounded-full bg-rose-400 step-dot';
        if (status) {
            status.textContent = customStatus || 'DECLINED';
            status.className = 'text-rose-400 font-semibold step-status';
        }
    }
}

function resetStepper() {
    const badge = document.getElementById('pipeline-status-badge');
    if (badge) {
        badge.textContent = 'idle';
        badge.className = 'text-[11px] font-mono text-slate-500 lowercase';
    }
    for (let i = 1; i <= 5; i++) {
        updateStepperState(i, 'pending');
    }
    setToolPillState('tool-pill-extract', 'pending', 'extract_case_details');
    setToolPillState('tool-pill-deadlines', 'pending', 'check_india_tenancy_deadlines');
    setToolPillState('tool-pill-wear', 'pending', 'evaluate_wear_and_tear');
    setToolPillState('tool-pill-evidence', 'pending', 'assess_evidence');
    setToolPillState('tool-pill-notice', 'pending', 'stage_formal_demand_letter');
}

function resetSafetyBanner() {
    const lockIcon = document.getElementById('safety-lock-icon');
    const lockTitle = document.getElementById('safety-lock-title');
    const lockSubtitle = document.getElementById('safety-lock-subtitle');
    const lockDesc = document.getElementById('safety-lock-desc');

    if (lockIcon) lockIcon.textContent = '🔒';
    if (lockTitle) lockTitle.textContent = 'ACTION LOCKED';
    if (lockSubtitle) lockSubtitle.textContent = 'Gated by ActionManager';
    if (lockDesc) lockDesc.textContent = 'Draft prepared. Human authorization required before generating the final demand notice.';
}

// -----------------------------------------------------------------------------
// India Demo Case Presets Loader
// -----------------------------------------------------------------------------

function loadPreset(presetKey) {
    const stateSelect = document.getElementById('state-select');
    const cityInput = document.getElementById('city-input');
    const pinInput = document.getElementById('pin-input');
    const moveOutInput = document.getElementById('move-out-input');
    const agreementInput = document.getElementById('agreement-deadline-input');
    const disputeInput = document.getElementById('dispute-input');
    const evidenceNotes = document.getElementById('evidence-notes');

    // Override inputs
    const tenantName = document.getElementById('override-tenant-name');
    const tenantAddress = document.getElementById('override-tenant-address');
    const landlordName = document.getElementById('override-landlord-name');
    const landlordAddress = document.getElementById('override-landlord-address');
    const propAddress = document.getElementById('override-property-address');
    const leaseDates = document.getElementById('override-lease-dates');
    const paymentDetails = document.getElementById('override-payment-details');
    const demandDays = document.getElementById('override-demand-days');

    // Reset evidence checkboxes
    document.querySelectorAll('.evidence-checkbox').forEach(cb => { cb.checked = false; });

    if (presetKey === 'bengaluru') {
        if (stateSelect) stateSelect.value = "Karnataka";
        if (cityInput) cityInput.value = "Bengaluru";
        if (pinInput) pinInput.value = "560038";
        if (moveOutInput) moveOutInput.value = "01-11-2026";
        if (agreementInput) agreementInput.value = "";
        if (disputeInput) {
            disputeInput.value = "My name is Ananya Sharma. I lived in my Bengaluru apartment for 2 years and moved out on 1 November 2026. I paid ₹80,000 as security deposit. My landlord returned ₹55,000 and deducted ₹25,000: Painting — ₹10,000, Cleaning — ₹5,000, Cupboard damage — ₹10,000. I believe the painting and cleaning are normal wear and tear.";
        }
        if (evidenceNotes) evidenceNotes.value = "NEFT deposit payment record and WhatsApp key handover message dated 01-11-2026.";

        // Select realistic partial evidence so system highlights evidence gaps honestly
        ["Rental agreement", "Bank transaction", "Landlord messages", "Deduction statement"].forEach(val => {
            const cb = document.querySelector(`.evidence-checkbox[value="${val}"]`);
            if (cb) cb.checked = true;
        });

        if (tenantName) tenantName.value = "Ananya Sharma";
        if (tenantAddress) tenantAddress.value = "[Tenant Current Correspondence Address, Bengaluru]";
        if (landlordName) landlordName.value = "[Landlord / Owner Name]";
        if (landlordAddress) landlordAddress.value = "[Landlord Address / Email]";
        if (propAddress) propAddress.value = "Flat [No.], Indiranagar, Bengaluru, Karnataka 560038";
        if (leaseDates) leaseDates.value = "01-11-2024 to 01-11-2026";
        if (paymentDetails) paymentDetails.value = "";
        if (demandDays) demandDays.value = 14;

    } else if (presetKey === 'mumbai') {
        if (stateSelect) stateSelect.value = "Maharashtra";
        if (cityInput) cityInput.value = "Mumbai";
        if (pinInput) pinInput.value = "400050";
        if (moveOutInput) moveOutInput.value = "15-10-2026";
        if (agreementInput) agreementInput.value = "15 days";
        if (disputeInput) {
            disputeInput.value = "My name is Rohan Kulkarni. I vacated my flat in Mumbai on 15 October 2026 under a registered Leave and License agreement stating deposit refund within 15 days. I paid ₹1,20,000 security deposit. The licensor returned ₹1,01,500 after 28 days and deducted ₹18,500: Painting — ₹12,500 and Cleaning — ₹6,000.";
        }
        if (evidenceNotes) evidenceNotes.value = "Registered Leave & License agreement clause 6 specifies 15-day refund upon handover; move-out photos available.";

        ["Rental agreement", "Bank transaction", "Move-out photos", "Handover records"].forEach(val => {
            const cb = document.querySelector(`.evidence-checkbox[value="${val}"]`);
            if (cb) cb.checked = true;
        });

        if (tenantName) tenantName.value = "Rohan Kulkarni";
        if (tenantAddress) tenantAddress.value = "[Tenant Correspondence Address, Mumbai]";
        if (landlordName) landlordName.value = "[Licensor / Owner Name]";
        if (landlordAddress) landlordAddress.value = "[Licensor Address / Email]";
        if (propAddress) propAddress.value = "Flat [No.], Bandra West, Mumbai, Maharashtra 400050";
        if (leaseDates) leaseDates.value = "15-11-2025 to 15-10-2026";
        if (paymentDetails) paymentDetails.value = "";
        if (demandDays) demandDays.value = 14;
    }

    updateEvidenceCounter();

    // Hide previous output sections cleanly
    ['input-error-msg', 'clarification-banner', 'findings-section', 'result-document-section', 'rejected-banner'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.classList.add('hidden');
    });

    resetStepper();
    resetSafetyBanner();
}

// -----------------------------------------------------------------------------
// Audit Execution
// -----------------------------------------------------------------------------

async function runLegalAudit() {
    if (isAuditing) return;

    const disputeInput = document.getElementById('dispute-input');
    const stateSelect = document.getElementById('state-select');
    const cityInput = document.getElementById('city-input');
    const pinInput = document.getElementById('pin-input');
    const moveOutInput = document.getElementById('move-out-input');
    const agreementInput = document.getElementById('agreement-deadline-input');
    const evidenceNotes = document.getElementById('evidence-notes');

    const runBtn = document.getElementById('run-audit-btn');
    const btnText = document.getElementById('audit-btn-text');
    const spinner = document.getElementById('audit-spinner');
    const badge = document.getElementById('pipeline-status-badge');
    const inputErrorMsg = document.getElementById('input-error-msg');
    const clarificationBanner = document.getElementById('clarification-banner');

    if (inputErrorMsg) inputErrorMsg.classList.add('hidden');
    if (clarificationBanner) clarificationBanner.classList.add('hidden');

    const userGoal = disputeInput ? disputeInput.value.trim() : "";
    if (!userGoal) {
        if (inputErrorMsg) {
            inputErrorMsg.textContent = "Please describe your tenancy deposit dispute in plain English or load one of the Indian demo cases above.";
            inputErrorMsg.classList.remove('hidden');
        }
        if (disputeInput) {
            disputeInput.focus();
            disputeInput.classList.add('border-rose-500', 'ring-1', 'ring-rose-500');
            setTimeout(() => disputeInput.classList.remove('border-rose-500', 'ring-1', 'ring-rose-500'), 2500);
        }
        return;
    }

    isAuditing = true;
    if (runBtn) runBtn.disabled = true;
    if (btnText) btnText.textContent = 'Auditing via MCP...';
    if (spinner) spinner.classList.remove('hidden');

    ['findings-section', 'result-document-section', 'rejected-banner'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.classList.add('hidden');
    });
    resetSafetyBanner();

    if (badge) {
        badge.textContent = 'running india mcp pipeline';
        badge.className = 'text-[11px] font-mono text-amber-400 lowercase animate-pulse';
    }
    updateStepperState(1, 'active', 'Extracting tenancy details & INR sums...', 'PROCESSING');
    setToolPillState('tool-pill-extract', 'running', 'extract_case_details');
    updateStepperState(2, 'pending');
    updateStepperState(3, 'pending');
    updateStepperState(4, 'pending');
    updateStepperState(5, 'pending');

    try {
        setTimeout(() => {
            if (isAuditing) {
                updateStepperState(2, 'active', 'Checking Indian tenancy & contract rules...', 'PROCESSING');
                setToolPillState('tool-pill-deadlines', 'running', 'check_india_tenancy_deadlines');
            }
        }, 250);
        setTimeout(() => {
            if (isAuditing) {
                updateStepperState(3, 'active', 'Evaluating deductions & evidence strength...', 'PROCESSING');
                setToolPillState('tool-pill-wear', 'running', 'evaluate_wear_and_tear');
                setToolPillState('tool-pill-evidence', 'running', 'assess_evidence');
            }
        }, 500);

        const response = await fetch('/api/agent/audit', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                user_goal: userGoal,
                context: {
                    state: stateSelect ? stateSelect.value : "",
                    city: cityInput ? cityInput.value.trim() : "",
                    pin_code: pinInput ? pinInput.value.trim() : "",
                    move_out_date: moveOutInput ? moveOutInput.value.trim() : "",
                    rental_agreement_deadline: agreementInput ? agreementInput.value.trim() : "",
                    evidence_items: getSelectedEvidence(),
                    evidence_notes: evidenceNotes ? evidenceNotes.value.trim() : "",
                }
            }),
        });

        if (!response.ok) {
            throw new Error(`Server returned HTTP ${response.status}`);
        }

        const data = await response.json();
        currentAuditResponse = data;

        if (data.status === "NEEDS_CLARIFICATION") {
            updateStepperState(1, 'completed', 'Partial extraction completed', '✓ PARSED');
            setToolPillState('tool-pill-extract', 'done', 'extract_case_details');
            updateStepperState(2, 'rejected', data.clarification_prompt || 'Missing required details', 'NEEDS INFO');
            if (badge) {
                badge.textContent = 'clarification needed';
                badge.className = 'text-[11px] font-mono text-amber-400 lowercase';
            }
            const clarText = document.getElementById('clarification-text');
            if (clarText) clarText.textContent = data.clarification_prompt || data.error;
            if (clarificationBanner) clarificationBanner.classList.remove('hidden');
            return;
        }

        if (data.status === "ERROR") {
            throw new Error(data.error || "Unable to complete audit.");
        }

        renderAuditResults(data);

    } catch (err) {
        console.error('Audit failed:', err);
        if (inputErrorMsg) {
            inputErrorMsg.textContent = `Audit Issue: ${err.message}`;
            inputErrorMsg.classList.remove('hidden');
        }
        if (badge) {
            badge.textContent = 'error in pipeline';
            badge.className = 'text-[11px] font-mono text-rose-400 lowercase';
        }
    } finally {
        isAuditing = false;
        if (runBtn) runBtn.disabled = false;
        if (btnText) btnText.textContent = 'Run MCP Legal Audit';
        if (spinner) spinner.classList.add('hidden');
    }
}

// -----------------------------------------------------------------------------
// Render Audit Results & Populate India Deduction Dashboard
// -----------------------------------------------------------------------------

function renderAuditResults(data) {
    const findingsSection = document.getElementById('findings-section');
    const badge = document.getElementById('pipeline-status-badge');

    const extracted = data.extracted_case || {};
    const deadline = data.deadline_check || {};
    const itemized = data.itemized_audits || [];
    const evidence = data.evidence_assessment || {};
    const findings = data.findings || {};
    const summaries = data.decision_summaries || [];
    const proposed = data.proposed_action;

    // 1. Update Stepper & Live MCP Tool Activity Bar
    updateStepperState(1, 'completed', `${extracted.city || ''}, ${extracted.state || 'India'} parsed`, '✓ EXTRACTED');
    updateStepperState(2, 'completed', `Basis: ${deadline.applicable_basis || 'Checked'}`, '✓ CHECKED');
    updateStepperState(3, 'completed', `${itemized.length} item(s) + Evidence (${evidence.evidence_strength || 'Reviewed'})`, '✓ ANALYZED');

    setToolPillState('tool-pill-extract', 'done', 'extract_case_details');
    setToolPillState('tool-pill-deadlines', 'done', 'check_india_tenancy_deadlines');
    setToolPillState('tool-pill-wear', 'done', 'evaluate_wear_and_tear');
    setToolPillState('tool-pill-evidence', 'done', 'assess_evidence');

    if (proposed && proposed.requires_approval) {
        updateStepperState(4, 'gated', 'Draft prepared — Human approval required', '🔒 AWAITING APPROVAL');
        updateStepperState(5, 'pending', 'stage_formal_demand_letter (Gated)', 'IDLE');
        setToolPillState('tool-pill-notice', 'gated', 'stage_formal_demand_letter (Awaiting approval)');
        if (badge) {
            badge.textContent = 'awaiting human approval';
            badge.className = 'text-[11px] font-mono text-amber-400 lowercase font-semibold';
        }
        resetSafetyBanner();
    } else {
        updateStepperState(4, 'completed', 'No action proposed', '✓ COMPLETE');
        updateStepperState(5, 'completed', 'Complete', '✓ COMPLETE');
        if (badge) {
            badge.textContent = 'audit completed';
            badge.className = 'text-[11px] font-mono text-emerald-400 lowercase';
        }
    }

    // 2. Populate 4 INR KPI Cards (Indian grouping)
    const depositEl = document.getElementById('kpi-deposit');
    const returnedEl = document.getElementById('kpi-returned');
    const withheldEl = document.getElementById('kpi-withheld');
    const disputableEl = document.getElementById('kpi-disputable');

    if (depositEl) depositEl.textContent = formatINR(findings.security_deposit_inr);
    if (returnedEl) returnedEl.textContent = formatINR(findings.amount_returned_inr);
    if (withheldEl) withheldEl.textContent = formatINR(findings.amount_withheld_inr);
    if (disputableEl) disputableEl.textContent = formatINR(findings.potentially_disputable_inr);

    // 3. Populate Extracted Case Facts Card
    const factState = document.getElementById('fact-state');
    const factCity = document.getElementById('fact-city');
    const factMoveout = document.getElementById('fact-moveout');
    const factEvidence = document.getElementById('fact-evidence');
    const evStrengthBadge = document.getElementById('evidence-strength-badge');

    const strength = evidence.evidence_strength || findings.evidence_strength || 'Missing';
    if (factState) factState.textContent = extracted.state || findings.state || '—';
    if (factCity) factCity.textContent = extracted.city || findings.city || '—';
    if (factMoveout) factMoveout.textContent = extracted.move_out_date || 'Not specified';
    if (factEvidence) factEvidence.textContent = strength;
    if (evStrengthBadge) evStrengthBadge.textContent = `Evidence Strength: ${strength}`;

    // 4. Legal & Deadline Basis Card
    const basisBadge = document.getElementById('legal-basis-badge');
    const confBadge = document.getElementById('legal-confidence-badge');
    const expText = document.getElementById('deadline-explanation-text');
    const fwList = document.getElementById('legal-frameworks-list');

    const basisLabel = deadline.applicable_basis || 'Requires verification';
    if (basisBadge) {
        basisBadge.textContent = `Legal basis: ${basisLabel}`;
        if (basisLabel === 'Contractual' || basisLabel === 'Statutory') {
            basisBadge.className = 'text-[10px] font-mono font-bold px-2.5 py-0.5 rounded-full bg-emerald-500/10 text-emerald-300 border border-emerald-500/30';
        } else {
            basisBadge.className = 'text-[10px] font-mono font-bold px-2.5 py-0.5 rounded-full bg-amber-500/10 text-amber-300 border border-amber-500/30';
        }
    }
    if (confBadge) confBadge.textContent = `Confidence: ${deadline.confidence || 'low'}`;
    if (expText) expText.textContent = deadline.explanation || "No single nationwide statutory deadline could be confidently established from the available information. The rental agreement and applicable local/state rules should be reviewed.";

    if (fwList) {
        fwList.innerHTML = '';
        (deadline.legal_frameworks || []).slice(0, 4).forEach(fw => {
            const card = document.createElement('div');
            card.className = 'p-2.5 rounded-xl bg-slate-950/70 border border-slate-800 text-[11px] space-y-0.5';
            card.innerHTML = `
                <div class="flex items-center justify-between gap-1">
                    <span class="font-semibold text-slate-200 truncate">${escapeHtml(fw.name)}</span>
                    <span class="text-[9px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-teal-300 shrink-0">${escapeHtml(fw.basis_type)}</span>
                </div>
                <p class="text-[10px] text-slate-400 font-mono truncate">${escapeHtml(fw.section || '')}</p>
            `;
            fwList.appendChild(card);
        });
    }

    // 5. Populate Deduction Audit Table
    const auditTableBody = document.getElementById('audit-table-body');
    if (auditTableBody) {
        auditTableBody.innerHTML = '';
        if (itemized.length === 0) {
            const tr = document.createElement('tr');
            tr.innerHTML = `<td colspan="5" class="py-3 text-slate-400 italic">No specific itemized deductions parsed. Review withheld amount with landlord.</td>`;
            auditTableBody.appendChild(tr);
        } else {
            itemized.forEach(row => {
                const tr = document.createElement('tr');
                tr.className = 'hover:bg-slate-800/40 transition-colors';
                const claimedStr = row.claimed_amount_inr !== null && row.claimed_amount_inr !== undefined
                    ? formatINR(row.claimed_amount_inr)
                    : 'Not itemized';
                const badgeText = row.status_badge || 'Review';
                const isReview = badgeText.toLowerCase() === 'review';

                tr.innerHTML = `
                    <td class="py-3 font-medium text-slate-200 font-sans">${escapeHtml(row.item)}</td>
                    <td class="py-3 text-slate-200 font-semibold">${claimedStr}</td>
                    <td class="py-3 text-slate-300 font-sans">${escapeHtml(row.short_assessment || row.classification)}</td>
                    <td class="py-3 text-[11px] text-teal-300 font-sans">${escapeHtml(row.legal_basis || 'Requires verification')}</td>
                    <td class="py-3">
                        <span class="px-2 py-0.5 rounded-full text-[10px] font-sans font-semibold ${isReview ? 'bg-emerald-500/10 text-emerald-300 border border-emerald-500/30' : 'bg-amber-500/10 text-amber-300 border border-amber-500/30'}">
                            ${escapeHtml(badgeText)}
                        </span>
                    </td>
                `;
                auditTableBody.appendChild(tr);
            });
        }
    }

    // 6. Populate Decision Summaries & Evidence Gaps
    const summariesList = document.getElementById('decision-summaries-list');
    if (summariesList) {
        summariesList.innerHTML = '';
        summaries.forEach(s => {
            if (!s) return;
            const li = document.createElement('li');
            li.textContent = s;
            summariesList.appendChild(li);
        });
    }

    const gapsList = document.getElementById('evidence-gaps-list');
    if (gapsList) {
        gapsList.innerHTML = '';
        const recs = evidence.recommendations || [];
        const missing = evidence.missing_recommended_evidence || [];
        if (missing.length > 0) {
            const li = document.createElement('li');
            li.textContent = `Missing recommended proof: ${missing.join(', ')}.`;
            gapsList.appendChild(li);
        }
        recs.forEach(r => {
            const li = document.createElement('li');
            li.textContent = r;
            gapsList.appendChild(li);
        });
    }

    // 7. Populate Approval Card Disclosures & Pre-fill Overrides if Blank
    const approvalCard = document.getElementById('approval-card');
    if (proposed && proposed.requires_approval) {
        currentActionId = proposed.action_id;
        currentActionType = proposed.action_type || "STAGE_LEGAL_DEMAND_LETTER";

        const discWhat = document.getElementById('disclosure-what');
        const discWhy = document.getElementById('disclosure-why');
        const discConsequences = document.getElementById('disclosure-consequences');
        const discNotHappen = document.getElementById('disclosure-not-happen');

        if (discWhat) discWhat.textContent = proposed.what;
        if (discWhy) discWhy.textContent = proposed.why;
        if (discConsequences) discConsequences.textContent = proposed.consequences_if_approved;
        if (discNotHappen) discNotHappen.textContent = proposed.what_will_not_happen;

        // Pre-populate blank property address or tenant name from extracted facts (never overwrite user edits)
        const propInput = document.getElementById('override-property-address');
        if (propInput && !propInput.value.trim() && proposed.data_involved?.property_address) {
            propInput.value = proposed.data_involved.property_address;
        }
        const tInput = document.getElementById('override-tenant-name');
        if (tInput && !tInput.value.trim() && proposed.data_involved?.tenant_name) {
            tInput.value = proposed.data_involved.tenant_name;
        }

        if (approvalCard) approvalCard.classList.remove('hidden');
    } else {
        if (approvalCard) approvalCard.classList.add('hidden');
    }

    if (findingsSection) {
        findingsSection.classList.remove('hidden');
        findingsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
}

// -----------------------------------------------------------------------------
// AI Decision Trace Drawer
// -----------------------------------------------------------------------------

function populateDecisionTrace(data) {
    const traceContent = document.getElementById('trace-content');
    if (!traceContent) return;

    if (!data) {
        traceContent.innerHTML = `<div class="p-5 rounded-xl bg-slate-950 border border-slate-800 text-slate-400 text-center">No active audit trace yet. Run an audit first.</div>`;
        return;
    }

    const extracted = data.extracted_case || {};
    const deadline = data.deadline_check || {};
    const itemized = data.itemized_audits || [];
    const evidence = data.evidence_assessment || {};
    const findings = data.findings || {};

    traceContent.innerHTML = `
        <div class="relative pl-6 space-y-4">
            <div class="trace-timeline-line"></div>

            <div class="relative">
                <span class="absolute -left-6 top-1.5 w-3 h-3 rounded-full bg-emerald-400 ring-4 ring-slate-900"></span>
                <div class="p-3.5 rounded-xl bg-slate-950/80 border border-emerald-900/40">
                    <div class="flex items-center justify-between text-[11px] mb-1">
                        <span class="font-bold text-emerald-400">MCP TOOL 1 — extract_case_details</span>
                        <span class="text-[10px] px-1.5 py-0.5 rounded bg-emerald-950 text-emerald-400 border border-emerald-800/40">tenancy_law_mcp</span>
                    </div>
                    <p class="text-[11px] text-slate-300">Location: ${escapeHtml(extracted.city || '—')}, ${escapeHtml(extracted.state || '—')} (India)</p>
                    <p class="text-[10px] text-slate-400 mt-1">Deposit: ${formatINR(findings.security_deposit_inr)} • Returned: ${formatINR(findings.amount_returned_inr)} • Withheld: ${formatINR(findings.amount_withheld_inr)}</p>
                </div>
            </div>

            <div class="relative">
                <span class="absolute -left-6 top-1.5 w-3 h-3 rounded-full bg-emerald-400 ring-4 ring-slate-900"></span>
                <div class="p-3.5 rounded-xl bg-slate-950/80 border border-emerald-900/40">
                    <div class="flex items-center justify-between text-[11px] mb-1">
                        <span class="font-bold text-emerald-400">MCP TOOL 2 — check_india_tenancy_deadlines</span>
                        <span class="text-[10px] px-1.5 py-0.5 rounded bg-emerald-950 text-emerald-400 border border-emerald-800/40">tenancy_law_mcp</span>
                    </div>
                    <p class="text-[11px] text-slate-200">Basis: ${escapeHtml(deadline.applicable_basis || 'Requires verification')} (Confidence: ${escapeHtml(deadline.confidence || 'low')})</p>
                    <p class="text-[10px] text-slate-400 mt-1">${escapeHtml(deadline.explanation || '')}</p>
                </div>
            </div>

            <div class="relative">
                <span class="absolute -left-6 top-1.5 w-3 h-3 rounded-full bg-teal-400 ring-4 ring-slate-900"></span>
                <div class="p-3.5 rounded-xl bg-slate-950/80 border border-teal-900/40">
                    <div class="flex items-center justify-between text-[11px] mb-1">
                        <span class="font-bold text-teal-400">MCP TOOL 3 — evaluate_wear_and_tear</span>
                        <span class="text-[10px] px-1.5 py-0.5 rounded bg-teal-950 text-teal-400 border border-teal-800/40">tenancy_law_mcp</span>
                    </div>
                    <p class="text-[11px] text-slate-200">✓ Audited ${itemized.length} deduction item(s) using Indian wear-and-tear &amp; invoice criteria.</p>
                </div>
            </div>

            <div class="relative">
                <span class="absolute -left-6 top-1.5 w-3 h-3 rounded-full bg-teal-400 ring-4 ring-slate-900"></span>
                <div class="p-3.5 rounded-xl bg-slate-950/80 border border-teal-900/40">
                    <div class="flex items-center justify-between text-[11px] mb-1">
                        <span class="font-bold text-teal-400">MCP TOOL 4 — assess_evidence</span>
                        <span class="text-[10px] px-1.5 py-0.5 rounded bg-teal-950 text-teal-400 border border-teal-800/40">tenancy_law_mcp</span>
                    </div>
                    <p class="text-[11px] text-slate-200">Evidence Strength: ${escapeHtml(evidence.evidence_strength || 'Missing')}</p>
                </div>
            </div>

            <div class="relative">
                <span class="absolute -left-6 top-1.5 w-3 h-3 rounded-full bg-amber-400 ring-4 ring-slate-900"></span>
                <div class="p-3.5 rounded-xl bg-amber-950/30 border border-amber-500/40">
                    <div class="flex items-center justify-between text-[11px] mb-1">
                        <span class="font-bold text-amber-300">HUMAN APPROVAL GATE</span>
                        <span class="text-[10px] px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/40">SAFETY</span>
                    </div>
                    <p class="text-[11px] text-amber-200/90">Potentially Disputable: ${formatINR(findings.potentially_disputable_inr)}. 🔒 Human authorization strictly required before executing stage_formal_demand_letter.</p>
                </div>
            </div>
        </div>
    `;
}

function openTraceDrawer() {
    const container = document.getElementById('trace-drawer-container');
    if (!container) return;
    populateDecisionTrace(currentAuditResponse);
    container.classList.remove('hidden');
    requestAnimationFrame(() => container.classList.add('open'));
}

function closeTraceDrawer() {
    const container = document.getElementById('trace-drawer-container');
    if (!container) return;
    container.classList.remove('open');
    setTimeout(() => container.classList.add('hidden'), 280);
}

// -----------------------------------------------------------------------------
// Human-in-the-Loop Action Approval Execution
// -----------------------------------------------------------------------------

async function approveAction() {
    if (isAuthorizing) return;

    if (!currentActionId && currentAuditResponse && currentAuditResponse.proposed_action) {
        currentActionId = currentAuditResponse.proposed_action.action_id;
    }

    const approveBtn = document.getElementById('approve-action-btn');
    const badge = document.getElementById('pipeline-status-badge');
    const approvalCard = document.getElementById('approval-card');
    const resultDocSection = document.getElementById('result-document-section');
    const formalLetterPre = document.getElementById('formal-letter-pre');
    const formalLetterEditor = document.getElementById('formal-letter-editor');
    const actionErrorMsg = document.getElementById('action-error-msg');
    if (actionErrorMsg) actionErrorMsg.classList.add('hidden');

    const lockIcon = document.getElementById('safety-lock-icon');
    const lockTitle = document.getElementById('safety-lock-title');
    const lockSubtitle = document.getElementById('safety-lock-subtitle');
    const lockDesc = document.getElementById('safety-lock-desc');

    // Collect Indian overrides
    const overrides = {
        tenant_name: (document.getElementById('override-tenant-name')?.value || '').trim(),
        tenant_address: (document.getElementById('override-tenant-address')?.value || '').trim(),
        landlord_name: (document.getElementById('override-landlord-name')?.value || '').trim(),
        landlord_address: (document.getElementById('override-landlord-address')?.value || '').trim(),
        property_address: (document.getElementById('override-property-address')?.value || '').trim(),
        lease_dates: (document.getElementById('override-lease-dates')?.value || '').trim(),
        payment_details: (document.getElementById('override-payment-details')?.value || '').trim(),
        demand_deadline_days: parseInt(document.getElementById('override-demand-days')?.value, 10) || 14,
    };

    isAuthorizing = true;
    if (approveBtn) {
        approveBtn.disabled = true;
        approveBtn.innerHTML = `<span>Authorizing MCP Tool...</span>`;
    }

    if (lockIcon) lockIcon.textContent = '🔓';
    if (lockTitle) lockTitle.textContent = 'USER AUTHORIZED';
    if (lockSubtitle) lockSubtitle.textContent = 'MCP Write Tool Unlocked';
    if (lockDesc) lockDesc.textContent = 'Calling stage_formal_demand_letter on formal_notice_mcp over stdio...';

    updateStepperState(4, 'authorized', 'Approval received', '🔓 AUTHORIZED');
    updateStepperState(5, 'active', 'Compiling formal Indian notice...', 'PROCESSING');
    setToolPillState('tool-pill-notice', 'running', 'stage_formal_demand_letter');

    if (badge) {
        badge.textContent = 'generating formal notice via formal_notice_mcp';
        badge.className = 'text-[11px] font-mono text-emerald-400 lowercase animate-pulse';
    }

    try {
        const response = await fetch('/api/agent/approve-action', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                action_id: currentActionId,
                action_type: currentActionType,
                approved: true,
                user_overrides: overrides,
            }),
        });

        const result = await response.json();

        if (result.success || result.status === 'AUTHORIZED_AND_COMPILED' || result.status === 'SUCCESS') {
            updateStepperState(5, 'completed', 'Final demand notice generated', '✓ COMPLETE');
            setToolPillState('tool-pill-notice', 'done', 'stage_formal_demand_letter');

            if (badge) {
                badge.textContent = 'action complete (notice ready)';
                badge.className = 'text-[11px] font-mono text-emerald-400 lowercase font-bold';
            }

            if (lockIcon) lockIcon.textContent = '✓';
            if (lockTitle) lockTitle.textContent = 'ACTION COMPLETE';
            if (lockSubtitle) lockSubtitle.textContent = 'Notice Staged';
            if (lockDesc) lockDesc.textContent = 'Demand notice generated for your review and export.';

            const doc = result.document || {};
            const letterText = doc.full_letter_text || (doc.result && doc.result.full_letter_text) || JSON.stringify(doc, null, 2);

            if (formalLetterPre) formalLetterPre.textContent = letterText;
            if (formalLetterEditor) formalLetterEditor.value = letterText;

            // Reset edit mode to preview
            isEditingDoc = false;
            if (formalLetterPre) formalLetterPre.classList.remove('hidden');
            if (formalLetterEditor) formalLetterEditor.classList.add('hidden');

            if (approvalCard) approvalCard.classList.add('hidden');
            if (resultDocSection) {
                resultDocSection.classList.remove('hidden');
                resultDocSection.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
            }
        } else {
            throw new Error(result.error || result.message || 'Execution failed on notice server.');
        }

    } catch (err) {
        console.error('Action execution failed:', err);
        if (actionErrorMsg) {
            actionErrorMsg.textContent = `Action Execution Issue: ${err.message}`;
            actionErrorMsg.classList.remove('hidden');
        }
        updateStepperState(5, 'rejected', `Error: ${err.message}`);
        setToolPillState('tool-pill-notice', 'error', 'stage_formal_demand_letter');
    } finally {
        isAuthorizing = false;
        if (approveBtn) {
            approveBtn.disabled = false;
            approveBtn.innerHTML = '<span>Approve &amp; Generate</span>';
        }
    }
}

// -----------------------------------------------------------------------------
// Human-in-the-Loop Action Rejection
// -----------------------------------------------------------------------------

async function rejectAction() {
    if (!currentActionId && currentAuditResponse && currentAuditResponse.proposed_action) {
        currentActionId = currentAuditResponse.proposed_action.action_id;
    }

    const badge = document.getElementById('pipeline-status-badge');
    const approvalCard = document.getElementById('approval-card');
    const rejectedBanner = document.getElementById('rejected-banner');

    try {
        await fetch('/api/agent/reject-action', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                action_id: currentActionId,
                action_type: currentActionType,
                approved: false,
                reason: "Declined by user."
            }),
        });

        updateStepperState(4, 'rejected', 'Declined by user', 'DECLINED');
        updateStepperState(5, 'pending', 'Halted (Zero side-effects)', 'HALTED');
        setToolPillState('tool-pill-notice', 'pending', 'stage_formal_demand_letter (Declined)');

        if (badge) {
            badge.textContent = 'action declined by user';
            badge.className = 'text-[11px] font-mono text-slate-400 lowercase';
        }

        if (approvalCard) approvalCard.classList.add('hidden');
        if (rejectedBanner) {
            rejectedBanner.classList.remove('hidden');
            rejectedBanner.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }

    } catch (err) {
        console.error('Rejection failed:', err);
    }
}

// -----------------------------------------------------------------------------
// Document Preview / Edit / Copy / PDF / DOCX / TXT Export
// -----------------------------------------------------------------------------

function getCurrentNoticeText() {
    const pre = document.getElementById('formal-letter-pre');
    const editor = document.getElementById('formal-letter-editor');
    if (isEditingDoc && editor) {
        return editor.value;
    }
    return pre ? pre.textContent : "";
}

function toggleEditNotice() {
    const pre = document.getElementById('formal-letter-pre');
    const editor = document.getElementById('formal-letter-editor');
    const toggleBtn = document.getElementById('toggle-edit-doc-btn');

    if (!pre || !editor) return;

    isEditingDoc = !isEditingDoc;
    if (isEditingDoc) {
        editor.value = pre.textContent;
        pre.classList.add('hidden');
        editor.classList.remove('hidden');
        editor.focus();
        if (toggleBtn) toggleBtn.textContent = '✓ Save & Preview';
    } else {
        pre.textContent = editor.value;
        editor.classList.add('hidden');
        pre.classList.remove('hidden');
        if (toggleBtn) toggleBtn.textContent = '✏️ Edit Notice';
    }
}

function copyFormalNotice() {
    const copyBtnText = document.getElementById('copy-btn-text');
    const textToCopy = getCurrentNoticeText();
    if (!textToCopy) return;

    navigator.clipboard.writeText(textToCopy).then(() => {
        if (copyBtnText) copyBtnText.textContent = '✓ Copied!';
        setTimeout(() => {
            if (copyBtnText) copyBtnText.textContent = 'Copy';
        }, 2500);
    }).catch(err => console.error('Clipboard copy failed:', err));
}

function downloadFormalNoticeTxt() {
    const textToDownload = getCurrentNoticeText();
    if (!textToDownload) return;
    const blob = new Blob([textToDownload], { type: 'text/plain;charset=utf-8' });
    triggerBlobDownload(blob, `TenantShield_Demand_Notice_${new Date().toISOString().slice(0, 10)}.txt`);
}

async function exportNoticeBinary(format) {
    const noticeText = getCurrentNoticeText();
    if (!noticeText.trim()) return;

    const endpoint = format === 'pdf' ? '/api/agent/export-pdf' : '/api/agent/export-docx';
    const ext = format === 'pdf' ? 'pdf' : 'docx';

    try {
        const res = await fetch(endpoint, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                notice_text: noticeText,
                filename_prefix: `TenantShield_Demand_Notice_${new Date().toISOString().slice(0, 10)}`,
            }),
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const blob = await res.blob();
        triggerBlobDownload(blob, `TenantShield_Demand_Notice_${new Date().toISOString().slice(0, 10)}.${ext}`);
    } catch (err) {
        console.error(`Failed to export ${ext}:`, err);
    }
}

function triggerBlobDownload(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

function escapeHtml(str) {
    if (!str) return '';
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}

// -----------------------------------------------------------------------------
// DOM Initialization & Event Bindings
// -----------------------------------------------------------------------------

document.addEventListener('DOMContentLoaded', () => {
    checkBackendAndMCPStatus();
    updateEvidenceCounter();

    // Evidence counter listeners
    document.querySelectorAll('.evidence-checkbox').forEach(cb => {
        cb.addEventListener('change', updateEvidenceCounter);
    });

    // India Demo Presets
    const presetBlr = document.getElementById('preset-bengaluru-btn');
    if (presetBlr) presetBlr.addEventListener('click', () => loadPreset('bengaluru'));

    const presetMum = document.getElementById('preset-mumbai-btn');
    if (presetMum) presetMum.addEventListener('click', () => loadPreset('mumbai'));

    // Audit Button
    const runAuditBtn = document.getElementById('run-audit-btn');
    if (runAuditBtn) runAuditBtn.addEventListener('click', runLegalAudit);

    // Edit Details toggle button on approval card
    const editDetailsBtn = document.getElementById('edit-details-btn');
    if (editDetailsBtn) {
        editDetailsBtn.addEventListener('click', () => {
            const details = document.getElementById('notice-overrides-details');
            if (details) {
                details.open = true;
                details.scrollIntoView({ behavior: 'smooth', block: 'center' });
            }
        });
    }

    // Approval & Rejection Buttons
    const approveBtn = document.getElementById('approve-action-btn');
    if (approveBtn) approveBtn.addEventListener('click', approveAction);

    const rejectBtn = document.getElementById('reject-action-btn');
    if (rejectBtn) rejectBtn.addEventListener('click', rejectAction);

    // Document Preview / Edit / Export Buttons
    const toggleEditBtn = document.getElementById('toggle-edit-doc-btn');
    if (toggleEditBtn) toggleEditBtn.addEventListener('click', toggleEditNotice);

    const copyBtn = document.getElementById('copy-doc-btn');
    if (copyBtn) copyBtn.addEventListener('click', copyFormalNotice);

    const pdfBtn = document.getElementById('download-pdf-btn');
    if (pdfBtn) pdfBtn.addEventListener('click', () => exportNoticeBinary('pdf'));

    const docxBtn = document.getElementById('download-docx-btn');
    if (docxBtn) docxBtn.addEventListener('click', () => exportNoticeBinary('docx'));

    const txtBtn = document.getElementById('download-doc-btn');
    if (txtBtn) txtBtn.addEventListener('click', downloadFormalNoticeTxt);

    // AI Decision Trace Drawer
    const openTraceBtn = document.getElementById('open-trace-btn');
    if (openTraceBtn) openTraceBtn.addEventListener('click', openTraceDrawer);

    const closeTraceBtn = document.getElementById('close-trace-btn');
    if (closeTraceBtn) closeTraceBtn.addEventListener('click', closeTraceDrawer);

    const drawerContainer = document.getElementById('trace-drawer-container');
    if (drawerContainer) {
        drawerContainer.addEventListener('click', (e) => {
            if (e.target === drawerContainer) closeTraceDrawer();
        });
    }

    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') closeTraceDrawer();
    });
});
