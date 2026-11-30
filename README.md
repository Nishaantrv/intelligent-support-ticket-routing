# Intelligent Support Ticket Classification & Routing System (Multi-Agent AI)

An end-to-end **multi-agent AI support triage and routing platform** built with **LangGraph**, **FastAPI**, **ChromaDB**, **SQLAlchemy**, and **Streamlit**.

## Multi-Agent Architecture

1. **Deterministic PII Guardrail (`preprocess_pii`)** — Redacts credit cards, SSNs, API keys, bearer tokens, and passwords *before* any LLM call.
2. **Intake & Enrichment Agent** — Calls CRM (`lookup_customer_crm`) and ticket-history (`get_recent_tickets`) tools, extracts structured entities (invoice IDs, HTTP error codes, dollar amounts), and identifies customer tier/ARR.
3. **Classification & Triage Agent** — Queries active system outages (`check_active_outages`), similar historical tickets (`search_similar_tickets`), and prior human-override corrections (`search_feedback_corrections`) to classify Category, Sub-category, Priority (`P0`–`P3`), Sentiment, Churn Risk, and Confidence.
4. **Knowledge Retrieval & Auto-Resolution (RAG) Agent** — Searches ChromaDB-indexed Knowledge Base runbooks (`search_knowledge_base`), drafts grounded responses with `[KB-XXX]` citations, and marks safe, high-confidence self-service tickets for **Auto-Resolution**.
5. **Supervisor & Policy Guardrail Gate** — Enforces deterministic enterprise policies: blocks prompt-injection attempts, forces Human-in-the-Loop (HITL) review for Security/Compliance, legal/chargeback language, high-value refunds (`>= $500`), VIP P0 incidents, or low confidence (`< 0.70`).
6. **Routing & Assignment Agent** — Matches ticket requirements against live specialist skills and workloads (`get_available_agents`), handles overflow routing, calculates deterministic SLA deadlines (`calculate_sla_deadline`), and assigns secondary queues for multi-domain issues.
7. **Continuous Feedback Loop** — When a human lead overrides a ticket in the HITL review queue, the correction is persisted to SQLite and indexed in ChromaDB (`feedback_corrections`) so future triage runs learn from it.

## Quick Start

### 1. Configure Environment (Optional — works offline in `mock` mode by default)
```powershell
Copy-Item .env.example .env
# Edit .env to set LLM_PROVIDER=gemini and GOOGLE_API_KEY=... (or openai)
```

### 2. Run the FastAPI Backend
```powershell
$env:PYTHONPATH="backend"
.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
API interactive docs: `http://127.0.0.1:8000/docs`

### 3. Run the Streamlit Operations Dashboard
```powershell
.venv\Scripts\streamlit.exe run frontend\app.py
```
*(The Streamlit UI automatically connects to FastAPI if running, or runs the LangGraph engine in-process if launched standalone.)*

### 4. Run Tests & Automated Evaluation Benchmark
```powershell
.venv\Scripts\pytest.exe -v
.venv\Scripts\python.exe eval\run_eval.py
```
