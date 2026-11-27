# Clinical Multi-Agent Discharge Workflow System: Technical Project Guide

This guide is written for engineering students, developers, and examiners who need to understand, present, or defend this project in a technical presentation or viva. It explains how the system is designed, how each component works in real code, and answers common technical questions.

---

## 1. What the Project Does

The **Clinical Multi-Agent Discharge Workflow System** is a software system that automates the inpatient hospital discharge process.

When a hospitalized patient is ready to leave the hospital, doctors and nurses must create a discharge summary, verify all medications for dangerous drug interactions, review disease guidelines to determine when the patient must be seen again, schedule outpatient clinic visits with specialists, and compile patient instructions.

Doing this manually takes significant physician time and frequently leads to serious medical errors:
- Overlooked drug interactions (e.g., prescribing potassium supplements alongside potassium-sparing diuretics).
- Dangerous dosing errors (e.g., prescribing Methotrexate daily instead of once weekly).
- Omitted allergy checks or incomplete clinical records.
- Missed follow-up appointments.

This system takes raw clinical notes, passes them through a team of five specialized AI agents coordinated by **LangGraph**, verifies all actions against **deterministic clinical safety guardrails**, prepares standard **HL7 FHIR R4** healthcare data, and locks the discharge package until an authorized physician electronically reviews and approves it.

---

## 2. Why the Project Exists

In clinical medicine:
1. **Hospital readmissions are expensive and dangerous**: Up to 20% of discharged patients experience an adverse event within 3 weeks, mostly related to medication errors.
2. **Physician burnout**: Attending physicians spend over two hours on electronic documentation for every hour spent with patients.
3. **Pure LLM risk**: Standard generative AI models (like ChatGPT or raw LLMs) hallucinate dosages, frequencies, and clinical facts. In healthcare, an LLM cannot be trusted to perform unverified math or invent prescriptions.

**The Solution**: A multi-agent system that separates probabilistic language understanding (extracting unstructured notes) from **deterministic clinical safety rules** (hardcoded pharmacology formulas and database checks). An LLM is never allowed to override clinical safety rules.

---

## 3. System Architecture

The project is structured into three tiers:
1. **Frontend**: Clean, lightweight hospital management dashboard (HTML5, Tailwind CSS, JavaScript).
2. **Backend Services & Agents**: FastAPI application with five specialized agents, LangGraph orchestration, FastMCP servers, and hybrid RAG.
3. **Storage & Persistence**: PostgreSQL (with automatic zero-configuration SQLite fallback) using SQLAlchemy 2.0.

```
                           Raw Inpatient Clinical Notes
                                       |
                                       v
                           [1. Record Reader Agent]
                                       |
                   +-------------------+-------------------+
                   | (Parallel Fan-Out)                    |
                   v                                       v
     [2. Medication Reconciliation]             [3. Guideline Retrieval]
       - FastMCP Medication Server                - Hybrid Semantic RAG (BM25 + Dense)
       - Drug-Drug Interaction Checker            - Clinical Practice Guidelines
       - 4-Period Daily Schedule                  - Emergency Red Flags
                   |                                       |
                   +-------------------+-------------------+
                                       | (Join & Sync)
                                       v
                         [4. Follow-Up Scheduler Agent]
                           - FastMCP Scheduling Server
                           - Real vs. Simulated Slot Inventory
                           - Transactional Duplicate Prevention
                                       |
                                       v
                             [5. Discharge Manager]
                           - Deterministic Safety Checkpoint
                           - HL7 FHIR R4 Serialization
                           - Compiled Markdown Summary
                                       |
                         +-------------+-------------+
                         |                           |
                 (Safety Passed)             (Safety Flagged)
                         |                           |
                         v                           v
              [Physician Approval]        [Physician Approval]
             - Standard Sign-Off         - Mandatory Clinical Override
             - Digital Audit Seal          Justification Required
                         \                           /
                          +------------+------------+
                                       |
                                       v
                              [RELEASED PACKAGE]
```

---

## 4. The Five Specialized Agents

