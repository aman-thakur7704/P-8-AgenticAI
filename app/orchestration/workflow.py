import logging
import time
import operator
from typing import Dict, Any, List, Optional, Callable, TypedDict, Annotated
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from app.pipeline.state import PatientRecordState, AgentExecutionStep
from app.agents.record_reader_agent import RecordReaderAgent
from app.agents.medication_reconciliation_agent import MedicationReconciliationAgent
from app.agents.guideline_retrieval_agent import GuidelineRetrievalAgent
from app.agents.follow_up_scheduler_agent import FollowUpSchedulerAgent
from app.agents.discharge_manager import DischargeManager

logger = logging.getLogger("clinical_discharge.orchestration.workflow")

class ClinicalGraphState(TypedDict):
    case_id: int
    case_identifier: str
    patient_mrn: Optional[str]
    patient_name: Optional[str]
    age: Optional[int]
    gender: Optional[str]
    admission_date: Optional[str]
    discharge_date: Optional[str]
    raw_case_text: str
    attending_physician: Optional[str]
    hospital_course: str
    original_followup_instructions: str
    documentation_status: Dict[str, Any]

    diagnoses: List[Dict[str, Any]]
    procedures: List[Dict[str, Any]]
    extracted_medications: List[Dict[str, Any]]
    allergies: List[str]
    vitals: Dict[str, Any]
    key_labs: Dict[str, Any]
    missing_fields: List[str]

    reconciled_medications: List[Dict[str, Any]]
    flagged_interactions: List[Dict[str, Any]]
    medication_schedule: Dict[str, List[Dict[str, Any]]]
    has_critical_interactions: bool

    retrieved_guidelines: List[Dict[str, Any]]
    care_instructions: List[str]
    red_flag_warnings: List[str]
    dietary_lifestyle_advice: List[str]
    recommended_followup_days: Dict[str, int]

    booked_appointments: List[Dict[str, Any]]
    scheduling_status: str

    safety_checkpoint_passed: bool
    safety_checkpoint_notes: List[str]
    discharge_summary_markdown: str
    patient_instructions_markdown: str
    discharge_package_id: Optional[int]
    pipeline_status: str

    audit_history: Annotated[List[Dict[str, Any]], operator.add]

def state_to_graph_dict(state: PatientRecordState) -> ClinicalGraphState:
    return {
        "case_id": state.case_id,
        "case_identifier": state.case_identifier,
        "patient_mrn": state.patient_mrn,
        "patient_name": state.patient_name,
        "age": state.age,
        "gender": state.gender,
        "admission_date": state.admission_date,
        "discharge_date": state.discharge_date,
        "raw_case_text": state.raw_case_text,
        "attending_physician": state.attending_physician,
        "hospital_course": state.hospital_course,
        "original_followup_instructions": state.original_followup_instructions,
        "documentation_status": state.documentation_status,
        "diagnoses": [d.model_dump() for d in state.diagnoses],
        "procedures": [p.model_dump() for p in state.procedures],
        "extracted_medications": [m.model_dump() for m in state.extracted_medications],
        "allergies": state.allergies,
        "vitals": state.vitals,
        "key_labs": state.key_labs,
        "missing_fields": state.missing_fields,
        "reconciled_medications": [m.model_dump() for m in state.reconciled_medications],
        "flagged_interactions": [i.model_dump() for i in state.flagged_interactions],
        "medication_schedule": state.medication_schedule,
        "has_critical_interactions": state.has_critical_interactions,
        "retrieved_guidelines": [g.model_dump() for g in state.retrieved_guidelines],
        "care_instructions": state.care_instructions,
        "red_flag_warnings": state.red_flag_warnings,
        "dietary_lifestyle_advice": state.dietary_lifestyle_advice,
        "recommended_followup_days": state.recommended_followup_days,
        "booked_appointments": [a.model_dump() for a in state.booked_appointments],
        "scheduling_status": state.scheduling_status,
        "safety_checkpoint_passed": state.safety_checkpoint_passed,
        "safety_checkpoint_notes": state.safety_checkpoint_notes,
        "discharge_summary_markdown": state.discharge_summary_markdown,
        "patient_instructions_markdown": state.patient_instructions_markdown,
        "discharge_package_id": state.discharge_package_id,
        "pipeline_status": state.pipeline_status,
        "audit_history": [a.model_dump() for a in state.audit_history]
    }

