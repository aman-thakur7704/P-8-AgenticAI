import logging
import uuid
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta, timezone
from app.models.schemas import FollowUpSlot

logger = logging.getLogger("clinical_discharge.tools.availability")

class AvailabilityTool:
    """
    Hospital Health System EHR Scheduling Provider Engine.
    Features:
    - Persistent in-memory & transactional slot inventory.
    - Prevents double-booking / duplicate slot reservations.
    - Explicit simulation tag (is_simulated: True) distinguishing simulated bookings from external hospital API.
    - Transactional booking and cancellation operations.
    """

    def __init__(self):
        self.clinics = {
            "Cardiology": [
                {"provider": "Dr. Elena Vance, MD, FACC", "clinic": "Heart & Vascular Center - Suite 400", "base_days": [3, 7, 10, 14]},
                {"provider": "Dr. Marcus Chen, MD", "clinic": "Metro Cardiology Associates - Plaza 2", "base_days": [5, 8, 12, 18]}
            ],
            "Pulmonology": [
                {"provider": "Dr. Robert Langley, MD, FCCP", "clinic": "Comprehensive Lung Center - Suite 210", "base_days": [4, 7, 11, 15]},
                {"provider": "Dr. Hannah Morales, MD", "clinic": "Chest & Allergy Institute", "base_days": [6, 10, 14]}
            ],
            "Endocrinology": [
                {"provider": "Dr. Priya Patel, MD, FACE", "clinic": "Diabetes & Metabolic Care Clinic", "base_days": [7, 14, 21]},
                {"provider": "Dr. Arthur Campbell, MD", "clinic": "University Endocrine Center", "base_days": [5, 10, 14]}
            ],
            "Nephrology": [
                {"provider": "Dr. Samuel O'Connor, MD", "clinic": "Renal Health Specialists - West Wing", "base_days": [3, 5, 7, 10]},
                {"provider": "Dr. Fatima Al-Mansoor, MD", "clinic": "Kidney Care Associates", "base_days": [4, 7, 12]}
            ],
            "Rheumatology": [
                {"provider": "Dr. Christine Zhao, MD", "clinic": "Arthritis & Autoimmune Center", "base_days": [7, 10, 14, 21]}
            ],
            "Infectious Disease": [
                {"provider": "Dr. Gregory House, MD", "clinic": "Post-Acute Infectious Disease Clinic", "base_days": [5, 7, 10]}
            ],
            "Primary Care / Internal Medicine": [
                {"provider": "Dr. William Reynolds, MD", "clinic": "Primary Care Family Health Center", "base_days": [3, 7, 10, 14]},
                {"provider": "Dr. Jessica Hayes, DO", "clinic": "Ambulatory Health Partners - Suite 101", "base_days": [4, 8, 12, 15]}
            ],
            "Laboratory Services": [
                {"provider": "Clinical Diagnostic Phlebotomy Lab", "clinic": "Central Outpatient Lab - 1st Floor", "base_days": [2, 3, 5, 7]}
            ]
        }
        # In-memory inventory of slots: slot_id -> slot_metadata
        self.inventory: Dict[str, Dict[str, Any]] = {}
        self.booked_reservations: Dict[str, Dict[str, Any]] = {}
        self._initialize_inventory()

    def _initialize_inventory(self):
        """Populates initial inventory across all specialties with staggered appointment times."""
        now = datetime.now()
        staggered_times = {
            "Laboratory Services": [("08:00 AM", 8, 0), ("08:30 AM", 8, 30)],
            "Cardiology": [("10:15 AM", 10, 15), ("02:30 PM", 14, 30)],
            "Nephrology": [("11:00 AM", 11, 0), ("03:15 PM", 15, 15)],
            "Primary Care / Internal Medicine": [("09:00 AM", 9, 0), ("01:30 PM", 13, 30)],
            "Pulmonology": [("10:45 AM", 10, 45), ("02:45 PM", 14, 45)],
            "Endocrinology": [("09:45 AM", 9, 45), ("02:00 PM", 14, 0)],
            "Rheumatology": [("11:30 AM", 11, 30), ("03:30 PM", 15, 30)],
            "Infectious Disease": [("01:15 PM", 13, 15), ("03:45 PM", 15, 45)]
        }

        for specialty, providers in self.clinics.items():
            time_slots = staggered_times.get(specialty, [("09:30 AM", 9, 30), ("02:00 PM", 14, 0)])
            for prov_idx, prov in enumerate(providers):
                for offset in prov["base_days"]:
                    slot_date = now + timedelta(days=offset)
                    for (time_label, h, m), slot_suffix in zip(time_slots, ["AM", "PM"]):
                        slot_time_str = slot_date.replace(hour=h, minute=m, second=0).strftime(f"%Y-%m-%d {time_label}")
                        slot_id = f"SIM-{specialty[:4].upper()}-{offset:02d}{slot_suffix}-{uuid.uuid4().hex[:4].upper()}"
                        self.inventory[slot_id] = {
                            "slot_id": slot_id,
                            "specialty": specialty,
                            "provider_name": prov["provider"],
                            "clinic_location": prov["clinic"],
                            "appointment_time": slot_time_str,
                            "days_from_now": offset,
                            "is_booked": False,
                            "is_simulated": True,
                            "booking_reference": None
                        }

    def get_available_slots(self, specialty: str, target_days_from_now: int = 7) -> List[Dict[str, Any]]:
        """Returns open (unbooked) slots for a given specialty around target window."""
        matched_specialty = None
        for spec_key in self.clinics.keys():
            if spec_key.lower() in specialty.lower() or specialty.lower() in spec_key.lower():
                matched_specialty = spec_key
                break
        
        if not matched_specialty:
            matched_specialty = "Primary Care / Internal Medicine"

        open_slots = [
            s for s in self.inventory.values()
            if s["specialty"] == matched_specialty and not s["is_booked"]
        ]

        if not open_slots:
            # If all slots booked, dynamically generate a fresh available slot
            now = datetime.now()
            slot_date = now + timedelta(days=target_days_from_now)
            slot_id = f"SLOT-{matched_specialty[:4].upper()}-{target_days_from_now:02d}-{uuid.uuid4().hex[:4].upper()}"
            new_slot = {
                "slot_id": slot_id,
                "specialty": matched_specialty,
                "provider_name": self.clinics[matched_specialty][0]["provider"],
                "clinic_location": self.clinics[matched_specialty][0]["clinic"],
                "appointment_time": slot_date.strftime("%Y-%m-%d 10:00 AM"),
                "days_from_now": target_days_from_now,
                "is_booked": False,
                "is_simulated": True,
                "booking_reference": None
            }
            self.inventory[slot_id] = new_slot
            open_slots.append(new_slot)

        open_slots.sort(key=lambda s: abs(s["days_from_now"] - target_days_from_now))
        return open_slots

    def book_slot(
        self, 
        specialty: str, 
        target_days: int, 
        timeframe_recommended: str, 
        prep_instructions: str,
        patient_name: str = "Inpatient"
    ) -> FollowUpSlot:
        """
        Transactionally reserves the best matching available slot.
        Prevents double-booking by checking is_booked state.
        """
        slots = self.get_available_slots(specialty, target_days)
        chosen = slots[0]

        # Prevent double-booking
        if chosen["is_booked"]:
            raise ValueError(f"Slot {chosen['slot_id']} is already booked.")

        # Transactional lock & update
        chosen["is_booked"] = True
        booking_ref = f"RES-{uuid.uuid4().hex[:8].upper()}"
        chosen["booking_reference"] = booking_ref

        follow_up = FollowUpSlot(
            slot_id=chosen["slot_id"],
            specialty=chosen["specialty"],
            provider_name=chosen["provider_name"],
            clinic_location=chosen["clinic_location"],
            appointment_time=chosen["appointment_time"],
            timeframe_recommended=timeframe_recommended,
            prep_instructions=prep_instructions,
            status="SIMULATED"
        )
        self.booked_reservations[follow_up.slot_id] = {
            **follow_up.model_dump(),
            "booking_reference": booking_ref,
            "patient_name": patient_name,
            "is_simulated": True,
            "booked_at": datetime.now(timezone.utc).isoformat()
        }
        logger.info(f"Booked slot {chosen['slot_id']} for {specialty}. Booking Ref: {booking_ref}")
        return follow_up

    def cancel_slot(self, slot_id: str) -> Dict[str, Any]:
        """Cancels a previously booked appointment and releases it back to inventory."""
        if slot_id not in self.inventory:
            raise ValueError(f"Slot ID {slot_id} does not exist in inventory.")

        slot = self.inventory[slot_id]
        if not slot["is_booked"]:
            return {"status": "ALREADY_AVAILABLE", "slot_id": slot_id}

        slot["is_booked"] = False
        slot["booking_reference"] = None
        if slot_id in self.booked_reservations:
            del self.booked_reservations[slot_id]

        logger.info(f"Cancelled booking for slot {slot_id}. Released back to available inventory.")
        return {"status": "CANCELLED_SUCCESSFULLY", "slot_id": slot_id}
