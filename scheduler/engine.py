"""
Appointment scheduling and conflict management engine.
Handles booking, rescheduling, cancellation, and availability checking.
Critical for preventing double bookings and suggesting alternatives.
"""

import logging
from typing import List, Optional, Dict, Tuple
from datetime import datetime, timedelta
from sqlalchemy import create_engine, Column, String, DateTime, Integer, JSON, Boolean
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.exc import SQLAlchemyError
from enum import Enum

from utils.models import Appointment, AppointmentStatus, AvailabilitySlot, Doctor

logger = logging.getLogger(__name__)

Base = declarative_base()


# ============================================================================
# ORM Models
# ============================================================================

class AppointmentRecord(Base):
    """ORM model for appointments"""
    __tablename__ = "appointments"

    id = Column(String(36), primary_key=True)
    patient_id = Column(String(36), nullable=False, index=True)
    doctor_id = Column(String(36), nullable=False)
    hospital_id = Column(String(36), nullable=False)
    appointment_date = Column(DateTime, nullable=False)
    duration_minutes = Column(Integer, default=30)
    status = Column(String(20), default="pending")
    notes = Column(String(500))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)
    cancelled_at = Column(DateTime)
    cancelled_reason = Column(String(200))


class DoctorRecord(Base):
    """ORM model for doctors"""
    __tablename__ = "doctors"

    id = Column(String(36), primary_key=True)
    name = Column(String(100), nullable=False)
    specialization = Column(String(100), nullable=False)
    hospital_id = Column(String(36), nullable=False)
    available_hours = Column(JSON)  # {"Monday": ["09:00", "10:00", ...], ...}
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class AvailabilitySlotRecord(Base):
    """ORM model for availability slots"""
    __tablename__ = "availability_slots"

    id = Column(String(36), primary_key=True)
    doctor_id = Column(String(36), nullable=False, index=True)
    hospital_id = Column(String(36), nullable=False)
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    is_available = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


# ============================================================================
# Scheduling Engine
# ============================================================================