def graph_dict_to_state(d: ClinicalGraphState) -> PatientRecordState:
    from app.models.schemas import DiagnosisItem, ProcedureItem, MedicationItem, DrugInteraction, GuidelineCitation, FollowUpSlot
    return PatientRecordState(
        case_id=d["case_id"],
        case_identifier=d["case_identifier"],
        patient_mrn=d.get("patient_mrn"),
        patient_name=d.get("patient_name"),
        age=d.get("age"),
        gender=d.get("gender"),
        admission_date=d.get("admission_date"),
        discharge_date=d.get("discharge_date"),
        raw_case_text=d.get("raw_case_text", ""),
        attending_physician=d.get("attending_physician"),
        hospital_course=d.get("hospital_course", ""),
        original_followup_instructions=d.get("original_followup_instructions", ""),
        documentation_status=d.get("documentation_status", {}),
        diagnoses=[DiagnosisItem(**item) for item in d.get("diagnoses", [])],
        procedures=[ProcedureItem(**item) for item in d.get("procedures", [])],
        extracted_medications=[MedicationItem(**item) for item in d.get("extracted_medications", [])],
        allergies=d.get("allergies", []),
        vitals=d.get("vitals", {}),
        key_labs=d.get("key_labs", {}),
        missing_fields=d.get("missing_fields", []),
        reconciled_medications=[MedicationItem(**item) for item in d.get("reconciled_medications", [])],
        flagged_interactions=[DrugInteraction(**item) for item in d.get("flagged_interactions", [])],
        medication_schedule=d.get("medication_schedule", {}),
        has_critical_interactions=d.get("has_critical_interactions", False),
        retrieved_guidelines=[GuidelineCitation(**item) for item in d.get("retrieved_guidelines", [])],
        care_instructions=d.get("care_instructions", []),
        red_flag_warnings=d.get("red_flag_warnings", []),
        dietary_lifestyle_advice=d.get("dietary_lifestyle_advice", []),
        recommended_followup_days=d.get("recommended_followup_days", {}),
        booked_appointments=[FollowUpSlot(**item) for item in d.get("booked_appointments", [])],
        scheduling_status=d.get("scheduling_status", "PENDING"),
        safety_checkpoint_passed=d.get("safety_checkpoint_passed", False),
        safety_checkpoint_notes=d.get("safety_checkpoint_notes", []),
        discharge_summary_markdown=d.get("discharge_summary_markdown", ""),
        patient_instructions_markdown=d.get("patient_instructions_markdown", ""),
        discharge_package_id=d.get("discharge_package_id"),
        pipeline_status=d.get("pipeline_status", "INITIALIZED"),
        audit_history=[AgentExecutionStep(**item) for item in d.get("audit_history", [])]
    )

