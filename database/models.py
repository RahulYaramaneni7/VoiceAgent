"""
Database models for the voice AI agent.
"""

from sqlalchemy import Column, String, DateTime, Integer, Float, Boolean, Text, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime
from database.config import Base


class Patient(Base):
    """Patient model."""
    __tablename__ = "patients"
    
    id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    phone = Column(String, unique=True, nullable=False, index=True)
    email = Column(String, unique=True, nullable=True)
    preferred_language = Column(String, default="en")  # en, hi, ta
    preferred_hospital = Column(String, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    appointments = relationship("Appointment", back_populates="patient")
    conversation_history = relationship("ConversationHistory", back_populates="patient")


class Doctor(Base):
    """Doctor model."""
    __tablename__ = "doctors"
    
    id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    specialization = Column(String, nullable=False, index=True)  # Cardiologist, Dermatologist, etc.
    hospital = Column(String, nullable=False)
    phone = Column(String, nullable=False)
    rating = Column(Float, default=4.5)
    is_active = Column(Boolean, default=True)
    
    # Relationships
    appointments = relationship("Appointment", back_populates="doctor")
    availability = relationship("DoctorAvailability", back_populates="doctor")


class DoctorAvailability(Base):
    """Doctor availability schedule."""
    __tablename__ = "doctor_availability"
    
    id = Column(String, primary_key=True, index=True)
    doctor_id = Column(String, ForeignKey("doctors.id"), nullable=False)
    date = Column(String, nullable=False)  # YYYY-MM-DD
    start_time = Column(String, nullable=False)  # HH:MM
    end_time = Column(String, nullable=False)  # HH:MM
    slot_duration = Column(Integer, default=30)  # in minutes
    max_patients = Column(Integer, default=10)
    
    # Relationships
    doctor = relationship("Doctor", back_populates="availability")


class Appointment(Base):
    """Appointment model."""
    __tablename__ = "appointments"
    
    id = Column(String, primary_key=True, index=True)
    patient_id = Column(String, ForeignKey("patients.id"), nullable=False)
    doctor_id = Column(String, ForeignKey("doctors.id"), nullable=False)
    date = Column(String, nullable=False)  # YYYY-MM-DD
    time = Column(String, nullable=False)  # HH:MM
    status = Column(String, default="confirmed")  # confirmed, cancelled, rescheduled, completed
    notes = Column(Text, nullable=True)
    reminder_sent = Column(Boolean, default=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    patient = relationship("Patient", back_populates="appointments")
    doctor = relationship("Doctor", back_populates="appointments")


class ConversationHistory(Base):
    """Conversation history for context tracking."""
    __tablename__ = "conversation_history"
    
    id = Column(String, primary_key=True, index=True)
    patient_id = Column(String, ForeignKey("patients.id"), nullable=False)
    session_id = Column(String, nullable=False, index=True)
    message_type = Column(String)  # user, agent
    language = Column(String, default="en")
    text = Column(Text, nullable=False)
    intent = Column(String, nullable=True)  # book, cancel, reschedule, query
    created_at = Column(DateTime, server_default=func.now())
    
    # Relationships
    patient = relationship("Patient", back_populates="conversation_history")
