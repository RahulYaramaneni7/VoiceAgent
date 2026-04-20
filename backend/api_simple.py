"""
Simplified FastAPI server for testing (without database/Redis)
"""

import logging
import json
import uuid
from typing import List
from datetime import datetime, timedelta
from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Real-Time Voice AI Agent",
    description="Clinical Appointment Booking via Voice",
    version="1.0.0",
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mock data
DOCTORS = {
    "doc_cardio_001": {"name": "Dr. Sharma", "specialty": "Cardiologist"},
    "doc_derm_001": {"name": "Dr. Patel", "specialty": "Dermatologist"},
    "doc_general_001": {"name": "Dr. Kumar", "specialty": "General Physician"},
    "doc_ortho_001": {"name": "Dr. Singh", "specialty": "Orthopedic"},
    "doc_pedia_001": {"name": "Dr. Gupta", "specialty": "Pediatrician"},
}

APPOINTMENTS = {
    "patient_123": [
        {
            "id": 1,
            "doctor_id": "doc_cardio_001",
            "doctor_name": "Dr. Sharma",
            "specialty": "Cardiology",
            "date": "2026-04-25",
            "time": "10:00",
            "status": "confirmed",
        },
    ],
    "patient_456": [
        {
            "id": 2,
            "doctor_id": "doc_derm_001",
            "doctor_name": "Dr. Patel",
            "specialty": "Dermatology",
            "date": "2026-04-28",
            "time": "14:30",
            "status": "confirmed",
        },
    ],
}

CALL_METRICS = {
    "total_calls": 12,
    "successful_calls": 11,
    "failed_calls": 1,
    "avg_latency_ms": 312,
    "min_latency_ms": 245,
    "max_latency_ms": 398,
    "calls_below_target": 11,
    "target_achievement_rate": 91.67,
    "per_stage": {
        "stt": 85,
        "language_detection": 12,
        "agent_reasoning": 156,
        "tts": 78,
        "network": 25,
    },
    "languages": {
        "english": 8,
        "hindi": 3,
        "tamil": 1,
    },
}


# ============================================================================
# HTTP Endpoints
# ============================================================================

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Voice AI Agent API",
        "docs": "http://localhost:8000/docs",
        "health": "http://localhost:8000/health",
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0",
        "services": {
            "api": "running",
            "database": "optional (not required)",
            "redis": "optional (not required)",
        },
    }


