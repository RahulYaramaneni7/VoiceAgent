"""
AI Agent with ReAct (Reasoning + Acting) pattern.
Implements tool orchestration for appointment management.
Shows reasoning traces for transparency.
"""

import logging
import json
import re
from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime, timedelta
import asyncio
from abc import ABC, abstractmethod

from openai import AsyncOpenAI

from utils.models import (
    AgentResponse,
    AgentThought,
    ToolCall,
    IntentType,
    Language,
    AppointmentStatus,
)
from utils.latency import LatencyTracker, PipelineStage

logger = logging.getLogger(__name__)


# ============================================================================
# Tool Definitions
# ============================================================================

class ToolDefinition:
    """Definition of an agent tool"""

    def __init__(self, name: str, description: str, parameters: Dict[str, Any]):
        self.name = name
        self.description = description
        self.parameters = parameters

    def to_openai_format(self) -> Dict:
        """Convert to OpenAI function calling format"""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            }
        }


# Define appointment tools
APPOINTMENT_TOOLS = [
    ToolDefinition(
        "book_appointment",
        "Book a new appointment with a doctor",
        {
            "type": "object",
            "properties": {
                "patient_id": {"type": "string", "description": "Patient ID"},
                "doctor_id": {"type": "string", "description": "Doctor ID"},
                "hospital_id": {"type": "string", "description": "Hospital ID"},
                "appointment_date": {
                    "type": "string",
                    "description": "Appointment date and time in ISO format",
                },
                "notes": {"type": "string", "description": "Optional appointment notes"},
            },
            "required": ["patient_id", "doctor_id", "hospital_id", "appointment_date"],
        }
    ),
    ToolDefinition(
        "reschedule_appointment",
        "Reschedule an existing appointment",
        {
            "type": "object",
            "properties": {
                "appointment_id": {"type": "string", "description": "Appointment ID"},
                "new_date": {
                    "type": "string",
                    "description": "New appointment date in ISO format",
                },
            },
            "required": ["appointment_id", "new_date"],
        }
    ),
    ToolDefinition(
        "cancel_appointment",
        "Cancel an appointment",
        {
            "type": "object",
            "properties": {
                "appointment_id": {"type": "string", "description": "Appointment ID"},
                "reason": {"type": "string", "description": "Cancellation reason"},
            },
            "required": ["appointment_id"],
        }
    ),
    ToolDefinition(
        "check_availability",
        "Check available appointment slots for a doctor",
        {
            "type": "object",
            "properties": {
                "doctor_id": {"type": "string", "description": "Doctor ID"},
                "date_range_days": {
                    "type": "integer",
                    "description": "Number of days to check (default: 7)",
                },
            },
            "required": ["doctor_id"],
        }
    ),
    ToolDefinition(
        "get_patient_appointments",
        "Get all appointments for a patient",
        {
            "type": "object",
            "properties": {
                "patient_id": {"type": "string", "description": "Patient ID"},
                "status": {
                    "type": "string",
                    "enum": ["confirmed", "pending", "cancelled", "rescheduled"],
                    "description": "Filter by appointment status",
                },
            },
            "required": ["patient_id"],
        }
    ),
    ToolDefinition(
        "suggest_alternatives",
        "Suggest alternative appointment slots around a preferred time",
        {
            "type": "object",
            "properties": {
                "doctor_id": {"type": "string", "description": "Doctor ID"},
                "preferred_date": {
                    "type": "string",
                    "description": "Preferred date in ISO format",
                },
                "hours_before": {
                    "type": "integer",
                    "description": "Hours before preferred date to search",
                },
                "hours_after": {
                    "type": "integer",
                    "description": "Hours after preferred date to search",
                },
            },
            "required": ["doctor_id", "preferred_date"],
        }
    ),
]


# ============================================================================
# Tool Executor
# ============================================================================

