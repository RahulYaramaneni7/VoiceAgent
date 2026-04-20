"""
Database seeding script for development and testing.
Creates sample doctors, patients, and availability data.
"""

import sys
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, '/app')

from scheduler.engine import Base, DoctorRecord, AppointmentRecord
from memory.manager import PersistentMemoryManager
from utils.models import Language, PersistentMemory, PatientProfile


def seed_database(database_url: str):
    """Seed database with sample data"""

    print("🌱 Seeding database...")

    # Create engine
    engine = create_engine(database_url)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    try:
        # Sample Doctors
        doctors = [
            {
                "id": "doc_cardio_001",
                "name": "Dr. Rajesh Sharma",
                "specialization": "Cardiology",
                "hospital_id": "hosp_apollo",
                "available_hours": {
                    "Monday": ["09:00", "10:00", "14:00", "15:00"],
                    "Tuesday": ["09:00", "10:00", "14:00", "15:00"],
                    "Wednesday": ["09:00", "10:00", "14:00", "15:00"],
                    "Thursday": ["09:00", "10:00", "14:00", "15:00"],
                    "Friday": ["09:00", "10:00", "14:00", "15:00"],
                    "Saturday": ["10:00", "11:00"],
                },
            },
            {
                "id": "doc_derm_001",
                "name": "Dr. Priya Patel",
                "specialization": "Dermatology",
                "hospital_id": "hosp_apollo",
                "available_hours": {
                    "Monday": ["10:00", "11:00", "15:00", "16:00"],
                    "Wednesday": ["10:00", "11:00", "15:00", "16:00"],
                    "Friday": ["10:00", "11:00", "15:00", "16:00"],
                    "Saturday": ["11:00", "12:00"],
                },
            },
            {
                "id": "doc_ortho_001",
                "name": "Dr. Vikram Singh",
                "specialization": "Orthopedics",
                "hospital_id": "hosp_fortis",
                "available_hours": {
                    "Tuesday": ["09:00", "10:00", "14:00"],
                    "Thursday": ["09:00", "10:00", "14:00"],
                    "Saturday": ["10:00", "11:00", "12:00"],
                },
            },
        ]

        for doctor_data in doctors:
            existing = session.query(DoctorRecord).filter_by(id=doctor_data["id"]).first()
            if not existing:
                doctor = DoctorRecord(**doctor_data)
                session.add(doctor)
                print(f"  ✓ Added doctor: {doctor_data['name']}")

        session.commit()

        # Sample Patients with Persistent Memory
        patients = [
            {
                "patient_id": "patient_001",
                "name": "Amit Kumar",
                "phone": "9876543210",
                "email": "amit@example.com",
                "preferred_language": Language.HINDI,
            },
            {
                "patient_id": "patient_002",
                "name": "Priya Nair",
                "phone": "9876543211",
                "email": "priya@example.com",
                "preferred_language": Language.TAMIL,
            },
            {
                "patient_id": "patient_003",
                "name": "John Smith",
                "phone": "9876543212",
                "email": "john@example.com",
                "preferred_language": Language.ENGLISH,
            },
        ]

        persistent_manager = PersistentMemoryManager(database_url)

        for patient_data in patients:
            memory = PersistentMemory(
                patient_id=patient_data["patient_id"],
                preferred_language=patient_data["preferred_language"],
                preferred_doctors=["doc_cardio_001"],
                preferred_hospitals=["hosp_apollo"],
            )

            # Save memory
            import asyncio
            asyncio.run(persistent_manager.save_memory(memory))
            print(f"  ✓ Created patient: {patient_data['name']}")

        print("\n✓ Database seeded successfully!")

    except Exception as e:
        print(f"❌ Error seeding database: {e}")
        session.rollback()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    import os

    database_url = os.getenv(
        "DATABASE_URL",
        "postgresql://postgres:postgres@localhost:5432/voice_agent_db"
    )

    seed_database(database_url)
