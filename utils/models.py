"""
Data models for the Voice AI Agent.
Defines request/response schemas, agent states, and domain entities.
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field, validator
import uuid


# ============================================================================
# Enums
# ============================================================================

class Language(str, Enum):
    """Supported languages"""
    ENGLISH = "english"
    HINDI = "hindi"
    TAMIL = "tamil"


class AppointmentStatus(str, Enum):
    """Appointment lifecycle statuses"""
    PENDING = "pending"
    CONFIRMED = "confirmed"
    RESCHEDULED = "rescheduled"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    NO_SHOW = "no_show"


class IntentType(str, Enum):
    """Agent intent types"""
    BOOK_APPOINTMENT = "book_appointment"
    RESCHEDULE_APPOINTMENT = "reschedule_appointment"
    CANCEL_APPOINTMENT = "cancel_appointment"
    CHECK_AVAILABILITY = "check_availability"
    GET_APPOINTMENT_STATUS = "get_appointment_status"
    NONE = "none"


class CallType(str, Enum):
    """Type of call interaction"""
    INBOUND = "inbound"
    OUTBOUND = "outbound"


class CallStatus(str, Enum):
    """Call lifecycle"""
    INITIATED = "initiated"
    CONNECTED = "connected"
    IN_PROGRESS = "in_progress"
    ENDED = "ended"
    FAILED = "failed"


# ============================================================================
# Request/Response Models
# ============================================================================

class AudioChunk(BaseModel):
    """Audio data chunk for streaming"""
    data: bytes = Field(..., description="Raw audio bytes")
    timestamp: float = Field(default_factory=lambda: datetime.utcnow().timestamp())
    sequence: int = Field(..., description="Sequence number for ordering")


class SpeechToTextRequest(BaseModel):
    """STT service request"""
    audio: bytes
    language: Language = Language.ENGLISH
    timeout: Optional[int] = None


class SpeechToTextResponse(BaseModel):
    """STT service response"""
    text: str
    confidence: float = Field(default=1.0, le=1.0, ge=0.0)
    language: Language
    latency_ms: int
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class TextToSpeechRequest(BaseModel):
    """TTS service request"""
    text: str
    language: Language = Language.ENGLISH
    voice_id: Optional[str] = None


class TextToSpeechResponse(BaseModel):
    """TTS service response"""
    audio: bytes
    latency_ms: int
    language: Language
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class LanguageDetectionResponse(BaseModel):
    """Language detection response"""
    detected_language: Language
    confidence: float = Field(le=1.0, ge=0.0)


# ============================================================================
# Agent Models
# ============================================================================

class ToolCall(BaseModel):
    """Tool invocation within agent reasoning"""
    tool_name: str
    parameters: Dict[str, Any]
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class AgentThought(BaseModel):
    """Agent reasoning step for transparency"""
    thinking: str
    tool_call: Optional[ToolCall] = None
    observation: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class AgentResponse(BaseModel):
    """Complete agent response with reasoning trace"""
    intent: IntentType
    response_text: str
    language: Language
    thoughts: List[AgentThought]
    tool_calls: List[ToolCall]
    confidence: float = Field(le=1.0, ge=0.0)
    latency_ms: int
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ============================================================================
# Appointment Models
# ============================================================================

class Doctor(BaseModel):
    """Doctor entity"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    specialization: str
    hospital_id: str
    available_hours: Dict[str, List[str]]  # day -> list of times
    created_at: datetime = Field(default_factory=datetime.utcnow)


class PatientProfile(BaseModel):
    """Patient profile with preferences"""
    patient_id: str
    name: str
    phone: str
    email: Optional[str] = None
    preferred_language: Language = Language.ENGLISH
    preferred_doctors: List[str] = []
    preferred_hospitals: List[str] = []
    medical_history: Optional[str] = None
    last_appointment: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class Appointment(BaseModel):
    """Appointment entity"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    patient_id: str
    doctor_id: str
    hospital_id: str
    appointment_date: datetime
    duration_minutes: int = 30
    status: AppointmentStatus = AppointmentStatus.PENDING
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    cancelled_at: Optional[datetime] = None
    cancelled_reason: Optional[str] = None


class AvailabilitySlot(BaseModel):
    """Available appointment slot"""
    slot_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    doctor_id: str
    hospital_id: str
    start_time: datetime
    end_time: datetime
    is_available: bool = True


# ============================================================================
# Session & Memory Models
# ============================================================================

class ConversationTurn(BaseModel):
    """Single turn in conversation"""
    user_text: str
    agent_response: str
    user_language: Language
    agent_language: Language
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    latency_ms: int


class SessionMemory(BaseModel):
    """Session-level conversational context"""
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    patient_id: str
    call_type: CallType
    language: Language = Language.ENGLISH
    conversation_turns: List[ConversationTurn] = []
    current_intent: Optional[IntentType] = None
    pending_confirmation: Optional[Dict[str, Any]] = None
    context: Dict[str, Any] = {}  # Dynamic context
    created_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: datetime
    last_activity: datetime = Field(default_factory=datetime.utcnow)


class PersistentMemory(BaseModel):
    """Long-term patient memory"""
    patient_id: str
    preferred_language: Language
    conversation_history: List[Dict[str, Any]] = []
    preferred_doctors: List[str] = []
    preferred_hospitals: List[str] = []
    interaction_patterns: Dict[str, Any] = {}
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


# ============================================================================
# Call & Campaign Models
# ============================================================================

class CallRecord(BaseModel):
    """Record of a voice call"""
    call_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    patient_id: str
    call_type: CallType
    language: Language
    duration_seconds: int = 0
    status: CallStatus = CallStatus.INITIATED
    transcript: Optional[str] = None
    outcome: Optional[str] = None
    latency_stats: Optional[Dict[str, int]] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    ended_at: Optional[datetime] = None


class CampaignMessage(BaseModel):
    """Outbound campaign message"""
    campaign_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    patient_id: str
    campaign_type: str  # reminder, follow_up, vaccination
    message_template: str
    language: Language
    scheduled_time: datetime
    max_retries: int = 3
    created_at: datetime = Field(default_factory=datetime.utcnow)


# ============================================================================
# Latency Metrics
# ============================================================================

class LatencyMetrics(BaseModel):
    """Latency breakdown for complete call"""
    call_id: str
    stt_latency_ms: int
    language_detection_latency_ms: int
    agent_latency_ms: int
    tool_execution_latency_ms: int
    tts_latency_ms: int
    total_latency_ms: int
    end_to_end_latency_ms: int
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    @property
    def within_target(self) -> bool:
        """Check if total latency meets target"""
        return self.end_to_end_latency_ms <= 450


# ============================================================================
# Validation
# ============================================================================

class ValidationError(BaseModel):
    """Validation error response"""
    field: str
    message: str
    error_type: str