class SchedulingEngine:
    """
    Core scheduling engine for appointment management.
    Implements conflict detection, availability checking, and suggestions.
    """

    def __init__(self, database_url: str):
        self.engine = create_engine(database_url, pool_size=20, max_overflow=10)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.ADVANCE_BOOKING_DAYS = 90
        self.SLOT_DURATION_MINUTES = 30
        logger.info("Scheduling engine initialized")

    def _create_session(self):
        """Create database session"""
        return self.Session()

    async def book_appointment(
        self,
        patient_id: str,
        doctor_id: str,
        hospital_id: str,
        appointment_date: datetime,
        notes: Optional[str] = None,
    ) -> Tuple[bool, Optional[Appointment], str]:
        """
        Book an appointment with conflict checking.

        Returns:
            Tuple of (success, appointment, message)
        """
        session = self._create_session()
        try:
            # Validation
            is_valid, error = await self._validate_booking(
                patient_id, doctor_id, hospital_id, appointment_date
            )

            if not is_valid:
                return False, None, error

            # Check for conflicts
            conflict = await self._check_conflict(doctor_id, appointment_date)
            if conflict:
                return False, None, f"Slot already booked. Try alternative times."

            # Create appointment
            appointment = Appointment(
                patient_id=patient_id,
                doctor_id=doctor_id,
                hospital_id=hospital_id,
                appointment_date=appointment_date,
                status=AppointmentStatus.CONFIRMED,
                notes=notes,
            )

            record = AppointmentRecord(
                id=appointment.id,
                patient_id=appointment.patient_id,
                doctor_id=appointment.doctor_id,
                hospital_id=appointment.hospital_id,
                appointment_date=appointment.appointment_date,
                status=AppointmentStatus.CONFIRMED.value,
                notes=notes,
            )

            session.add(record)
            session.commit()

            logger.info(f"Appointment booked: {appointment.id} for patient {patient_id}")
            return True, appointment, "Appointment confirmed successfully!"

        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Database error during booking: {e}")
            return False, None, "Failed to book appointment. Try again."
        finally:
            session.close()

    async def reschedule_appointment(
        self,
        appointment_id: str,
        new_date: datetime,
    ) -> Tuple[bool, Optional[Appointment], str]:
        """Reschedule an existing appointment"""
        session = self._create_session()
        try:
            appointment_record = session.query(AppointmentRecord).filter_by(
                id=appointment_id
            ).first()

            if not appointment_record:
                return False, None, "Appointment not found"

            # Check new date
            is_valid, error = await self._validate_booking(
                appointment_record.patient_id,
                appointment_record.doctor_id,
                appointment_record.hospital_id,
                new_date,
            )

            if not is_valid:
                return False, None, error

            # Check for conflicts on new date
            conflict = await self._check_conflict(
                appointment_record.doctor_id, new_date, exclude_id=appointment_id
            )

            if conflict:
                return False, None, "New slot is already booked"

            # Update
            appointment_record.appointment_date = new_date
            appointment_record.status = AppointmentStatus.RESCHEDULED.value
            appointment_record.updated_at = datetime.utcnow()

            session.commit()

            logger.info(f"Appointment {appointment_id} rescheduled to {new_date}")

            appointment = Appointment(
                id=appointment_record.id,
                patient_id=appointment_record.patient_id,
                doctor_id=appointment_record.doctor_id,
                hospital_id=appointment_record.hospital_id,
                appointment_date=appointment_record.appointment_date,
                status=AppointmentStatus.RESCHEDULED,
            )

            return True, appointment, "Appointment rescheduled successfully!"

        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error rescheduling appointment: {e}")
            return False, None, "Failed to reschedule"
        finally:
            session.close()

    async def cancel_appointment(
        self, appointment_id: str, reason: Optional[str] = None
    ) -> Tuple[bool, str]:
        """Cancel an appointment"""
        session = self._create_session()
        try:
            appointment_record = session.query(AppointmentRecord).filter_by(
                id=appointment_id
            ).first()

            if not appointment_record:
                return False, "Appointment not found"

            if appointment_record.status == AppointmentStatus.CANCELLED.value:
                return False, "Appointment already cancelled"

            appointment_record.status = AppointmentStatus.CANCELLED.value
            appointment_record.cancelled_at = datetime.utcnow()
            appointment_record.cancelled_reason = reason
            appointment_record.updated_at = datetime.utcnow()

            session.commit()
            logger.info(f"Appointment {appointment_id} cancelled")
            return True, "Appointment cancelled successfully"

        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error cancelling appointment: {e}")
            return False, "Failed to cancel appointment"
        finally:
            session.close()

    async def check_availability(
        self, doctor_id: str, date_range_days: int = 7
    ) -> List[AvailabilitySlot]:
        """
        Get available slots for a doctor in next N days.
        """
        session = self._create_session()
        try:
            now = datetime.utcnow()
            end_date = now + timedelta(days=date_range_days)

            # Get doctor info
            doctor = session.query(DoctorRecord).filter_by(id=doctor_id).first()
            if not doctor:
                logger.warning(f"Doctor {doctor_id} not found")
                return []

            available_slots = []
            current_date = now.replace(hour=0, minute=0, second=0, microsecond=0)

            # Generate slots for each day
            while current_date <= end_date:
                day_name = current_date.strftime("%A")

                # Check if doctor works this day
                if doctor.available_hours and day_name in doctor.available_hours:
                    hours = doctor.available_hours[day_name]

                    for hour_str in hours:
                        hour, minute = map(int, hour_str.split(":"))
                        slot_start = current_date.replace(hour=hour, minute=minute)

                        # Don't offer past slots
                        if slot_start <= now:
                            continue

                        slot_end = slot_start + timedelta(minutes=self.SLOT_DURATION_MINUTES)

                        # Check for conflicts
                        conflict = await self._check_conflict(doctor_id, slot_start)
                        if not conflict:
                            slot = AvailabilitySlot(
                                doctor_id=doctor_id,
                                hospital_id=doctor.hospital_id,
                                start_time=slot_start,
                                end_time=slot_end,
                                is_available=True,
                            )
                            available_slots.append(slot)

                current_date += timedelta(days=1)

            logger.debug(f"Found {len(available_slots)} available slots for doctor {doctor_id}")
            return available_slots

        except Exception as e:
            logger.error(f"Error checking availability: {e}")
            return []
        finally:
            session.close()

    async def suggest_alternatives(
        self,
        doctor_id: str,
        preferred_date: datetime,
        hours_before: int = 24,
        hours_after: int = 24,
    ) -> List[AvailabilitySlot]:
        """
        Suggest alternative slots around preferred date.
        """
        session = self._create_session()
        try:
            search_start = preferred_date - timedelta(hours=hours_before)
            search_end = preferred_date + timedelta(hours=hours_after)

            all_slots = await self.check_availability(doctor_id, 30)
            alternatives = [
                s for s in all_slots
                if search_start <= s.start_time <= search_end
            ]

            # Sort by closeness to preferred date
            alternatives.sort(
                key=lambda s: abs((s.start_time - preferred_date).total_seconds())
            )

            return alternatives[:5]  # Top 5 alternatives

        except Exception as e:
            logger.error(f"Error suggesting alternatives: {e}")
            return []
        finally:
            session.close()

    async def get_patient_appointments(
        self, patient_id: str, status: Optional[AppointmentStatus] = None
    ) -> List[Appointment]:
        """Get appointments for a patient"""
        session = self._create_session()
        try:
            query = session.query(AppointmentRecord).filter_by(patient_id=patient_id)

            if status:
                query = query.filter_by(status=status.value)

            records = query.all()
            appointments = [
                Appointment(
                    id=r.id,
                    patient_id=r.patient_id,
                    doctor_id=r.doctor_id,
                    hospital_id=r.hospital_id,
                    appointment_date=r.appointment_date,
                    status=AppointmentStatus(r.status),
                )
                for r in records
            ]

            return appointments

        except Exception as e:
            logger.error(f"Error fetching patient appointments: {e}")
            return []
        finally:
            session.close()

    # ========================================================================
    # Private Helper Methods
    # ========================================================================

    async def _validate_booking(
        self,
        patient_id: str,
        doctor_id: str,
        hospital_id: str,
        appointment_date: datetime,
    ) -> Tuple[bool, str]:
        """Validate booking parameters"""

        # Check if date is in the past
        if appointment_date <= datetime.utcnow():
            return False, "Cannot book appointment in the past"

        # Check advance booking limit
        max_advance = datetime.utcnow() + timedelta(days=self.ADVANCE_BOOKING_DAYS)
        if appointment_date > max_advance:
            return False, f"Can only book up to {self.ADVANCE_BOOKING_DAYS} days in advance"

        # Check patient exists (simplified)
        if not patient_id:
            return False, "Invalid patient"

        # Check doctor exists
        session = self._create_session()
        doctor = session.query(DoctorRecord).filter_by(id=doctor_id).first()
        session.close()

        if not doctor or not doctor.is_active:
            return False, "Doctor not available"

        return True, ""

    async def _check_conflict(
        self,
        doctor_id: str,
        appointment_date: datetime,
        exclude_id: Optional[str] = None,
    ) -> bool:
        """Check if slot is already booked"""
        session = self._create_session()
        try:
            slot_end = appointment_date + timedelta(minutes=self.SLOT_DURATION_MINUTES)

            query = session.query(AppointmentRecord).filter(
                AppointmentRecord.doctor_id == doctor_id,
                AppointmentRecord.status.in_([
                    AppointmentStatus.CONFIRMED.value,
                    AppointmentStatus.RESCHEDULED.value,
                ]),
                AppointmentRecord.appointment_date >= appointment_date - timedelta(minutes=30),
                AppointmentRecord.appointment_date < slot_end,
            )

            if exclude_id:
                query = query.filter(AppointmentRecord.id != exclude_id)

            conflict = query.first()
            return conflict is not None

        except Exception as e:
            logger.error(f"Error checking conflict: {e}")
            return False
        finally:
            session.close()