class ToolExecutor:
    """Executes tools and returns results"""

    def __init__(self, scheduling_engine):
        self.scheduling_engine = scheduling_engine
        self.call_count = 0
        self.max_calls = 10

    async def execute(self, tool_name: str, arguments: Dict[str, Any]) -> str:
        """Execute a tool and return result as string"""
        self.call_count += 1

        if self.call_count > self.max_calls:
            return "Max tool calls exceeded"

        try:
            if tool_name == "book_appointment":
                success, appointment, message = await self.scheduling_engine.book_appointment(
                    patient_id=arguments["patient_id"],
                    doctor_id=arguments["doctor_id"],
                    hospital_id=arguments["hospital_id"],
                    appointment_date=datetime.fromisoformat(arguments["appointment_date"]),
                    notes=arguments.get("notes"),
                )
                return message + (f" (ID: {appointment.id})" if appointment else "")

            elif tool_name == "reschedule_appointment":
                success, appointment, message = await self.scheduling_engine.reschedule_appointment(
                    appointment_id=arguments["appointment_id"],
                    new_date=datetime.fromisoformat(arguments["new_date"]),
                )
                return message

            elif tool_name == "cancel_appointment":
                success, message = await self.scheduling_engine.cancel_appointment(
                    appointment_id=arguments["appointment_id"],
                    reason=arguments.get("reason"),
                )
                return message

            elif tool_name == "check_availability":
                slots = await self.scheduling_engine.check_availability(
                    doctor_id=arguments["doctor_id"],
                    date_range_days=arguments.get("date_range_days", 7),
                )
                if not slots:
                    return "No available slots found"
                slots_info = "\n".join(
                    [f"- {s.start_time.strftime('%Y-%m-%d %H:%M')}" for s in slots[:5]]
                )
                return f"Available slots:\n{slots_info}"

            elif tool_name == "get_patient_appointments":
                status = arguments.get("status")
                status_enum = AppointmentStatus(status) if status else None
                appointments = await self.scheduling_engine.get_patient_appointments(
                    patient_id=arguments["patient_id"],
                    status=status_enum,
                )
                if not appointments:
                    return "No appointments found"
                appts_info = "\n".join(
                    [f"- {a.appointment_date.strftime('%Y-%m-%d %H:%M')} ({a.status.value})"
                     for a in appointments]
                )
                return f"Appointments:\n{appts_info}"

            elif tool_name == "suggest_alternatives":
                alternatives = await self.scheduling_engine.suggest_alternatives(
                    doctor_id=arguments["doctor_id"],
                    preferred_date=datetime.fromisoformat(arguments["preferred_date"]),
                    hours_before=arguments.get("hours_before", 24),
                    hours_after=arguments.get("hours_after", 24),
                )
                if not alternatives:
                    return "No alternative slots found"
                alts_info = "\n".join(
                    [f"- {s.start_time.strftime('%Y-%m-%d %H:%M')}" for s in alternatives]
                )
                return f"Alternative slots:\n{alts_info}"

            else:
                return f"Unknown tool: {tool_name}"

        except Exception as e:
            logger.error(f"Tool execution error: {e}")
            return f"Error executing {tool_name}: {str(e)}"


# ============================================================================
# Agent
# ============================================================================

