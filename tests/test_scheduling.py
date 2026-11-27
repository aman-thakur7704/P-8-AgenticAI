import pytest
from app.tools.availability_tool import AvailabilityTool

def test_scheduling_inventory_and_duplicate_prevention():
    tool = AvailabilityTool()
    slots = tool.get_available_slots("Cardiology", target_days_from_now=7)
    assert len(slots) > 0
    first_slot = slots[0]
    slot_id = first_slot["slot_id"]

    # Book slot
    booking = tool.book_slot(
        specialty="Cardiology",
        target_days=7,
        timeframe_recommended="Within 7 days",
        prep_instructions="Bring discharge medications",
        patient_name="John Doe"
    )
    assert booking.status in ["SIMULATED", "CONFIRMED"]
    assert tool.inventory[booking.slot_id]["is_booked"] is True
    assert tool.inventory[booking.slot_id]["is_simulated"] is True

    # Attempt to book exact slot again should not return it as available
    remaining_slots = tool.get_available_slots("Cardiology", target_days_from_now=7)
    assert not any(s["slot_id"] == booking.slot_id for s in remaining_slots)

    # Cancel reservation
    cancel_res = tool.cancel_slot(booking.slot_id)
    assert cancel_res["status"] == "CANCELLED_SUCCESSFULLY"
    assert tool.inventory[booking.slot_id]["is_booked"] is False
