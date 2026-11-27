"""
Medication Safety MCP Server.
Exposes pharmacology safety tools via the Model Context Protocol (MCP):
- check_drug_interactions: Identifies pairwise contraindicated, major, and moderate interactions.
- verify_maximum_dosage: Enforces FDA daily dose thresholds and weekly methotrexate rules.
- check_drug_lab_contraindications: Identifies active laboratory contraindications (e.g., hyperkalemia, renal impairment).
- generate_meal_timed_schedule: Generates food-adjusted administration schedule slots.
"""

import logging
from typing import List, Dict, Any, Optional
from mcp.server.fastmcp import FastMCP

from app.tools.interaction_check_tool import InteractionCheckTool
from app.guardrails.clinical_guardrails import clinical_guardrails

logger = logging.getLogger("mcp.medication_safety")
mcp = FastMCP("Medication Safety MCP Server")
_interaction_tool = InteractionCheckTool()

@mcp.tool()
def check_drug_interactions(medications: List[str], labs: Optional[Dict[str, float]] = None) -> List[Dict[str, Any]]:
    """
    Screens an inpatient discharge medication list for severe, major, or contraindicated drug interactions,
    incorporating serum laboratory values (e.g., serum potassium, eGFR).
    """
    logger.info(f"MCP Tool [check_drug_interactions] called for {len(medications)} medications")
    interactions = _interaction_tool.check_medication_list(medications, labs=labs or {})
    return [i.model_dump() for i in interactions]

@mcp.tool()
def verify_maximum_dosage(drug_name: str, dosage: str, frequency: str) -> Dict[str, Any]:
    """
    Checks if a prescribed drug dosage exceeds maximum recommended daily FDA safety thresholds
    or violates the weekly-only administration rule for antimetabolites (e.g., Methotrexate).
    """
    logger.info(f"MCP Tool [verify_maximum_dosage] called for {drug_name} {dosage} {frequency}")
    alerts = clinical_guardrails.check_dosage_safety(drug_name, dosage, frequency)
    return {
        "drug_name": drug_name,
        "dosage": dosage,
        "frequency": frequency,
        "is_safe": len(alerts) == 0,
        "safety_alerts": alerts
    }

@mcp.tool()
def check_drug_lab_contraindications(medications: List[str], potassium: Optional[float] = None, egfr: Optional[float] = None) -> List[Dict[str, Any]]:
    """
    Specifically checks for active lab-drug contraindications, including potassium-sparing agents
    in hyperkalemia and metformin in severe renal impairment.
    """
    labs = {}
    if potassium is not None:
        labs["potassium"] = potassium
    if egfr is not None:
        labs["egfr"] = egfr

    interactions = _interaction_tool.check_drug_lab_interactions(medications, labs)
    return [i.model_dump() for i in interactions]

@mcp.tool()
def generate_meal_timed_schedule(medications: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """
    Organizes medications into meal-adjusted, chronotherapeutic daily slots
    (Morning, Lunch, Dinner, Bedtime, PRN, or Special Weekly slot),
    strictly preserving twice-daily, three-times-daily, and once-daily dosing.
    """
    schedule: Dict[str, List[Dict[str, Any]]] = {
        "Morning (08:00 AM)": [],
        "Afternoon / Lunch (12:30 PM)": [],
        "Evening / Dinner (06:30 PM)": [],
        "Bedtime (10:00 PM)": [],
        "As Needed (PRN)": [],
        "Weekly / Non-Daily Administration (Special Caution)": []
    }

    for med in medications:
        name = med.get("name", "")
        freq = med.get("frequency", "daily")
        dosage = med.get("dosage", "As directed")
        name_lower = name.lower()
        freq_lower = freq.lower()

        is_weekly = "weekly" in freq_lower or "week" in freq_lower or "methotrexate" in name_lower
        is_prn = "prn" in freq_lower or "as needed" in freq_lower
        is_bid = any(b in freq_lower for b in ["twice daily", "twice a day", "bid", "q12h", "every 12 hours", "two times daily"])
        is_tid = any(t in freq_lower for t in ["three times daily", "tid", "q8h", "three times a day"])

        base_instructions = med.get("instructions", "Take as prescribed by physician.")
        base_indication = med.get("indication", "General Support")

        if is_weekly:
            schedule["Weekly / Non-Daily Administration (Special Caution)"].append({
                "name": name,
                "dosage": dosage,
                "frequency": freq,
                "dose_slot": "Weekly Administration (Designated Day Only)",
                "instructions": base_instructions,
                "indication": base_indication
            })
        elif is_prn:
            schedule["As Needed (PRN)"].append({
                "name": name,
                "dosage": dosage,
                "frequency": freq,
                "dose_slot": "As Needed (PRN)",
                "instructions": base_instructions,
                "indication": base_indication
            })
        elif is_bid:
            schedule["Morning (08:00 AM)"].append({
                "name": name,
                "dosage": dosage,
                "frequency": freq,
                "dose_slot": f"Dose 1: {dosage} - Morning (08:00 AM)",
                "instructions": base_instructions,
                "indication": base_indication
            })
            dose2_timing = "Late Afternoon (02:00 PM - 04:00 PM)" if "furosemide" in name_lower else "Evening / Dinner (06:30 PM, timing to be confirmed)"
            schedule["Evening / Dinner (06:30 PM)"].append({
                "name": name,
                "dosage": dosage,
                "frequency": freq,
                "dose_slot": f"Dose 2: {dosage} - Second daily dose ({dose2_timing})",
                "instructions": base_instructions,
                "indication": base_indication
            })
        elif is_tid:
            for slot_name, dose_num in [("Morning (08:00 AM)", 1), ("Afternoon / Lunch (12:30 PM)", 2), ("Evening / Dinner (06:30 PM)", 3)]:
                schedule[slot_name].append({
                    "name": name,
                    "dosage": dosage,
                    "frequency": freq,
                    "dose_slot": f"Dose {dose_num}: {dosage} - {slot_name.split()[0]}",
                    "instructions": base_instructions,
                    "indication": base_indication
                })
        else:
            entry = {
                "name": name,
                "dosage": dosage,
                "frequency": freq,
                "dose_slot": f"Dose 1: {dosage} - Once daily",
                "instructions": base_instructions,
                "indication": base_indication
            }
            if any(k in name_lower for k in ["statin", "atorvastatin", "simvastatin"]):
                schedule["Bedtime (10:00 PM)"].append(entry)
            elif any(k in name_lower for k in ["warfarin"]):
                schedule["Evening / Dinner (06:30 PM)"].append(entry)
            else:
                schedule["Morning (08:00 AM)"].append(entry)

    # Prune empty slots
    return {k: v for k, v in schedule.items() if len(v) > 0}

if __name__ == "__main__":
    mcp.run()
