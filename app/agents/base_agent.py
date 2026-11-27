import logging
import time
from abc import ABC, abstractmethod
from typing import Dict, Any, List
from app.pipeline.state import PatientRecordState, AgentExecutionStep

logger = logging.getLogger("clinical_discharge.agents")

class BaseAgent(ABC):
    """
    Abstract Base Agent following Microsoft Agent Framework / Semantic Kernel agent patterns.
    Each specialized clinical agent implements this interface with standardized input,
    output, error containment, and audit trail registration.
    """

    def __init__(self, name: str, role_description: str, step_number: int):
        self.name = name
        self.role_description = role_description
        self.step_number = step_number
        self.logger = logging.getLogger(f"clinical_discharge.agents.{name}")

    def run(self, state: PatientRecordState) -> PatientRecordState:
        """
        Executes the agent logic with execution timing, audit step recording,
        and safe state enrichment.
        """
        start_time = time.perf_counter()
        self.logger.info(f"==> [Step {self.step_number}] Starting agent: {self.name}")
        
        status = "SUCCESS"
        alerts = []
        input_summary = self._summarize_input(state)
        
        try:
            # Concrete agent execution logic
            state = self.process(state)
            output_summary = self._summarize_output(state)
        except Exception as e:
            self.logger.exception(f"Error during execution of {self.name}: {str(e)}")
            status = "FAILED"
            output_summary = {"error": str(e)}
            alerts.append(f"Execution failed: {str(e)}")
            state.pipeline_status = "FAILED"
            raise e
        finally:
            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
            audit_step = AgentExecutionStep(
                agent_name=self.name,
                step_number=self.step_number,
                status=status,
                duration_ms=duration_ms,
                input_snapshot=input_summary,
                output_snapshot=output_summary,
                alerts=alerts
            )
            state.add_audit_step(audit_step)
            self.logger.info(f"<== Finished agent: {self.name} in {duration_ms}ms (Status: {status})")

        return state

    @abstractmethod
    def process(self, state: PatientRecordState) -> PatientRecordState:
        """Core specialized processing logic implemented by each agent."""
        pass

    def _summarize_input(self, state: PatientRecordState) -> Dict[str, Any]:
        """Produce brief summary of state prior to execution."""
        return {
            "case_identifier": state.case_identifier,
            "patient_mrn": state.patient_mrn,
            "patient_name": state.patient_name
        }

    def _summarize_output(self, state: PatientRecordState) -> Dict[str, Any]:
        """Produce brief summary of enriched state."""
        return {"status": "completed"}