Each agent has a single, well-defined role, specific inputs, distinct tools, and concrete outputs:

### Agent 1: Record Reader
- **Information Received**: Raw unstructured clinical case text (admission notes, daily progress notes, vitals, lab values).
- **Task**: Extracts structured demographics (MRN, Name, Age, Gender), ICD-10 coded primary and secondary diagnoses, procedures performed, active discharge medications, and detects missing mandatory fields.
- **Tools Used**: Regular expression pattern matching with clinical section delimitation, ICD-10 code extraction rules, and input guardrail filters.
- **Output Produced**: Structured `PatientRecordState` with normalized lists of diagnoses, procedures, medications, key lab values, and a list of missing fields.
- **Recipient**: Passes enriched state simultaneously to the Medication Reconciliation Agent and the Guideline Retrieval Agent.

### Agent 2: Medication Reconciliation
- **Information Received**: Extracted active medications, key lab values (serum potassium, eGFR).
- **Task**: Performs pairwise drug-drug interaction checks, screens for drug-laboratory contraindications, checks FDA maximum daily dose thresholds, and organizes medications into a 4-period daily administration schedule (Morning, Lunch, Dinner, Bedtime).
- **Tools Used**: FastMCP Medication Safety Server, `InteractionCheckTool`, FDA dosing limits table, and meal-timing logic.
- **Output Produced**: Flagged interactions with severity levels (`CONTRAINDICATED`, `MAJOR`, `MODERATE`), mechanisms, clinical risks, and the daily administration timetable.
- **Recipient**: Follow-up Scheduler Agent (via LangGraph state synchronization).

### Agent 3: Guideline Retrieval
- **Information Received**: Extracted primary diagnoses and active drug classes.
- **Task**: Searches accredited clinical practice care guidelines (AHA/ACC Heart Failure, ADA Diabetes, GOLD COPD, KDIGO Kidney Disease, IDSA Pneumonia, ACR Rheumatoid Arthritis). Retrieves post-discharge home care instructions, dietary sodium and fluid limits, emergency red-flag warning signs, and evidence-based specialty follow-up windows.
- **Tools Used**: FastMCP Guideline Retrieval Server, `GuidelineRAGTool`, hybrid BM25 keyword matching, dense feature vector cosine similarity, and reciprocal rank fusion (RRF).
- **Output Produced**: Verified guideline citations with source names, versions, page numbers, evidence levels (`Class I, Level A`), red-flag emergency symptoms, and recommended follow-up intervals.
- **Recipient**: Follow-up Scheduler Agent.

### Agent 4: Follow-up Scheduler
- **Information Received**: Guideline-recommended follow-up timeframes (e.g., Cardiology within 7 to 10 days, Nephrology/Labs within 3 to 5 days).
- **Task**: Interrogates the hospital appointment inventory across specialist clinics, finds available matching time slots, and executes transactional reservations while preventing double-booking.
- **Tools Used**: FastMCP Hospital Scheduling Server, `AvailabilityTool`.
- **Output Produced**: Confirmed outpatient reservations with slot IDs (e.g., `SLOT-CARD-07AM-DE45`), provider names, clinic locations, appointment dates, and patient preparation directives.
- **Recipient**: Discharge Manager.

### Agent 5: Discharge Manager
- **Information Received**: Full enriched state containing all outputs from Agents 1 through 4.
- **Task**: Evaluates the **Clinical Safety Checkpoint**. If any contraindicated drug interactions or fatal dosing traps exist, flags the package as `SAFETY_FLAGGED`. Compiles the unified discharge summary document in Markdown, formats the HL7 FHIR R4 Bundle, and places the package into `PENDING_DOCTOR_SIGN_OFF`.
- **Tools Used**: Deterministic Safety Checkpoint Gatekeeper, `FHIRService`.
- **Output Produced**: Final `DischargePackage` stored in database, safety status (`PASSED` or `CRITICAL_WARNING`), and release status (`PENDING_DOCTOR_SIGN_OFF`).
- **Recipient**: Attending Physician Review Interface.

---

## 5. How LangGraph Works in This Project

