import logging
from typing import Dict, Any, List
from app.agents.base_agent import BaseAgent
from app.pipeline.state import PatientRecordState
from app.tools.availability_tool import AvailabilityTool
from app.models.schemas import FollowUpSlot

class FollowUpSchedulerAgent(BaseAgent):
    """
    Agent 4: Follow-up Scheduler Agent
    Coordinates post-discharge outpatient continuity of care.
    Maps guideline-recommended specialist follow-up intervals to real-time provider
    availability using AvailabilityTool and confirms reserved appointment slots.
    """

    def __init__(self, availability_tool: AvailabilityTool = None):
        super().__init__(
            name="Follow-up Scheduler Agent",
            role_description="Determines outpatient appointment needs, interrogates provider schedules via AvailabilityTool, and books confirmed slots.",
            step_number=4
        )
        self.availability_tool = availability_tool or AvailabilityTool()

    def process(self, state: PatientRecordState) -> PatientRecordState:
        booked_slots: List[FollowUpSlot] = []
        requirements = state.recommended_followup_days or {"Primary Care / Internal Medicine": 14}

        # Context-dependent prep instructions
        prep_instructions_map = {
            "Cardiology": "Bring home blood pressure and daily morning weight log. Bring all current medication bottles.",
            "Pulmonology": "Bring all current inhalers and spacers for technique assessment. Bring recent peak flow diary.",
            "Endocrinology": "Bring home glucometer with at least 14 days of logged blood sugar readings. Bring insulin pens if used.",
            "Nephrology": "Hydrate normally. Bring recent laboratory orders and medication list.",
            "Rheumatology": "List any new or worsening joint symptoms or mouth sores. Bring medication schedule.",
            "Primary Care / Internal Medicine": "Comprehensive post-hospital transition visit. Bring discharge summary and all pill bottles.",
            "Laboratory Services": "Fasting required for 8 hours prior to phlebotomy (water permitted). Basic metabolic panel and CBC."
        }

        for specialty, target_days in requirements.items():
            timeframe_desc = f"Within {target_days} days of discharge"
            prep = prep_instructions_map.get(
                specialty, 
                "Bring discharge paperwork and complete medication list to appointment."
            )

            # Invoke tool to book slot
            slot = self.availability_tool.book_slot(
                specialty=specialty,
                target_days=target_days,
                timeframe_recommended=timeframe_desc,
                prep_instructions=prep
            )
            booked_slots.append(slot)

        state.booked_appointments = booked_slots
        state.scheduling_status = "SIMULATED"
        return state

    def _summarize_output(self, state: PatientRecordState) -> Dict[str, Any]:
        return {
            "booked_appointments_count": len(state.booked_appointments),
            "scheduling_status": state.scheduling_status,
            "original_instructions_preserved": bool(state.original_followup_instructions),
            "original_instructions": state.original_followup_instructions,
            "appointments": [
                {
                    "specialty": s.specialty,
                    "provider": s.provider_name,
                    "time": s.appointment_time,
                    "slot_id": s.slot_id,
                    "status": s.status
                }
                for s in state.booked_appointments
            ]
        }