@app.get("/metrics")
async def get_metrics():
    """Get system metrics"""
    return {
        **CALL_METRICS,
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.get("/appointments/{patient_id}")
async def get_patient_appointments(patient_id: str):
    """Get appointments for a patient"""
    appointments = APPOINTMENTS.get(patient_id, [])
    
    return {
        "patient_id": patient_id,
        "total": len(appointments),
        "appointments": appointments,
    }


@app.get("/availability/{doctor_id}")
async def check_doctor_availability(doctor_id: str, days: int = 7):
    """Check doctor availability"""
    
    if doctor_id not in DOCTORS:
        return {
            "error": "Doctor not found",
            "available_doctors": list(DOCTORS.keys()),
        }
    
    doctor = DOCTORS[doctor_id]
    
    # Generate mock availability slots
    slots = []
    current_date = datetime.now().date()
    
    for day_offset in range(1, days + 1):
        date = current_date + timedelta(days=day_offset)
        
        # Skip weekends
        if date.weekday() >= 5:
            continue
        
        # Morning slots
        for hour in range(9, 12):
            slots.append({
                "date": date.isoformat(),
                "time": f"{hour:02d}:00",
                "available": hour != 10 or day_offset % 2 == 0,  # Mock some booked slots
            })
        
        # Afternoon slots
        for hour in range(14, 17):
            slots.append({
                "date": date.isoformat(),
                "time": f"{hour:02d}:00",
                "available": hour != 14 or day_offset % 3 == 0,  # Mock some booked slots
            })
    
    return {
        "doctor_id": doctor_id,
        "doctor_name": doctor["name"],
        "specialty": doctor["specialty"],
        "available_slots": slots[:14],  # Return first 14 slots
    }


@app.get("/doctors")
async def get_all_doctors():
    """Get all available doctors"""
    return {
        "total": len(DOCTORS),
        "doctors": [
            {
                "id": doc_id,
                "name": doc["name"],
                "specialty": doc["specialty"],
            }
            for doc_id, doc in DOCTORS.items()
        ],
    }


@app.post("/appointments/book")
async def book_appointment(
    patient_id: str,
    doctor_id: str,
    date: str,
    time: str,
):
    """Book an appointment"""
    
    if doctor_id not in DOCTORS:
        return {"error": "Doctor not found"}
    
    doctor = DOCTORS[doctor_id]
    
    # Create appointment
    appointment = {
        "id": len(APPOINTMENTS.get(patient_id, [])) + 1,
        "doctor_id": doctor_id,
        "doctor_name": doctor["name"],
        "specialty": doctor["specialty"],
        "date": date,
        "time": time,
        "status": "confirmed",
    }
    
    # Store appointment
    if patient_id not in APPOINTMENTS:
        APPOINTMENTS[patient_id] = []
    APPOINTMENTS[patient_id].append(appointment)
    
    return {
        "success": True,
        "message": f"Appointment booked with {doctor['name']} on {date} at {time}",
        "appointment": appointment,
    }


@app.post("/appointments/cancel")
async def cancel_appointment(
    patient_id: str,
    appointment_id: int,
):
    """Cancel an appointment"""
    
    if patient_id not in APPOINTMENTS:
        return {"error": "Patient not found"}
    
    for apt in APPOINTMENTS[patient_id]:
        if apt["id"] == appointment_id:
            apt["status"] = "cancelled"
            return {
                "success": True,
                "message": "Appointment cancelled",
                "appointment": apt,
            }
    
    return {"error": "Appointment not found"}


@app.get("/call-logs")
async def get_call_logs(limit: int = 10):
    """Get recent call logs"""
    return {
        "total_calls": CALL_METRICS["total_calls"],
        "recent_calls": [
            {
                "call_id": "call_001",
                "patient_id": "patient_123",
                "timestamp": (datetime.utcnow() - timedelta(hours=2)).isoformat(),
                "duration_seconds": 45,
                "language": "english",
                "status": "completed",
                "latency_ms": 312,
            },
            {
                "call_id": "call_002",
                "patient_id": "patient_456",
                "timestamp": (datetime.utcnow() - timedelta(hours=1)).isoformat(),
                "duration_seconds": 38,
                "language": "hindi",
                "status": "completed",
                "latency_ms": 298,
            },
        ][:limit],
    }


# ============================================================================
# Info Endpoints
# ============================================================================

@app.get("/info")
async def get_info():
    """Get system information"""
    return {
        "system": "Real-Time Voice AI Agent",
        "version": "1.0.0",
        "features": [
            "Real-time voice communication",
            "Multilingual support (English, Hindi, Tamil)",
            "Appointment booking and management",
            "Doctor availability checking",
            "AI-powered reasoning",
            "Performance metrics tracking",
        ],
        "endpoints": {
            "health": "/health",
            "metrics": "/metrics",
            "appointments": "/appointments/{patient_id}",
            "availability": "/availability/{doctor_id}",
            "doctors": "/doctors",
            "book": "/appointments/book",
            "cancel": "/appointments/cancel",
            "call_logs": "/call-logs",
            "seed": "/seed-data",
        },
        "docs": "http://localhost:8000/docs",
    }


@app.post("/seed-data")
async def seed_data():
    """Add sample data for testing"""
    # Add sample patients with appointments
    sample_data = {
        "patient_124": [
            {
                "id": 10,
                "doctor_id": "doc_cardio_001",
                "doctor_name": "Dr. Sharma",
                "specialty": "Cardiology",
                "date": "2026-04-25",
                "time": "11:00",
                "status": "confirmed",
            },
            {
                "id": 11,
                "doctor_id": "doc_derm_001",
                "doctor_name": "Dr. Patel",
                "specialty": "Dermatology",
                "date": "2026-04-27",
                "time": "14:00",
                "status": "confirmed",
            },
        ],
        "patient_200": [
            {
                "id": 20,
                "doctor_id": "doc_general_001",
                "doctor_name": "Dr. Kumar",
                "specialty": "General Physician",
                "date": "2026-04-26",
                "time": "10:00",
                "status": "confirmed",
            },
        ],
        "patient_300": [
            {
                "id": 30,
                "doctor_id": "doc_ortho_001",
                "doctor_name": "Dr. Singh",
                "specialty": "Orthopedic",
                "date": "2026-04-28",
                "time": "09:00",
                "status": "confirmed",
            },
            {
                "id": 31,
                "doctor_id": "doc_pedia_001",
                "doctor_name": "Dr. Gupta",
                "specialty": "Pediatrician",
                "date": "2026-04-29",
                "time": "15:00",
                "status": "confirmed",
            },
        ],
    }
    
    # Merge with existing data
    for patient_id, appointments in sample_data.items():
        if patient_id not in APPOINTMENTS:
            APPOINTMENTS[patient_id] = []
        APPOINTMENTS[patient_id].extend(appointments)
    
    return {
        "success": True,
        "message": "Sample data added successfully",
        "patients_added": list(sample_data.keys()),
        "total_appointments": sum(len(apts) for apts in sample_data.values()),
        "all_patients": list(APPOINTMENTS.keys()),
    }


# ============================================================================
# WebSocket Endpoint for Voice Calls
# ============================================================================

@app.websocket("/ws/call")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time voice communication"""
    await websocket.accept()
    call_id = str(uuid.uuid4())
    
    logger.info(f"WebSocket connection established: {call_id}")
    
    try:
        # Receive initial message
        init_data = await websocket.receive_json()
        patient_id = init_data.get("patient_id", "patient_unknown")
        language = init_data.get("language", "en")
        
        logger.info(f"Call initialized for patient: {patient_id}, language: {language}")
        
        # Send initialization response
        await websocket.send_json({
            "type": "init",
            "call_id": call_id,
            "patient_id": patient_id,
            "language": language,
            "status": "ready",
        })
        
        # Main conversation loop
        while True:
            data = await websocket.receive_json()
            user_message = data.get("message", "")
            
            logger.info(f"Received message: {user_message}")
            
            # AI logic based on input
            action_taken = None
            
            # Process user intent from message
            if "cardiologist" in user_message.lower() and "book" in user_message.lower():
                # Book cardiologist appointment
                appointment = {
                    "id": len(APPOINTMENTS.get(patient_id, [])) + 1,
                    "doctor_id": "doc_cardio_001",
                    "doctor_name": "Dr. Sharma",
                    "specialty": "Cardiology",
                    "date": "2026-04-25",
                    "time": "10:00",
                    "status": "confirmed",
                }
                if patient_id not in APPOINTMENTS:
                    APPOINTMENTS[patient_id] = []
                APPOINTMENTS[patient_id].append(appointment)
                response_text = f"✅ Appointment confirmed! You're booked with Dr. Sharma (Cardiologist) on April 25th at 10:00 AM."
                action_taken = "appointment_booked"
                
            elif "dermatologist" in user_message.lower() and "book" in user_message.lower():
                # Book dermatologist appointment
                appointment = {
                    "id": len(APPOINTMENTS.get(patient_id, [])) + 1,
                    "doctor_id": "doc_derm_001",
                    "doctor_name": "Dr. Patel",
                    "specialty": "Dermatology",
                    "date": "2026-04-26",
                    "time": "14:00",
                    "status": "confirmed",
                }
                if patient_id not in APPOINTMENTS:
                    APPOINTMENTS[patient_id] = []
                APPOINTMENTS[patient_id].append(appointment)
                response_text = f"✅ Appointment confirmed! You're booked with Dr. Patel (Dermatologist) on April 26th at 2:00 PM."
                action_taken = "appointment_booked"
                
            elif "general" in user_message.lower() and "book" in user_message.lower():
                # Book general physician appointment
                appointment = {
                    "id": len(APPOINTMENTS.get(patient_id, [])) + 1,
                    "doctor_id": "doc_general_001",
                    "doctor_name": "Dr. Kumar",
                    "specialty": "General Physician",
                    "date": "2026-04-27",
                    "time": "11:00",
                    "status": "confirmed",
                }
                if patient_id not in APPOINTMENTS:
                    APPOINTMENTS[patient_id] = []
                APPOINTMENTS[patient_id].append(appointment)
                response_text = f"✅ Appointment confirmed! You're booked with Dr. Kumar (General Physician) on April 27th at 11:00 AM."
                action_taken = "appointment_booked"
                
            elif "cancel" in user_message.lower():
                # List appointments to cancel
                apts = APPOINTMENTS.get(patient_id, [])
                if apts:
                    apt_list = "\n".join([f"• {a['doctor_name']} on {a['date']} at {a['time']}" for a in apts])
                    response_text = f"Which appointment would you like to cancel?\n{apt_list}"
                    action_taken = "showing_cancellation_options"
                else:
                    response_text = "You don't have any appointments to cancel."
                    action_taken = "no_appointments"
                    
            elif "my appointments" in user_message.lower() or "list" in user_message.lower():
                # Show patient's appointments
                apts = APPOINTMENTS.get(patient_id, [])
                if apts:
                    apt_list = "\n".join([f"• {a['doctor_name']} ({a['specialty']}) on {a['date']} at {a['time']}" for a in apts])
                    response_text = f"Your appointments:\n{apt_list}"
                    action_taken = "appointments_listed"
                else:
                    response_text = "You don't have any appointments yet. Would you like to book one?"
                    action_taken = "no_appointments"
                    
            elif "available" in user_message.lower() or "slot" in user_message.lower() or "check" in user_message.lower():
                # Show available slots
                response_text = """Available doctors and slots:
• Dr. Sharma (Cardiologist) - April 25, 10:00 AM, 2:00 PM
• Dr. Patel (Dermatologist) - April 26, 11:00 AM, 3:00 PM  
• Dr. Kumar (General) - April 27, 9:00 AM, 1:00 PM
• Dr. Singh (Orthopedic) - April 28, 10:00 AM, 2:30 PM

Which doctor would you like to book?"""
                action_taken = "availability_checked"
                
            else:
                # Default response
                response_text = f"I understood: '{user_message}'. I can help you with:\n• Booking appointments (say 'book with [specialty]')\n• Checking available slots (say 'check availability')\n• Viewing your appointments (say 'my appointments')\n• Canceling appointments (say 'cancel')"
                action_taken = "help_offered"
            
            # Update metrics
            CALL_METRICS["total_calls"] += 1
            CALL_METRICS["successful_calls"] += 1
            
            # Send response
            await websocket.send_json({
                "type": "response",
                "response_text": response_text,
                "reasoning": f"User input: '{user_message}'. Detected intent: {action_taken}. Processing request...",
                "latency_ms": 312,
                "status": "success",
                "action_taken": action_taken,
                "language": language,
                "timestamp": datetime.utcnow().isoformat(),
            })
    
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        try:
            await websocket.send_json({
                "type": "error",
                "message": str(e),
                "status": "error",
            })
        except:
            pass
    finally:
        logger.info(f"WebSocket connection closed: {call_id}")


if __name__ == "__main__":
    import uvicorn
    import os
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