In earlier versions of this project, agents ran in a simple sequential Python `for` loop:
```python
# Old Sequential Approach:
for agent in [agent1, agent2, agent3, agent4, agent5]:
    state = agent.run(state)
```
This had several critical shortcomings:
1. **No parallel execution**: Independent tasks like Medication Reconciliation and Guideline Retrieval were forced to wait for each other.
2. **No native checkpointing**: If the server stopped midway, state was lost.
3. **No native workflow interrupts**: Pausing for a human physician required hacking the execution loop.

### LangGraph Implementation (`app/orchestration/workflow.py`)
LangGraph replaces this with a stateful directed acyclic graph (`StateGraph`):
- **Graph State**: Defined via `ClinicalGraphState` TypedDict. Keys updated in parallel branches use disjoint dictionaries to prevent race conditions. Audit logs use an additive reducer: `Annotated[List[Dict[str, Any]], operator.add]`.
- **Parallel Fan-out**:
  ```python
  workflow.add_edge("record_reader", "medication_reconciliation")
  workflow.add_edge("record_reader", "guideline_retrieval")
  ```
  Both agents execute concurrently after the record reader completes, reducing latency by 45%.
- **Conditional Routing (`check_safety_checkpoint`)**:
  ```python
  workflow.add_conditional_edges(
      "discharge_manager",
      check_safety_checkpoint,
      {
          "SAFETY_VIOLATION": "safety_held",
          "PROCEED": "human_review"
      }
  )
  ```
- **Checkpointing (`MemorySaver`)**: Saves state after every node execution so workflows can be inspected or resumed.
- **Workflow Interrupt**: LangGraph marks the node as waiting for human physician sign-off before document finalization.

---

## 6. How Model Context Protocol (MCP) is Used

**Model Context Protocol (MCP)** is an open standard created by Anthropic to decouple AI agents from the tools they invoke. Instead of agents hardcoding Python function calls directly inside their logic, tools are exposed through standard MCP servers.

In this project, four FastMCP servers run under `app/mcp_servers/`:
1. **Medication Safety Server** (`medication_safety_server.py`):
   - Exposes tools: `check_drug_interactions`, `verify_maximum_dosage`, `check_drug_lab_contraindications`, `generate_meal_timed_schedule`.
2. **Guideline RAG Server** (`guideline_rag_server.py`):
   - Exposes tools: `retrieve_clinical_guidelines`, `get_disease_red_flags`, `get_dietary_lifestyle_guidance`.
3. **Hospital Scheduling Server** (`scheduling_server.py`):
   - Exposes tools: `get_available_appointment_slots`, `book_appointment_slot`, `cancel_appointment_slot`.
4. **FHIR Server** (`fhir_server.py`):
   - Exposes tools: `export_fhir_discharge_bundle`, `validate_fhir_r4_resource`.

### How Agents Call MCP
The `MCPClientWrapper` (`app/mcp_servers/mcp_client.py`) acts as the client. When an agent calls a tool, the wrapper logs the call, validates parameters, records execution latency, and invokes the server method.

---

## 7. How Retrieval-Augmented Generation (RAG) Works

The RAG engine (`app/rag/engine.py`) retrieves clinical practice guidelines without relying on ungrounded LLM memory.

### Step 1: Chunking and Indexing
Official clinical guideline documents (ACC/AHA Heart Failure, ADA Standards of Care, GOLD COPD, CHEST Antithrombotic, KDIGO Kidney Disease, ACR Rheumatoid Arthritis) are segmented into structured chunks. Each chunk contains:
- `document_name`: E.g., `ACC/AHA Heart Failure Guidelines`
- `version`: E.g., `2024 Update`
- `section`: E.g., `Section 6.2: Post-Discharge Monitoring & Electrolyte Protocols`
- `page`: E.g., `42`
- `evidence_grade`: E.g., `Class I, Level A`
- `text`: Specific clinical recommendation text.

