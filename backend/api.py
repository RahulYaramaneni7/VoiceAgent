"""
FastAPI server for the Voice AI Agent.
Implements WebSocket for real-time audio communication.
Coordinates all components with latency optimization.
"""

import logging
import json
import uuid
from typing import Optional, Dict
from datetime import datetime
import asyncio

from fastapi import FastAPI, WebSocket, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from config import get_settings, validate_settings
from utils.models import Language, CallRecord, CallStatus
from utils.latency import LatencyTracker, PipelineStage, metrics_collector
from services.speech import SpeechServiceFactory, LanguageDetector
from agent.reasoning import ConversationalAgent
from memory.manager import ContextualMemoryManager
from scheduler.engine import SchedulingEngine

logger = logging.getLogger(__name__)

# ============================================================================
# Startup/Shutdown
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown"""
    logger.info("Voice AI Agent starting up...")
    validate_settings()
    yield
    logger.info("Voice AI Agent shutting down...")


# ============================================================================
# Application Setup
# ============================================================================

app = FastAPI(
    title="Real-Time Voice AI Agent",
    description="Clinical Appointment Booking via Voice",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS configuration
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================================
# Dependency Injection
# ============================================================================

class ServiceContainer:
    """Dependency container for all services"""

    def __init__(self):
        self.settings = get_settings()

        # Speech services
        self.stt_service = SpeechServiceFactory.create_stt_service(
            self.settings.STT_SERVICE,
            self.settings.OPENAI_API_KEY if self.settings.STT_SERVICE == "whisper" else None,
        )
        self.tts_service = SpeechServiceFactory.create_tts_service(
            self.settings.TTS_SERVICE,
            self.settings.OPENAI_API_KEY if self.settings.TTS_SERVICE == "elevenlabs" else None,
        )

        # Memory
        self.memory_manager = ContextualMemoryManager(
            self.settings.REDIS_URL,
            self.settings.DATABASE_URL,
        )

        # Scheduling
        self.scheduling_engine = SchedulingEngine(self.settings.DATABASE_URL)

        # Agent
        self.agent = ConversationalAgent(
            self.settings.OPENAI_API_KEY,
            self.settings.OPENAI_MODEL,
            self.scheduling_engine,
        )

        self.language_detector = LanguageDetector()

    async def shutdown(self):
        """Cleanup resources"""
        try:
            # Add any cleanup logic here
            pass
        except Exception as e:
            logger.error(f"Error during shutdown: {e}")


# Global service container
_service_container: Optional[ServiceContainer] = None


def get_services() -> ServiceContainer:
    """Get service container"""
    global _service_container
    if _service_container is None:
        _service_container = ServiceContainer()
    return _service_container


# ============================================================================
# HTTP Endpoints
# ============================================================================

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0",
    }


@app.get("/metrics")
async def get_metrics():
    """Get system metrics"""
    return {
        "aggregates": metrics_collector.get_aggregates(),
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.get("/appointments/{patient_id}")
async def get_patient_appointments(patient_id: str):
    """Get appointments for a patient"""
    services = get_services()

    try:
        appointments = await services.scheduling_engine.get_patient_appointments(patient_id)

        return {
            "patient_id": patient_id,
            "appointments": [
                {
                    "id": a.id,
                    "doctor_id": a.doctor_id,
                    "hospital_id": a.hospital_id,
                    "date": a.appointment_date.isoformat(),
                    "status": a.status.value,
                }
                for a in appointments
            ],
        }
    except Exception as e:
        logger.error(f"Error fetching appointments: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch appointments")


@app.get("/availability/{doctor_id}")
async def check_doctor_availability(doctor_id: str, days: int = 7):
    """Check doctor availability"""
    services = get_services()

    try:
        slots = await services.scheduling_engine.check_availability(doctor_id, days)

        return {
            "doctor_id": doctor_id,
            "available_slots": [
                {
                    "start": s.start_time.isoformat(),
                    "end": s.end_time.isoformat(),
                }
                for s in slots
            ],
        }
    except Exception as e:
        logger.error(f"Error checking availability: {e}")
        raise HTTPException(status_code=500, detail="Failed to check availability")


# ============================================================================
# WebSocket Handler
# ============================================================================

@app.websocket("/ws/call")
async def websocket_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for real-time voice communication.
    Handles entire voice call pipeline with latency optimization.
    """
    call_id = str(uuid.uuid4())
    latency_tracker = LatencyTracker(call_id)
    services = get_services()

    await websocket.accept()
    logger.info(f"WebSocket connection established: {call_id}")

    try:
        # Initialize session with caller
        init_message = await websocket.receive_json()
        patient_id = init_message.get("patient_id", str(uuid.uuid4()))
        call_type = init_message.get("call_type", "inbound")

        # Initialize memory
        session = await services.memory_manager.initialize_session(
            patient_id=patient_id,
            language=Language.ENGLISH,
            call_type=call_type,
        )

        logger.info(f"Session initialized: {session.session_id} for patient {patient_id}")

        # Send session info back
        await websocket.send_json({
            "type": "session_init",
            "session_id": session.session_id,
            "language": session.language.value,
        })

        conversation_history = []

        # Main conversation loop
        while True:
            try:
                # Receive audio or text
                data = await asyncio.wait_for(websocket.receive_json(), timeout=30.0)
                message_type = data.get("type")

                if message_type == "audio":
                    # Speech-to-text
                    with latency_tracker.measure_stage(PipelineStage.STT):
                        audio_bytes = bytes(data.get("audio", []))
                        detected_lang, lang_confidence = await services.language_detector.detect(
                            data.get("language_hint", "english")
                        )

                        stt_response = await services.stt_service.transcribe(
                            audio_bytes, detected_lang
                        )
                        user_text = stt_response.text

                        logger.info(f"STT: '{user_text}' ({stt_response.latency_ms}ms)")

                    # Language detection
                    with latency_tracker.measure_stage(PipelineStage.LANGUAGE_DETECTION):
                        detected_lang, confidence = await services.language_detector.detect(
                            user_text
                        )
                        session.language = detected_lang
                        logger.info(f"Language detected: {detected_lang.value} ({confidence:.2f})")

                elif message_type == "text":
                    # Direct text input
                    user_text = data.get("text", "")
                    detected_lang = Language(data.get("language", "english"))
                    session.language = detected_lang
                    logger.info(f"Text input: '{user_text}' in {detected_lang.value}")

                else:
                    await websocket.send_json({
                        "type": "error",
                        "message": f"Unknown message type: {message_type}",
                    })
                    continue

                # Agent reasoning and tool execution
                with latency_tracker.measure_stage(PipelineStage.AGENT_REASONING):
                    agent_response = await services.agent.reason_and_act(
                        user_text,
                        session.language,
                        conversation_history,
                        latency_tracker,
                    )

                    logger.info(f"Agent response: {agent_response.intent.value}")
                    logger.info(f"Agent reasoning took: {agent_response.latency_ms}ms")

                response_text = agent_response.response_text

                # Text-to-speech
                with latency_tracker.measure_stage(PipelineStage.TTS):
                    tts_response = await services.tts_service.synthesize(
                        response_text,
                        session.language,
                    )
                    logger.info(f"TTS synthesized: {tts_response.latency_ms}ms")

                # Update memory
                await services.memory_manager.save_interaction(
                    session.session_id,
                    user_text,
                    response_text,
                    latency_tracker.get_total_latency(),
                )

                # Update conversation history
                conversation_history.append({
                    "role": "user",
                    "content": user_text,
                })
                conversation_history.append({
                    "role": "assistant",
                    "content": response_text,
                })

                # Send response
                with latency_tracker.measure_stage(PipelineStage.WEBSOCKET_SEND):
                    await websocket.send_json({
                        "type": "response",
                        "text": response_text,
                        "audio": list(tts_response.audio),
                        "language": session.language.value,
                        "intent": agent_response.intent.value,
                        "thoughts": [
                            {
                                "thinking": t.thinking,
                                "observation": t.observation,
                            }
                            for t in agent_response.thoughts
                        ],
                        "tool_calls": [
                            {
                                "tool": tc.tool_name,
                                "parameters": tc.parameters,
                            }
                            for tc in agent_response.tool_calls
                        ],
                        "latency_ms": int(latency_tracker.get_total_latency()),
                    })

                # Log latency metrics
                total_latency = latency_tracker.get_total_latency()
                if total_latency > settings.END_TO_END_LATENCY_TARGET:
                    logger.warning(
                        f"Latency exceeded target: {total_latency:.2f}ms > {settings.END_TO_END_LATENCY_TARGET}ms"
                    )
                else:
                    logger.info(f"✓ Latency within target: {total_latency:.2f}ms")

            except asyncio.TimeoutError:
                logger.info(f"Call {call_id} timeout")
                break
            except Exception as e:
                logger.error(f"Error in conversation: {e}")
                await websocket.send_json({
                    "type": "error",
                    "message": str(e),
                })
                break

    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        # Log metrics
        latency_tracker.log_summary()
        metrics_collector.add_call_metrics(call_id, latency_tracker.get_summary())

        logger.info(f"WebSocket connection closed: {call_id}")
        await websocket.close()


# ============================================================================
# Main
# ============================================================================

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=settings.SERVER_HOST,
        port=settings.SERVER_PORT,
        log_level="info",
    )
