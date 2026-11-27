import logging
from typing import Dict, Any, List
from app.agents.base_agent import BaseAgent
from app.pipeline.state import PatientRecordState
from app.tools.interaction_check_tool import InteractionCheckTool
from app.models.schemas import MedicationItem, DrugInteraction

class MedicationReconciliationAgent(BaseAgent):
    """
    Agent 2: Medication Reconciliation Agent
    Executes clinical interaction screening using the InteractionCheckTool,
    identifies dangerous drug-drug combinations and contraindications,
    and constructs a timed, meal-adjusted daily medication schedule.
    """

    def __init__(self, interaction_tool: InteractionCheckTool = None):
        super().__init__(
            name="Medication Reconciliation Agent",
            role_description="Performs pharmacology cross-checks, detects interactions with clinical tool, and schedules medication administration.",
            step_number=2
        )
        self.interaction_tool = interaction_tool or InteractionCheckTool()

    def process(self, state: PatientRecordState) -> PatientRecordState:
        medications = state.extracted_medications
        if not medications:
            self.logger.warning("No medications extracted from patient record to reconcile.")
            state.reconciled_medications = []
            state.flagged_interactions = []
            return state

        # 1. Check Drug Interactions using Tool
        med_names = [m.name for m in medications]
        interactions = self.interaction_tool.check_medication_list(
            med_names, 
            labs=state.key_labs,
            allergies=state.allergies
        )
        state.flagged_interactions = interactions

        # Flag critical alerts
        has_critical = any(
            i.severity.upper() in ["CONTRAINDICATED", "CRITICAL"] or i.alert_level == "CRITICAL"
            for i in interactions
        )
        state.has_critical_interactions = has_critical

        # 2. Enrich Medication details and assign daily administration slots
        reconciled_list: List[MedicationItem] = []
        schedule: Dict[str, List[Dict[str, Any]]] = {
            "Morning (08:00 AM)": [],
            "Afternoon / Lunch (12:30 PM)": [],
            "Evening / Dinner (06:30 PM)": [],
            "Bedtime (10:00 PM)": [],
            "As Needed (PRN)": [],
            "Weekly / Non-Daily Administration": []
        }

        for med in medications:
            name_lower = med.name.lower()
            freq_lower = (med.frequency or "daily").lower()
            timing = "Morning"
            instructions = "Take as prescribed by physician."
            indication = None

            # Clinical heuristics for pharmacology administration & verified food interactions
            if any(k in name_lower for k in ["statin", "atorvastatin", "simvastatin", "rosuvastatin"]):
                timing = "Bedtime"
                instructions = "Take in the evening or bedtime. Avoid large amounts of grapefruit juice."
                indication = "Lipid Lowering / Cardiovascular Protection"
            elif any(k in name_lower for k in ["furosemide", "torsemide", "bumetanide"]):
                timing = "Morning / Afternoon" if any(b in freq_lower for b in ["bid", "twice"]) else "Morning"
                instructions = "Take with food to minimize stomach upset. For twice-daily dosing, take second dose by late afternoon/early evening to minimize nighttime urination."
                indication = "Loop Diuretic / Fluid Management"
            elif any(k in name_lower for k in ["hydrochlorothiazide", "chlorthalidone"]):
                timing = "Morning"
                instructions = "Take in the morning with food."
                indication = "Thiazide Diuretic / Blood Pressure"
            elif any(k in name_lower for k in ["omeprazole", "pantoprazole", "esomeprazole"]):
                timing = "Morning"
                instructions = "Take 30 to 60 minutes before first meal of the day."
                indication = "Proton Pump Inhibitor / Gastric Protection"
            elif any(k in name_lower for k in ["metformin"]):
                timing = "Evening" if "once" in freq_lower or "daily" in freq_lower else "Morning & Evening"
                instructions = "Take with meals to reduce gastrointestinal side effects."
                indication = "Oral Antihyperglycemic / Type 2 Diabetes"
            elif any(k in name_lower for k in ["warfarin"]):
                timing = "Evening"
                instructions = "Take once daily in the evening at the same time. Maintain consistent vitamin K diet."
                indication = "Oral Anticoagulant / Thrombosis Prevention"
            elif any(k in name_lower for k in ["aspirin", "clopidogrel"]):
                timing = "Morning"
                instructions = "Take with or immediately after food."
                indication = "Antiplatelet / Secondary Cardiovascular Prevention"
            elif any(k in name_lower for k in ["carvedilol", "metoprolol"]):
                timing = "Morning & Evening" if any(b in freq_lower for b in ["bid", "twice"]) else "Morning"
                instructions = "Take with meals to decrease the rate of absorption and minimize orthostatic lightheadedness."
                indication = "Beta-Blocker / Heart Rate & Blood Pressure"
            elif any(k in name_lower for k in ["lisinopril", "enalapril", "ramipril"]):
                timing = "Morning"
                instructions = "May be taken with or without food. Avoid potassium-containing salt substitutes without physician approval."
                indication = "ACE Inhibitor / Renoprotection & Blood Pressure"
            elif any(k in name_lower for k in ["spironolactone", "eplerenone"]):
                timing = "Morning"
                instructions = "Take with food in the morning. Avoid potassium supplements or salt substitutes unless explicitly monitored."
                indication = "Mineralocorticoid Receptor Antagonist / GDMT"
            elif any(k in name_lower for k in ["potassium chloride"]):
                timing = "Morning"
                instructions = "Take with meals and a full glass of water. Swallow whole; do not crush or chew extended-release formulations."
                indication = "Electrolyte Supplementation"
            elif any(k in name_lower for k in ["theophylline"]):
                timing = "Morning"
                instructions = "Take consistently in relation to meals. Avoid excessive caffeine."
                indication = "Bronchodilator / Airway Disease"
            elif any(k in name_lower for k in ["methotrexate"]):
                timing = "Weekly"
                instructions = "TAKE ONCE WEEKLY ONLY on designated day. Never take daily. Take prescribed folic acid on non-methotrexate days."
                indication = "Disease-Modifying Antirheumatic Drug (DMARD)"

            enriched_med = MedicationItem(
                name=med.name,
                dosage=med.dosage,
                frequency=med.frequency,
                route=med.route,
                duration=med.duration or "Ongoing",
                timing=timing,
                instructions=instructions,
                indication=indication
            )
            reconciled_list.append(enriched_med)

            # Frequency-aware schedule slot distribution
            is_weekly = "weekly" in freq_lower or "week" in freq_lower or "methotrexate" in name_lower
            is_prn = "prn" in freq_lower or "as needed" in freq_lower
            is_bid = any(b in freq_lower for b in ["twice daily", "twice a day", "bid", "q12h", "every 12 hours", "two times daily"])
            is_tid = any(t in freq_lower for t in ["three times daily", "tid", "q8h", "three times a day"])

            if is_weekly:
                schedule["Weekly / Non-Daily Administration"].append({
                    "name": enriched_med.name,
                    "dosage": enriched_med.dosage,
                    "frequency": enriched_med.frequency,
                    "dose_slot": "Weekly Administration (Designated Day Only)",
                    "instructions": enriched_med.instructions,
                    "indication": enriched_med.indication
                })
            elif is_prn:
                schedule["As Needed (PRN)"].append({
                    "name": enriched_med.name,
                    "dosage": enriched_med.dosage,
                    "frequency": enriched_med.frequency,
                    "dose_slot": "As Needed (PRN)",
                    "instructions": enriched_med.instructions,
                    "indication": enriched_med.indication
                })
            elif is_bid:
                # Dose 1: Morning
                schedule["Morning (08:00 AM)"].append({
                    "name": enriched_med.name,
                    "dosage": enriched_med.dosage,
                    "frequency": enriched_med.frequency,
                    "dose_slot": f"Dose 1: {enriched_med.dosage} - Morning (08:00 AM)",
                    "instructions": enriched_med.instructions,
                    "indication": enriched_med.indication
                })
                # Dose 2: Second daily dose (06:30 PM, or afternoon for diuretics)
                dose2_timing = "Late Afternoon (02:00 PM - 04:00 PM, timing to be confirmed)" if "furosemide" in name_lower else "Evening / Dinner (06:30 PM, timing to be confirmed)"
                schedule["Evening / Dinner (06:30 PM)"].append({
                    "name": enriched_med.name,
                    "dosage": enriched_med.dosage,
                    "frequency": enriched_med.frequency,
                    "dose_slot": f"Dose 2: {enriched_med.dosage} - Second daily dose ({dose2_timing})",
                    "instructions": enriched_med.instructions,
                    "indication": enriched_med.indication
                })
            elif is_tid:
                for slot_name, dose_num in [("Morning (08:00 AM)", 1), ("Afternoon / Lunch (12:30 PM)", 2), ("Evening / Dinner (06:30 PM)", 3)]:
                    schedule[slot_name].append({
                        "name": enriched_med.name,
                        "dosage": enriched_med.dosage,
                        "frequency": enriched_med.frequency,
                        "dose_slot": f"Dose {dose_num}: {enriched_med.dosage} - {slot_name.split()[0]}",
                        "instructions": enriched_med.instructions,
                        "indication": enriched_med.indication
                    })
            else:
                # Once Daily Schedule
                med_entry = {
                    "name": enriched_med.name,
                    "dosage": enriched_med.dosage,
                    "frequency": enriched_med.frequency,
                    "dose_slot": f"Dose 1: {enriched_med.dosage} - Once daily",
                    "instructions": enriched_med.instructions,
                    "indication": enriched_med.indication
                }
                if "bedtime" in timing.lower():
                    schedule["Bedtime (10:00 PM)"].append(med_entry)
                elif "evening" in timing.lower():
                    schedule["Evening / Dinner (06:30 PM)"].append(med_entry)
                elif "afternoon" in timing.lower() or "lunch" in timing.lower():
                    schedule["Afternoon / Lunch (12:30 PM)"].append(med_entry)
                else:
                    schedule["Morning (08:00 AM)"].append(med_entry)

        # Remove empty slots from final schedule mapping
        active_schedule = {k: v for k, v in schedule.items() if len(v) > 0}
        state.reconciled_medications = reconciled_list
        state.medication_schedule = active_schedule
        return state

    def _summarize_output(self, state: PatientRecordState) -> Dict[str, Any]:
        return {
            "reconciled_medications_count": len(state.reconciled_medications),
            "interactions_flagged_count": len(state.flagged_interactions),
            "critical_interactions_detected": state.has_critical_interactions,
            "interactions": [
                {
                    "pair": f"{i.drug_a} + {i.drug_b}",
                    "severity": i.severity,
                    "action": i.recommended_action
                }
                for i in state.flagged_interactions
            ]
        }