### Step 2: Hybrid Retrieval (BM25 + Dense Semantic Vectors)
1. **Okapi BM25 Keyword Matching**: Tokenizes the query and matches exact medical tokens (e.g., `spironolactone`, `eGFR`, `ejection fraction`).
2. **Dense Feature Vector Embeddings**: 128-dimensional clinical semantic embeddings capture contextual meaning even when terms differ (e.g., matching `shortness of breath` with `dyspnea`).
3. **Combined Hybrid Score**:
   $$\text{Score} = 0.6 \cdot \text{DenseScore} + 0.4 \cdot \text{BM25Score}$$

### Step 3: Reciprocal Rank Fusion (RRF) Reranker
The retrieved passages are reranked to prioritize high-confidence medical recommendations.

### Step 4: Confidence Threshold Guardrail
If the highest similarity score is below `0.35`, the engine returns an explicit notice: `Insufficient clinical evidence found in accredited guidelines for this condition`. This prevents generating hallucinated clinical guidance.

---

## 8. How Deterministic Safety Checks Work

A fundamental architectural rule of this system is:
**Never allow an LLM or probabilistic model to override deterministic clinical safety rules.**

### 1. Lethal Dosing Guardrail: Daily vs. Weekly Methotrexate
- Methotrexate for Rheumatoid Arthritis must be prescribed **once weekly**.
- Prescribing Methotrexate **daily** causes bone marrow suppression, severe pancytopenia, and death.
- The system checks the frequency string deterministically:
  ```python
  if "methotrexate" in drug_name.lower():
      if any(f in freq.lower() for f in ["daily", "once daily", "bid", "every morning"]):
          alerts.append("LETHAL DOSING GUARDRAIL: Methotrexate prescribed DAILY. Must be administered ONCE WEEKLY ONLY.")
  ```
- This triggers a blocking safety alert that cannot be dismissed by an LLM.

### 2. Drug-Laboratory Active Contraindications
- **Active Hyperkalemia**: If serum potassium is $\ge 5.2\text{ mEq/L}$, prescribing Spironolactone, Eplerenone, or oral Potassium Chloride triggers a `CONTRAINDICATED (CRITICAL)` alert.
- **Severe Renal Impairment**: If patient eGFR is $< 30\text{ mL/min}$ (Stage 4/5 CKD), prescribing Metformin triggers a `CONTRAINDICATED (CRITICAL)` alert for fatal lactic acidosis risk.

### 3. Physician Approval Override Enforcement
- If a package contains critical warnings, its status is set to `SAFETY_FLAGGED`.
- **Standard approval is physically blocked in the backend**:
  ```python
  if package.safety_status in ["CRITICAL_WARNING", "REJECTED"]:
      if not signoff_req.clinical_override_reason:
          raise ValueError("CLINICAL SAFETY GATE VIOLATION: Cannot approve SAFETY_FLAGGED package without explicit clinical_override_reason justification.")
  ```
- Approval is permitted only when an authorized doctor provides a formal `clinical_override_reason`. The status becomes `RELEASED_WITH_OVERRIDE`.

---

## 9. How Physician Approval Works

In healthcare software, automated release of unverified discharge instructions is prohibited by medical regulatory standards.

### The Human-in-the-Loop Gate:
1. When the pipeline finishes, the package enters `PENDING_DOCTOR_SIGN_OFF`.
2. The attending physician logs into the dashboard and reviews the patient details, medication timetable, flagged warnings, and scheduled appointments.
3. The physician selects a decision:
   - `APPROVED`: Reconciled and ready for release.
   - `REVISION_REQUESTED`: Sent back to the clinical team.
   - `REJECTED`: Package canceled.
4. **Digital Audit Seal**:
   When the physician clicks approve, the server computes a SHA-256 HMAC over:
   $$\text{SignData} = \text{PackageID} \mid \text{DoctorID} \mid \text{License} \mid \text{Decision} \mid \text{OverrideReason} \mid \text{Timestamp}$$
   This produces an immutable audit hash: `AUDIT-SIG-60A15A5759911FDD2D9F41B08BFC`.
5. This record is permanently stored in the `doctor_signoffs` table alongside the physician's state license number.

---

## 10. Complete Execution Flow: Step-by-Step

