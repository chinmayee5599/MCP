# TenantShield — India-First Security Deposit & Lease Rights Defender

> **Autonomous Residential Security Deposit Auditor & Formal Notice Assistant for Indian Tenants**  
> *Make MCP Matter — Less Magic, More Utility*

TenantShield empowers residential tenants across India to audit security-deposit deductions in **INR (₹)** against applicable Indian tenancy and contract law frameworks, agreement terms, and handover evidence via **Model Context Protocol (MCP)** tools over private `stdio` pipes — strictly enforcing human-in-the-loop approval before generating formal demand notices.

---

## Key Features (India-First)

- **Location-First Indian Framework:** Supports Indian States/UTs (Karnataka, Maharashtra, Delhi, Tamil Nadu, Telangana, Kerala, Andhra Pradesh, Gujarat, Rajasthan, West Bengal, Uttar Pradesh, Haryana) and cities without inventing any single nationwide statutory deadline.
- **INR (₹) Financial Analysis:** Native Indian Rupee grouping (`₹80,000`, `₹1,20,000`, `₹18,500`) across Deposit, Returned, Withheld, and Potentially Disputable KPI cards.
- **Evidence-Aware Evaluation:** Evaluates 12 types of tenant evidence (`Rental agreement`, `Bank transaction`, `Move-in photos`, `Move-out photos`, `Repair invoices`, `Landlord messages`, etc.) to calculate evidence strength (`Strong` / `Moderate` / `Weak` / `Missing`).
- **Transparent Legal Basis Classification:** Distinguishes between **Statutory**, **Contractual**, **General guidance**, and **Requires verification** (e.g., Transfer of Property Act, 1882 s.108(B)(m); Indian Contract Act, 1872 s.73–74; State frameworks).
- **Strict Human-in-the-Loop Gate:** Halts execution before `stage_formal_demand_letter` until the user explicitly reviews, edits details, and clicks **Approve & Generate**. Never sends messages or initiates legal proceedings automatically.
- **Review, Edit & Export:** Generated Indian formal demand notices can be edited inline, copied, or downloaded as **PDF**, **DOCX**, or **TXT**.

---

## MCP Architecture (2 Stdio Servers, 5 Tools)

- `mcp_servers/tenancy_law_server.py` (`tenancy_law_mcp` — READ / ANALYZE):
  1. `extract_case_details` — Extracts state, city, move-out date, INR sums, and deductions.
  2. `check_india_tenancy_deadlines` — Checks contractual deadlines and state/central frameworks without fabricating uniform statutory timelines.
  3. `evaluate_wear_and_tear` — Evaluates ordinary wear vs. potentially chargeable damage with evidence requirements.
  4. `assess_evidence` — Scores tenant evidence strength and recommends missing documentation.
- `mcp_servers/notice_server.py` (`formal_notice_mcp` — WRITE / ACTION, Human-Gated):
  5. `stage_formal_demand_letter` — Compiles a formal Indian demand communication using INR and verified legal/contractual bases.

---

## Quickstart (Windows PowerShell)

```powershell
# 1. Navigate to project directory
cd "C:\Users\Chinmayee RS\Downloads\tenantshield"

# 2. Launch the application
python run.py
```

Open in browser:
- **Web Dashboard:** [http://127.0.0.1:8000](http://127.0.0.1:8000)
- **API Status:** [http://127.0.0.1:8000/api/status](http://127.0.0.1:8000/api/status)
- **OpenAPI Docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

---

## Verification Tests

```powershell
python test_foundation.py
python test_india_mvp.py
```
