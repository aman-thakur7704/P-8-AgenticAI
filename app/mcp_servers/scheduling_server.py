"""
Hospital Appointment Scheduling MCP Server.
Exposes EHR scheduling tools via Model Context Protocol (MCP):
- get_available_appointment_slots: Queries open appointment inventory by specialty and time window.
- book_appointment_slot: Transactionally reserves an open outpatient slot without double-booking.
- cancel_appointment_slot: Cancels a reservation and restores slot to open inventory.
All bookings explicitly indicate is_simulated: True to distinguish simulated test bookings from production EHR.
"""

import logging
from typing import List, Dict, Any, Optional
from mcp.server.fastmcp import FastMCP
from app.tools.availability_tool import AvailabilityTool

logger = logging.getLogger("mcp.scheduling")
mcp = FastMCP("Hospital Appointment Scheduling MCP Server")
_availability_tool = AvailabilityTool()

@mcp.tool()
def get_available_appointment_slots(specialty: str = "Primary Care / Internal Medicine", target_days: int = 7) -> List[Dict[str, Any]]:
    """
    Retrieves available (unbooked) outpatient appointment slots for a medical specialty
    around a specified timeframe.
    """
    logger.info(f"MCP Tool [get_available_appointment_slots] specialty='{specialty}', target_days={target_days}")
    slots = _availability_tool.get_available_slots(specialty=specialty, target_days_from_now=target_days)
    return slots

@mcp.tool()
def book_appointment_slot(
    specialty: str, 
    target_days: int = 7, 
    timeframe_recommended: str = "Within 7 days", 
    prep_instructions: str = "Bring discharge paperwork and medication list.",
    patient_name: str = "Inpatient"
) -> Dict[str, Any]:
    """
    Transactionally books an appointment slot in the hospital inventory,
    preventing duplicate bookings and returning booking confirmation with reservation reference.
    """
    logger.info(f"MCP Tool [book_appointment_slot] specialty='{specialty}', patient='{patient_name}'")
    slot = _availability_tool.book_slot(
        specialty=specialty,
        target_days=target_days,
        timeframe_recommended=timeframe_recommended,
        prep_instructions=prep_instructions,
        patient_name=patient_name
    )
    return {
        "status": "CONFIRMED",
        "slot": slot.model_dump(),
        "is_simulated": True,
        "note": "Simulated hospital scheduling transaction"
    }

@mcp.tool()
def cancel_appointment_slot(slot_id: str) -> Dict[str, Any]:
    """
    Cancels an appointment reservation and returns the slot back to available inventory.
    """
    logger.info(f"MCP Tool [cancel_appointment_slot] slot_id='{slot_id}'")
    return _availability_tool.cancel_slot(slot_id)

if __name__ == "__main__":
    mcp.run()