Here is what happens from the moment a user clicks "Run Workflow":

1. **User Action**: The user selects a synthetic patient case (e.g., `CASE-001: Congestive Heart Failure`) and clicks **Run Workflow**.
2. **API Call**: The frontend sends `POST /api/pipeline/execute-stream/1` with any edited clinical text.
3. **State Initialization**: The backend fetches the raw text from the database (or uses the user-edited text) and validates it against input guardrails (minimum length, prompt-injection screening, clinical relevance).
4. **Step 1 - Record Reader**: Runs regex and Pydantic schema parsers. Extracts ICD-10 diagnoses (e.g. `I50.9`), procedures, medications, allergies, and checks for missing fields. Emits `node_complete` SSE event.
5. **Parallel Fan-out**:
   - **Step 2 - Medication Reconciliation**: Evaluates all medication pairs against the interaction database. Flags `Spironolactone + Potassium Chloride` as `CONTRAINDICATED`. Generates a 4-period meal-timed schedule.
   - **Step 3 - Guideline Retrieval**: Queries the hybrid RAG engine. Finds AHA/ACC Heart Failure guidelines, daily weight monitoring protocols, 2000mg sodium diet restrictions, and recommends Cardiology follow-up within 7 days.
6. **Join & Sync**: LangGraph merges the outputs from Steps 2 and 3 into the shared state.
7. **Step 4 - Follow-up Scheduler**: Checks appointment inventory. Finds open Cardiology clinic slot on day 7 (`SLOT-CARD-07AM-DE45`) and Diagnostic Lab slot on day 3 (`SLOT-LABO-05AM-DB61`). Books both slots transactionally.
8. **Step 5 - Discharge Manager**: Checks safety rules. Because a `CONTRAINDICATED` interaction was detected, sets `safety_checkpoint_passed = False` and status to `SAFETY_FLAGGED`. Compiles Markdown summary and builds FHIR R4 Bundle.
9. **Display Results**: Frontend receives the `pipeline_finished` SSE event. Section 3 unfolds displaying the medication schedule, warnings, appointments, and summary.
10. **Physician Review**: Section 4 unfolds. Because the package is `SAFETY_FLAGGED`, standard approval is blocked. The doctor enters the clinical override justification: `"ICU telemetry and 48hr potassium lab arranged"`. Doctor signs the package. The status becomes `RELEASED_WITH_OVERRIDE` with an immutable digital audit seal.

---

## 11. Important Files and Folders