class ConversationalAgent:
    """
    AI agent for appointment management.
    Uses ReAct pattern for transparent reasoning.
    """

    def __init__(
        self,
        openai_api_key: str,
        model: str = "gpt-4-turbo-preview",
        scheduling_engine=None,
    ):
        self.client = AsyncOpenAI(api_key=openai_api_key)
        self.model = model
        self.tool_executor = ToolExecutor(scheduling_engine)
        self.max_iterations = 10
        logger.info(f"Agent initialized with model: {model}")

    def _get_system_prompt(self, language: Language) -> str:
        """Get system prompt for the agent"""
        prompts = {
            Language.ENGLISH: """You are an intelligent healthcare appointment assistant.
Your role is to help patients book, reschedule, and cancel appointments with doctors.

IMPORTANT GUIDELINES:
1. Always understand the patient's intent first
2. Use tools to check availability and manage appointments
3. Be conversational and empathetic
4. Suggest alternatives if requested slot is not available
5. Confirm all details before finalizing booking
6. Remember previous context from the conversation

When using tools, extract all required information from the user.
If information is missing, ask the user politely.

Always respond in English unless the user requests otherwise.""",

            Language.HINDI: """आप एक बुद्धिमान स्वास्थ्य सेवा नियुक्ति सहायक हैं।
आपकी भूमिका रोगियों को डॉक्टरों के साथ नियुक्तियां बुक, पुनः निर्धारित और रद्द करने में मदद करना है।

महत्वपूर्ण दिशानिर्देश:
1. हमेशा रोगी के इरादे को पहले समझें
2. उपलब्धता जांचने और नियुक्तियों का प्रबंधन करने के लिए टूल का उपयोग करें
3. बातचीत करें और सहानुभूति दिखाएं
4. यदि अनुरोधित स्लॉट उपलब्ध नहीं है तो विकल्प सुझाएं
5. अंतिम बुकिंग से पहले सभी विवरण की पुष्टि करें
6. बातचीत से पिछले संदर्भ को याद रखें

हमेशा हिंदी में जवाब दें।""",

            Language.TAMIL: """நீங்கள் ஒரு புத்திசாலி சுகாதார சேவை நியமன உதவியாளர்.
உங்கள் பங்கு நோயாளிகளை மருத்துவர்களுடன் நியமனங்களை பதிவு செய்ய, மறுசீரமைக்க மற்றும் ரद்து செய்ய உதவுவதாகும்.

முக்கியமான வழிகாட்டுதல்:
1. நோயாளியின் நோக்கத்தை முதலில் புரிந்து கொள்ளுங்கள்
2. இருப்பை சரிபார்க்க மற்றும் நியமனங்களை நிர்வகிக்க கருவிகளைப் பயன்படுத்தவும்
3. உரையாடல் மற்றும் சहानुभूति காட்டவும்
4. கோரப்பட்ட ஸ்லாட் கிடைக்கவில்லை என்றால் மாற்றுகளைப் பரிந்துரைக்கவும்
5. চূড়ान்த முன்பதிவுக்கு முன் அனைத்து விவரணைகளை உறுதிப்படுத்தவும்
6. உரையாடலிலிருந்து முந்தைய संदर्भை நினைவில் வையுங்கள்

எப்போதும் தமிழில் பதிலளிக்கவும்.""",
        }

        return prompts.get(language, prompts[Language.ENGLISH])

    async def reason_and_act(
        self,
        user_input: str,
        language: Language,
        conversation_history: List[Dict],
        latency_tracker: LatencyTracker,
    ) -> AgentResponse:
        """
        Main agent loop - reason and act until task complete.
        Implements ReAct pattern.
        """
        thoughts: List[AgentThought] = []
        tool_calls: List[ToolCall] = []

        start_time = datetime.utcnow()

        try:
            with latency_tracker.measure_stage(PipelineStage.AGENT_REASONING):
                system_prompt = self._get_system_prompt(language)

                # Initialize messages
                messages = conversation_history + [
                    {"role": "user", "content": user_input}
                ]

                # Get initial response
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    tools=[tool.to_openai_format() for tool in APPOINTMENT_TOOLS],
                    tool_choice="auto",
                    system=system_prompt,
                    temperature=0.7,
                )

                # Process response
                iterations = 0
                while iterations < self.max_iterations:
                    iterations += 1

                    # Log thinking
                    if response.choices[0].message.content:
                        thought = AgentThought(
                            thinking=response.choices[0].message.content,
                            timestamp=datetime.utcnow(),
                        )
                        thoughts.append(thought)

                    # Check for tool calls
                    if response.choices[0].message.tool_calls:
                        # Execute all tool calls
                        for tool_call_obj in response.choices[0].message.tool_calls:
                            tool_name = tool_call_obj.function.name
                            tool_args = json.loads(tool_call_obj.function.arguments)

                            tool_call = ToolCall(
                                tool_name=tool_name,
                                parameters=tool_args,
                                timestamp=datetime.utcnow(),
                            )
                            tool_calls.append(tool_call)

                            # Execute tool
                            observation = await self.tool_executor.execute(tool_name, tool_args)

                            # Update last thought with observation
                            if thoughts:
                                thoughts[-1].observation = observation

                            # Continue conversation with tool result
                            messages.append(
                                {"role": "assistant", "content": response.choices[0].message.content}
                            )
                            messages.append({
                                "role": "tool",
                                "tool_call_id": tool_call_obj.id,
                                "content": observation,
                            })

                        # Get next response
                        response = await self.client.chat.completions.create(
                            model=self.model,
                            messages=messages,
                            tools=[tool.to_openai_format() for tool in APPOINTMENT_TOOLS],
                            tool_choice="auto",
                            system=system_prompt,
                        )
                    else:
                        # No more tool calls, we're done
                        break

                # Extract final response
                final_text = response.choices[0].message.content or ""

                duration_ms = int((datetime.utcnow() - start_time).total_seconds() * 1000)

                agent_response = AgentResponse(
                    intent=self._detect_intent(user_input),
                    response_text=final_text,
                    language=language,
                    thoughts=thoughts,
                    tool_calls=tool_calls,
                    confidence=0.9,  # Default confidence
                    latency_ms=duration_ms,
                )

                logger.info(
                    f"Agent response generated in {duration_ms}ms with {len(tool_calls)} tool calls"
                )
                return agent_response

        except Exception as e:
            logger.error(f"Agent error: {e}")
            raise

    def _detect_intent(self, user_input: str) -> IntentType:
        """Detect user intent from input"""
        user_lower = user_input.lower()

        if any(word in user_lower for word in ["book", "appointment", "schedule"]):
            return IntentType.BOOK_APPOINTMENT
        elif any(word in user_lower for word in ["reschedule", "change", "move", "shift"]):
            return IntentType.RESCHEDULE_APPOINTMENT
        elif any(word in user_lower for word in ["cancel", "delete"]):
            return IntentType.CANCEL_APPOINTMENT
        elif any(word in user_lower for word in ["available", "slots", "when"]):
            return IntentType.CHECK_AVAILABILITY
        elif any(word in user_lower for word in ["status", "appointment", "upcoming"]):
            return IntentType.GET_APPOINTMENT_STATUS
        else:
            return IntentType.NONE

    async def add_to_history(
        self,
        messages: List[Dict],
        role: str,
        content: str,
    ) -> List[Dict]:
        """Add message to conversation history"""
        messages.append({"role": role, "content": content})
        return messages