class ClinicalLangGraphWorkflow:
    """
    LangGraph-based Orchestration Engine for Clinical Multi-Agent Discharge Workflow.
    Features:
    - Directed Acyclic Graph (DAG) with explicit nodes and state transitions.
    - Parallel execution: Medication Reconciliation and Guideline Retrieval execute concurrently after Record Reader.
    - Conditional routing: Evaluates clinical safety checkpoint to route to either human_review or safety_held.
    - Persistent checkpointing with MemorySaver.
    - Human-in-the-loop workflow interruption for physician review.
    - Real-time event broadcasting hook for Server-Sent Events (SSE) telemetry.
    """

    def __init__(self):
        self.record_reader = RecordReaderAgent()
        self.med_recon = MedicationReconciliationAgent()
        self.guidelines = GuidelineRetrievalAgent()
        self.scheduler = FollowUpSchedulerAgent()
        self.discharge_mgr = DischargeManager()

        self.memory = MemorySaver()
        self.event_listeners: List[Callable[[Dict[str, Any]], None]] = []
        self.graph = self._build_graph()
        self.app = self.graph.compile(checkpointer=self.memory)

    def register_event_listener(self, listener: Callable[[Dict[str, Any]], None]):
        """Register a callback for real-time SSE execution telemetry."""
        self.event_listeners.append(listener)

    def _emit_event(self, event_type: str, data: Dict[str, Any]):
        event_payload = {
            "event": event_type,
            "timestamp": time.time(),
            "data": data
        }
        for listener in self.event_listeners:
            try:
                listener(event_payload)
            except Exception as e:
                logger.error(f"Error emitting workflow event {event_type}: {e}")

    def _build_graph(self) -> StateGraph:
        workflow = StateGraph(ClinicalGraphState)

        # 1. Define Explicit Workflow Nodes
        workflow.add_node("record_reader", self._node_record_reader)
        workflow.add_node("medication_reconciliation", self._node_medication_reconciliation)
        workflow.add_node("guideline_retrieval", self._node_guideline_retrieval)
        workflow.add_node("follow_up_scheduler", self._node_follow_up_scheduler)
        workflow.add_node("discharge_manager", self._node_discharge_manager)
        workflow.add_node("safety_held", self._node_safety_held)
        workflow.add_node("human_review", self._node_human_review)

        # 2. Define Explicit Transitions & Parallel Fan-Out
        workflow.add_edge(START, "record_reader")
        
        # Parallel Execution: After record_reader, fan out to med_recon and guideline_retrieval concurrently
        workflow.add_edge("record_reader", "medication_reconciliation")
        workflow.add_edge("record_reader", "guideline_retrieval")

        # Join Parallel Branches into Follow-up Scheduler
        workflow.add_edge("medication_reconciliation", "follow_up_scheduler")
        workflow.add_edge("guideline_retrieval", "follow_up_scheduler")

        # Proceed from Scheduler to Discharge Manager (Safety Gatekeeper & Synthesis)
        workflow.add_edge("follow_up_scheduler", "discharge_manager")

        # 3. Conditional Branching based on Clinical Safety Checkpoint
        workflow.add_conditional_edges(
            "discharge_manager",
            self._route_safety_checkpoint,
            {
                "SAFETY_VIOLATION": "safety_held",
                "SAFETY_CLEARED": "human_review"
            }
        )

        # Terminating edges
        workflow.add_edge("safety_held", END)
        workflow.add_edge("human_review", END)

        return workflow

    # Node Implementations
    def _node_record_reader(self, d: ClinicalGraphState) -> Dict[str, Any]:
        self._emit_event("node_start", {"node": "record_reader", "agent": self.record_reader.name, "case_id": d["case_id"]})
        t0 = time.perf_counter()
        
        state = graph_dict_to_state(d)
        updated_state = self.record_reader.run(state)
        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        
        self._emit_event("node_complete", {
            "node": "record_reader",
            "agent": self.record_reader.name,
            "duration_ms": duration_ms,
            "diagnoses_count": len(updated_state.diagnoses),
            "medications_count": len(updated_state.extracted_medications),
            "missing_fields": updated_state.missing_fields
        })

        latest_step = updated_state.audit_history[-1].model_dump() if updated_state.audit_history else {}
        return {
            "patient_mrn": updated_state.patient_mrn,
            "patient_name": updated_state.patient_name,
            "age": updated_state.age,
            "gender": updated_state.gender,
            "admission_date": updated_state.admission_date,
            "discharge_date": updated_state.discharge_date,
            "attending_physician": updated_state.attending_physician,
            "hospital_course": updated_state.hospital_course,
            "original_followup_instructions": updated_state.original_followup_instructions,
            "documentation_status": updated_state.documentation_status,
            "diagnoses": [x.model_dump() for x in updated_state.diagnoses],
            "procedures": [x.model_dump() for x in updated_state.procedures],
            "extracted_medications": [x.model_dump() for x in updated_state.extracted_medications],
            "allergies": updated_state.allergies,
            "vitals": updated_state.vitals,
            "key_labs": updated_state.key_labs,
            "missing_fields": updated_state.missing_fields,
            "audit_history": [latest_step] if latest_step else []
        }

    def _node_medication_reconciliation(self, d: ClinicalGraphState) -> Dict[str, Any]:
        self._emit_event("node_start", {"node": "medication_reconciliation", "agent": self.med_recon.name, "case_id": d["case_id"]})
        t0 = time.perf_counter()
        
        state = graph_dict_to_state(d)
        updated_state = self.med_recon.run(state)
        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        
        self._emit_event("node_complete", {
            "node": "medication_reconciliation",
            "agent": self.med_recon.name,
            "duration_ms": duration_ms,
            "interactions_count": len(updated_state.flagged_interactions),
            "has_critical": updated_state.has_critical_interactions
        })

        latest_step = updated_state.audit_history[-1].model_dump() if updated_state.audit_history else {}
        return {
            "reconciled_medications": [x.model_dump() for x in updated_state.reconciled_medications],
            "flagged_interactions": [x.model_dump() for x in updated_state.flagged_interactions],
            "medication_schedule": updated_state.medication_schedule,
            "has_critical_interactions": updated_state.has_critical_interactions,
            "audit_history": [latest_step] if latest_step else []
        }

    def _node_guideline_retrieval(self, d: ClinicalGraphState) -> Dict[str, Any]:
        self._emit_event("node_start", {"node": "guideline_retrieval", "agent": self.guidelines.name, "case_id": d["case_id"]})
        t0 = time.perf_counter()
        
        state = graph_dict_to_state(d)
        updated_state = self.guidelines.run(state)
        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        
        self._emit_event("node_complete", {
            "node": "guideline_retrieval",
            "agent": self.guidelines.name,
            "duration_ms": duration_ms,
            "guidelines_count": len(updated_state.retrieved_guidelines),
            "red_flags_count": len(updated_state.red_flag_warnings)
        })

        latest_step = updated_state.audit_history[-1].model_dump() if updated_state.audit_history else {}
        return {
            "retrieved_guidelines": [x.model_dump() for x in updated_state.retrieved_guidelines],
            "care_instructions": updated_state.care_instructions,
            "red_flag_warnings": updated_state.red_flag_warnings,
            "dietary_lifestyle_advice": updated_state.dietary_lifestyle_advice,
            "recommended_followup_days": updated_state.recommended_followup_days,
            "audit_history": [latest_step] if latest_step else []
        }

    def _node_follow_up_scheduler(self, d: ClinicalGraphState) -> Dict[str, Any]:
        self._emit_event("node_start", {"node": "follow_up_scheduler", "agent": self.scheduler.name, "case_id": d["case_id"]})
        t0 = time.perf_counter()
        
        state = graph_dict_to_state(d)
        updated_state = self.scheduler.run(state)
        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        
        self._emit_event("node_complete", {
            "node": "follow_up_scheduler",
            "agent": self.scheduler.name,
            "duration_ms": duration_ms,
            "booked_slots": len(updated_state.booked_appointments)
        })

        latest_step = updated_state.audit_history[-1].model_dump() if updated_state.audit_history else {}
        return {
            "booked_appointments": [x.model_dump() for x in updated_state.booked_appointments],
            "scheduling_status": updated_state.scheduling_status,
            "audit_history": [latest_step] if latest_step else []
        }

    def _node_discharge_manager(self, d: ClinicalGraphState) -> Dict[str, Any]:
        self._emit_event("node_start", {"node": "discharge_manager", "agent": self.discharge_mgr.name, "case_id": d["case_id"]})
        t0 = time.perf_counter()
        
        state = graph_dict_to_state(d)
        updated_state = self.discharge_mgr.run(state)
        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        
        self._emit_event("node_complete", {
            "node": "discharge_manager",
            "agent": self.discharge_mgr.name,
            "duration_ms": duration_ms,
            "safety_passed": updated_state.safety_checkpoint_passed,
            "safety_notes": updated_state.safety_checkpoint_notes
        })

        latest_step = updated_state.audit_history[-1].model_dump() if updated_state.audit_history else {}
        return {
            "safety_checkpoint_passed": updated_state.safety_checkpoint_passed,
            "safety_checkpoint_notes": updated_state.safety_checkpoint_notes,
            "discharge_summary_markdown": updated_state.discharge_summary_markdown,
            "patient_instructions_markdown": updated_state.patient_instructions_markdown,
            "pipeline_status": updated_state.pipeline_status,
            "audit_history": [latest_step] if latest_step else []
        }

    def _node_safety_held(self, d: ClinicalGraphState) -> Dict[str, Any]:
        step = AgentExecutionStep(
            agent_name="Safety Checkpoint Enforcement Gate",
            step_number=6,
            status="CRITICAL_SAFETY_HOLD",
            duration_ms=0.5,
            alerts=d.get("safety_checkpoint_notes", []),
            input_snapshot={"safety_passed": False},
            output_snapshot={"action": "LOCKED_PENDING_CLINICAL_OVERRIDE"}
        )
        self._emit_event("safety_held", {
            "case_id": d["case_id"],
            "status": "SAFETY_FLAGGED",
            "notes": d.get("safety_checkpoint_notes", [])
        })
        return {
            "pipeline_status": "SAFETY_FLAGGED",
            "audit_history": [step.model_dump()]
        }

    def _node_human_review(self, d: ClinicalGraphState) -> Dict[str, Any]:
        status = d.get("pipeline_status") or "PENDING_DOCTOR_SIGN_OFF"
        step = AgentExecutionStep(
            agent_name="Physician Approval Gatekeeper",
            step_number=6,
            status=f"AWAITING_PHYSICIAN_REVIEW ({status})",
            duration_ms=0.5,
            input_snapshot={"safety_passed": True},
            output_snapshot={"action": "AWAITING_SIGN_OFF"}
        )
        self._emit_event("human_review_ready", {
            "case_id": d["case_id"],
            "status": status
        })
        return {
            "pipeline_status": status,
            "audit_history": [step.model_dump()]
        }

    def _route_safety_checkpoint(self, d: ClinicalGraphState) -> str:
        """
        Deterministic safety routing function:
        Routes to 'SAFETY_VIOLATION' if critical drug interactions or critical dosage violations exist,
        otherwise routes to 'SAFETY_CLEARED' for standard physician sign-off.
        """
        if not d.get("safety_checkpoint_passed", False) or d.get("has_critical_interactions", False):
            logger.warning(f"Routing to SAFETY_VIOLATION for Case ID {d['case_id']}: safety_passed={d.get('safety_checkpoint_passed')}")
            return "SAFETY_VIOLATION"
        return "SAFETY_CLEARED"

    def run_workflow(
        self, 
        initial_state: PatientRecordState, 
        thread_id: Optional[str] = None
    ) -> PatientRecordState:
        """
        Executes the LangGraph DAG pipeline with checkpointing.
        """
        cfg_thread = thread_id or f"case_{initial_state.case_id}_{int(time.time())}"
        config = {"configurable": {"thread_id": cfg_thread}}
        
        logger.info(f"Invoking LangGraph Clinical Workflow on thread {cfg_thread}")
        graph_input = state_to_graph_dict(initial_state)
        raw_output = self.app.invoke(graph_input, config=config)

        # Restore output to PatientRecordState instance
        final_state = graph_dict_to_state(raw_output)
        return final_state

_workflow_instance: Optional[ClinicalLangGraphWorkflow] = None

def get_clinical_workflow() -> ClinicalLangGraphWorkflow:
    global _workflow_instance
    if _workflow_instance is None:
        _workflow_instance = ClinicalLangGraphWorkflow()
    return _workflow_instance