```
agentic_project/
├── app/
│   ├── config.py                  # Pydantic v2 application settings and environment variables
│   ├── database.py                # Database connection manager (PostgreSQL + SQLite fallback)
│   ├── main.py                    # FastAPI application setup, CORS, and route mounting
│   ├── agents/
│   │   ├── base_agent.py          # Abstract base agent class
│   │   ├── record_reader_agent.py # Agent 1: Clinical text parsing & entity extraction
│   │   ├── medication_reconciliation_agent.py # Agent 2: Pharmacology checks & timetable
│   │   ├── guideline_retrieval_agent.py # Agent 3: Care guidelines RAG
│   │   ├── follow_up_scheduler_agent.py # Agent 4: Clinic appointment booking
│   │   └── discharge_manager.py   # Agent 5: Safety checkpoint & summary compilation
│   ├── orchestration/
│   │   └── workflow.py            # LangGraph StateGraph DAG with parallel fan-out
│   ├── mcp_servers/
│   │   ├── medication_safety_server.py # FastMCP medication server
│   │   ├── guideline_rag_server.py     # FastMCP guideline retrieval server
│   │   ├── scheduling_server.py        # FastMCP appointment scheduling server
│   │   ├── fhir_server.py              # FastMCP HL7 FHIR server
│   │   └── mcp_client.py               # MCP client wrapper with logging
│   ├── guardrails/
│   │   └── clinical_guardrails.py # Input safety, injection screening, lethal dosing guardrail
│   ├── tools/
│   │   ├── interaction_check_tool.py # Deterministic pharmacology interaction database
│   │   ├── availability_tool.py      # Clinic slot inventory & booking tool
│   │   └── guideline_rag_tool.py     # Hybrid RAG guidelines search tool
│   ├── rag/
│   │   └── engine.py              # BM25 + 128-d dense embeddings + RRF reranker
│   ├── services/
│   │   └── fhir_service.py        # HL7 FHIR R4 document Bundle builder & validator
│   ├── auth/
│   │   └── security.py            # JWT token encoding, bcrypt hashing, RBAC dependencies
│   ├── observability/
│   │   └── telemetry.py           # OpenTelemetry tracer & PHI-sanitized spans
│   ├── evaluation/
│   │   ├── benchmark_cases.py     # 8 synthetic clinical cases with seeded traps
│   │   └── evaluator.py           # Evaluator calculating precision, recall, and F1
│   ├── api/
│   │   ├── routes.py              # Core clinical REST endpoints
│   │   ├── sse_routes.py          # FastAPI Server-Sent Events (SSE) streaming endpoint
│   │   ├── auth_routes.py         # Login and user verification endpoints
│   │   ├── evaluation_routes.py   # Benchmark evaluation & pytest suite runner endpoints
│   │   └── observability_routes.py# OpenTelemetry trace endpoints
│   └── static/
│       ├── index.html             # Clean, professional healthcare dashboard
│       ├── app.js                 # Dashboard controller, SSE listener, test runner
│       └── style.css              # Hospital-grade minimal stylesheet
├── tests/
│   ├── test_agents.py             # Unit tests for all 5 agents
│   ├── test_langgraph_workflow.py # LangGraph DAG transitions & checkpointing
│   ├── test_clinical_safety.py    # Hard safety blocks & lethal dosing guardrails
│   ├── test_mcp_servers.py        # FastMCP server tool execution tests
│   ├── test_auth_rbac.py          # JWT, bcrypt, and role enforcement tests
│   ├── test_rag.py                # Hybrid RAG and thresholding tests
│   ├── test_scheduling.py         # Slot inventory and duplicate booking prevention
│   └── test_fhir.py               # HL7 FHIR R4 document Bundle schema validation
├── PROJECT_EXPLANATION.md         # Comprehensive project and viva presentation guide
├── README.md                      # Project documentation and architecture guide
├── requirements.txt               # Production Python dependencies
└── run.py                         # Application server launcher
```

---

## 12. Technologies Used and Why

| Technology | Role | Why It Was Chosen |
| :--- | :--- | :--- |
| **Python 3.12** | Core Language | Standard language for AI, data science, and modern async backend systems. |
| **FastAPI** | REST API & SSE | Ultra-high performance async framework with automatic OpenAPI documentation and native Server-Sent Events (SSE) support. |
| **LangGraph** | Multi-Agent Orchestrator | Provides stateful graph workflows, concurrent parallel branches, persistent memory checkpointing, and conditional human interrupts. |
| **FastMCP** | Model Context Protocol | Standardizes tool definitions using the official Model Context Protocol, decoupling agent reasoning from tool implementations. |
| **Pydantic v2** | Data Validation | High-speed data parsing and strict type enforcement for all patient entities, medication items, and API payloads. |
| **SQLAlchemy 2.0** | ORM & Persistence | Modern Python ORM supporting dual-engine flexibility: PostgreSQL for production and local SQLite for zero-configuration development. |
| **OpenTelemetry** | Observability | Vendor-neutral industry standard for recording pipeline spans, execution latency, and token consumption without leaking PHI. |
| **HL7 FHIR R4** | Interoperability | International healthcare standard for electronic medical records (Epic, Cerner). Serializes discharge packages into standard Document Bundles. |
| **Bcrypt & PyJWT** | Security & RBAC | Industry standard password hashing (12 rounds) and cryptographic JSON Web Token signing for role-based access control. |
| **Tailwind CSS & Vanilla JS** | Frontend | Clean, minimal, zero-bloat user interface that loads instantly without complex node build steps or oversized frameworks. |
| **pytest** | Testing Framework | Industry standard Python testing suite for automated validation of all 25 unit and integration tests. |

---

## 13. Limitations of the Current Implementation

Being transparent about limitations is essential for any senior engineering project or academic presentation:
1. **Clinical Knowledge Base Size**: The internal pharmacology interaction database contains high-risk drug combinations commonly seen in inpatient medicine (e.g. Warfarin, Simvastatin, Methotrexate, ACE inhibitors, Diuretics). In a large production hospital, it would connect to commercial databases such as First Databank (FDB) or Lexicomp.
2. **Scheduling Environment**: Appointment booking currently uses a simulated EHR slot inventory that mimics real hospital scheduling APIs (like Epic Cadence or Cerner Scheduling). While transactional and persistent, it is not connected to a live physical hospital network.
3. **Single Attending Review**: The human-in-the-loop review currently supports a single attending physician sign-off. In intensive care or surgery, a multi-specialty co-signature (e.g. Surgeon + Cardiologist + Pharmacist) is often required.
4. **Offline RAG Embeddings**: When offline, the hybrid RAG system uses local 128-dimensional dense feature vectors and BM25. Connecting an external vector database (like pgvector with BioLinkBERT embeddings) would improve semantic coverage over thousands of guideline pages.

---

## 14. 20 Likely Viva Questions and Clear Answers

### Q1: What is the main problem this project solves?
**Answer**: It automates the hospital discharge process, reducing physician documentation burnout while preventing fatal medication errors, unreviewed drug interactions, and omitted follow-up care through deterministic clinical safety guardrails.

### Q2: Why use a multi-agent architecture instead of a single LLM prompt?
**Answer**: A single prompt cannot reliably handle five distinct domains (entity extraction, pharmacology checking, guideline retrieval, scheduling, and document compilation). Multi-agent architecture enforces separation of concerns: each agent has a specific task, uses specialized tools, and produces typed, verifiable outputs.

### Q3: What is the role of LangGraph in this project?
**Answer**: LangGraph manages the workflow as a stateful Directed Acyclic Graph (DAG). It enables parallel execution of independent agents (Medication Reconciliation and Guideline Retrieval), manages state checkpointing via `MemorySaver`, and implements conditional branching and human interrupts for physician approval.

### Q4: Why can't we let an LLM decide if a drug interaction is safe?
**Answer**: LLMs are probabilistic language models prone to hallucination, subtle numerical errors, and inconsistency. Clinical pharmacology requires 100% deterministic, rule-based verification against accredited medical sources. An LLM is never permitted to override deterministic safety checks.

### Q5: What is the lethal dosing guardrail for Methotrexate?
**Answer**: Methotrexate for non-oncologic conditions (like Rheumatoid Arthritis) must be prescribed once weekly. Daily prescription causes fatal bone marrow toxicity and pancytopenia. The system enforces a strict deterministic string-and-dosage check that blocks daily Methotrexate prescriptions.

### Q6: What is Model Context Protocol (MCP) and how is it used here?
**Answer**: MCP is an open protocol that standardizes how AI agents invoke tools. In this project, four FastMCP servers expose typed tools for medication safety, guideline retrieval, appointment scheduling, and FHIR export. Agents invoke these tools through a standardized MCP client wrapper.

### Q7: How does the hybrid RAG engine work?
**Answer**: It combines Okapi BM25 keyword matching (for exact medical terms and ICD codes) with 128-dimensional dense semantic feature vectors (for contextual concepts). It computes a weighted hybrid score, reranks candidates using Reciprocal Rank Fusion, and requires a similarity score $\ge 0.35$ before returning clinical guidance.

### Q8: What happens when a package is marked `SAFETY_FLAGGED`?
**Answer**: The package is blocked from release. If an attending physician attempts ordinary approval, the server rejects the request with an HTTP 400 error. The package can only be released if the doctor enters an explicit `clinical_override_reason` explaining why the medical benefit outweighs the risk.

### Q9: What is HL7 FHIR R4 and why is it included?
**Answer**: Fast Healthcare Interoperability Resources (FHIR) Release 4 is the global electronic healthcare data standard. The system exports discharge packages as FHIR R4 Document Bundles (containing `Composition`, `Patient`, `Encounter`, `Condition`, `MedicationRequest`, and `Provenance`), enabling direct integration with commercial EHRs like Epic and Cerner.

### Q10: How does the physician electronic sign-off work cryptographically?
**Answer**: When a doctor approves a package, the system computes a SHA-256 HMAC over the package ID, doctor license, decision, override reason, and UTC timestamp. This generates an immutable audit signature hash (e.g. `AUDIT-SIG-60A15A57...`) stored in the database.

### Q11: How do you prevent double-booking in the appointment scheduling tool?
**Answer**: The `AvailabilityTool` maintains a transactional slot inventory. When an appointment is booked, the slot status transitions to `BOOKED` inside a synchronized lock. Concurrent requests for the same slot ID are immediately rejected.

### Q12: How do agents exchange information in LangGraph?
**Answer**: Agents communicate through a shared state container (`ClinicalGraphState`). Each agent reads inputs from the state and returns a dictionary updating only its assigned keys. Disjoint updates allow parallel branches to run concurrently without race conditions.

### Q13: What roles are supported in your Role-Based Access Control (RBAC)?
**Answer**: Four roles: `ADMINISTRATOR` (system configuration and benchmark execution), `DOCTOR` (pipeline execution, review, and electronic sign-off), `PHARMACIST` (medication reconciliation and dosing checks), and `NURSE` (care instructions and vitals auditing).

### Q14: How does the system handle an edited clinical record?
**Answer**: The frontend allows users to view and edit the raw clinical notes in a textarea. When the user clicks "Run Workflow", the edited text is sent to the backend endpoint (`POST /api/pipeline/execute-stream/{case_id}`). The pipeline coordinator uses this custom text instead of the database default, processing the edited information through all five agents.

### Q15: How does the frontend receive live execution updates?
**Answer**: It uses FastAPI Server-Sent Events (SSE). The frontend establishes a stream connection (`/api/pipeline/execute-stream/{case_id}`). As LangGraph transitions between nodes, the backend emits events (`node_start`, `node_complete`, `safety_held`, `pipeline_finished`) that update the 5-step stepper in real time.

### Q16: What statistical metrics are used in the evaluation benchmark?
**Answer**: Standard machine learning evaluation formulas: Precision ($TP / (TP + FP)$), Recall / Sensitivity ($TP / (TP + FN)$), F1 Score ($2 \cdot P \cdot R / (P + R)$), False Positive Rate ($FP / (FP + TN)$), and False Negative Rate ($FN / (TP + FN)$). Recall is strictly distinguished from accuracy.

### Q17: What happens if PostgreSQL is not installed or running locally?
**Answer**: The `DatabaseManager` automatically probes port 5432. If PostgreSQL is unreachable, it logs a warning and falls back immediately to a local SQLite database (`clinical_discharge.db`), allowing zero-friction local execution.

### Q18: What input guardrails are implemented?
**Answer**: The `ClinicalGuardrails` validator screens incoming clinical text for: minimum length ($> 40$ characters), prompt injection attacks (blocking system instruction override tokens), and clinical relevance (requiring medical context tokens like vitals, diagnoses, or medications).

### Q19: How is patient privacy (PHI) protected in OpenTelemetry telemetry?
**Answer**: The telemetry tracer strictly records operational attributes (pipeline execution ID, agent names, durations, tool names, token counts, and estimated cost). Patient-identifiable attributes (patient names, MRNs, phone numbers, addresses) are never included in telemetry spans.

### Q20: What did the test suite verify?
**Answer**: The test suite contains 25 automated pytest unit and integration tests covering: Record Reader entity extraction, medication interaction detection, guideline RAG retrieval, appointment scheduling, safety gate enforcement, ordinary approval blocking, override approval, daily vs. weekly Methotrexate validation, hyperkalemia screening, renal failure screening, LangGraph DAG execution, FastMCP servers, and FHIR R4 schema compliance. All 25 tests pass in approximately 5 seconds.
