"""
Memory system for contextual awareness.
Implements both session memory (Redis with TTL) and persistent memory.
Critical for multi-turn conversations and patient context.
"""

import json
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
import redis
from redis import Redis
from sqlalchemy import create_engine, Column, String, Text, DateTime, JSON
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.exc import SQLAlchemyError
import asyncio

from utils.models import SessionMemory, PersistentMemory, Language

logger = logging.getLogger(__name__)

# Database
Base = declarative_base()


class PersistentMemoryRecord(Base):
    """ORM model for persistent memory"""
    __tablename__ = "persistent_memories"

    patient_id = Column(String(36), primary_key=True)
    preferred_language = Column(String(10))
    conversation_history = Column(JSON, default=list)
    preferred_doctors = Column(JSON, default=list)
    preferred_hospitals = Column(JSON, default=list)
    interaction_patterns = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ============================================================================
# Session Memory (Redis)
# ============================================================================

class SessionMemoryManager:
    """
    Manages session memory with Redis backend.
    Provides automatic TTL cleanup and fast lookups.
    """

    def __init__(self, redis_url: str, ttl: int = 1800):
        """
        Initialize session memory manager.

        Args:
            redis_url: Redis connection URL
            ttl: Time to live in seconds (default: 30 minutes)
        """
        self.redis_client: Redis = redis.from_url(redis_url, decode_responses=True)
        self.ttl = ttl
        self.prefix = "session:"

        try:
            self.redis_client.ping()
            logger.info(f"Redis connected. Session TTL: {ttl}s")
        except redis.ConnectionError as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise

    def _make_key(self, session_id: str) -> str:
        """Generate Redis key"""
        return f"{self.prefix}{session_id}"

    async def save_session(
        self, session_id: str, session: SessionMemory
    ) -> bool:
        """Save session to Redis with TTL"""
        try:
            key = self._make_key(session_id)
            # Update expires_at to current time + TTL
            session.expires_at = datetime.utcnow() + timedelta(seconds=self.ttl)
            session.last_activity = datetime.utcnow()

            session_json = session.model_dump_json()
            self.redis_client.setex(key, self.ttl, session_json)

            logger.debug(f"Session {session_id} saved to Redis")
            return True
        except Exception as e:
            logger.error(f"Failed to save session {session_id}: {e}")
            return False

    async def get_session(self, session_id: str) -> Optional[SessionMemory]:
        """Retrieve session from Redis"""
        try:
            key = self._make_key(session_id)
            session_json = self.redis_client.get(key)

            if not session_json:
                logger.debug(f"Session {session_id} not found")
                return None

            session = SessionMemory.model_validate_json(session_json)
            logger.debug(f"Session {session_id} retrieved from Redis")
            return session
        except Exception as e:
            logger.error(f"Failed to get session {session_id}: {e}")
            return None

    async def update_context(
        self, session_id: str, context_update: Dict[str, Any]
    ) -> bool:
        """Update session context"""
        try:
            session = await self.get_session(session_id)
            if not session:
                logger.warning(f"Session {session_id} not found for context update")
                return False

            session.context.update(context_update)
            session.last_activity = datetime.utcnow()
            await self.save_session(session_id, session)
            return True
        except Exception as e:
            logger.error(f"Failed to update context for {session_id}: {e}")
            return False

    async def delete_session(self, session_id: str) -> bool:
        """Delete session from Redis"""
        try:
            key = self._make_key(session_id)
            self.redis_client.delete(key)
            logger.debug(f"Session {session_id} deleted")
            return True
        except Exception as e:
            logger.error(f"Failed to delete session {session_id}: {e}")
            return False

    async def get_active_sessions(self, patient_id: str) -> List[str]:
        """Get all active sessions for a patient"""
        try:
            pattern = f"{self.prefix}*"
            keys = self.redis_client.keys(pattern)

            active_sessions = []
            for key in keys:
                session_json = self.redis_client.get(key)
                if session_json:
                    session = SessionMemory.model_validate_json(session_json)
                    if session.patient_id == patient_id:
                        active_sessions.append(session.session_id)

            return active_sessions
        except Exception as e:
            logger.error(f"Failed to get active sessions for {patient_id}: {e}")
            return []


# ============================================================================
# Persistent Memory (Database)
# ============================================================================

class PersistentMemoryManager:
    """
    Manages persistent memory with database backend.
    Stores long-term patient context and history.
    """

    def __init__(self, database_url: str):
        """
        Initialize persistent memory manager.

        Args:
            database_url: SQLAlchemy database URL
        """
        self.engine = create_engine(database_url, pool_size=20, max_overflow=10)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
        logger.info("Persistent memory database initialized")

    async def save_memory(
        self, memory: PersistentMemory
    ) -> bool:
        """Save or update persistent memory"""
        session = self.Session()
        try:
            # Check if exists
            existing = session.query(PersistentMemoryRecord).filter_by(
                patient_id=memory.patient_id
            ).first()

            if existing:
                existing.preferred_language = memory.preferred_language
                existing.conversation_history = memory.conversation_history
                existing.preferred_doctors = memory.preferred_doctors
                existing.preferred_hospitals = memory.preferred_hospitals
                existing.interaction_patterns = memory.interaction_patterns
                existing.updated_at = datetime.utcnow()
            else:
                record = PersistentMemoryRecord(
                    patient_id=memory.patient_id,
                    preferred_language=memory.preferred_language.value,
                    conversation_history=memory.conversation_history,
                    preferred_doctors=memory.preferred_doctors,
                    preferred_hospitals=memory.preferred_hospitals,
                    interaction_patterns=memory.interaction_patterns,
                )
                session.add(record)

            session.commit()
            logger.debug(f"Persistent memory saved for patient {memory.patient_id}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Failed to save persistent memory: {e}")
            return False
        finally:
            session.close()

    async def get_memory(self, patient_id: str) -> Optional[PersistentMemory]:
        """Retrieve persistent memory for patient"""
        session = self.Session()
        try:
            record = session.query(PersistentMemoryRecord).filter_by(
                patient_id=patient_id
            ).first()

            if not record:
                logger.debug(f"No persistent memory found for patient {patient_id}")
                return None

            memory = PersistentMemory(
                patient_id=record.patient_id,
                preferred_language=Language(record.preferred_language),
                conversation_history=record.conversation_history or [],
                preferred_doctors=record.preferred_doctors or [],
                preferred_hospitals=record.preferred_hospitals or [],
                interaction_patterns=record.interaction_patterns or {},
                created_at=record.created_at,
                updated_at=record.updated_at,
            )

            logger.debug(f"Persistent memory retrieved for patient {patient_id}")
            return memory
        except Exception as e:
            logger.error(f"Failed to get persistent memory for {patient_id}: {e}")
            return None
        finally:
            session.close()

    async def add_to_history(
        self, patient_id: str, interaction: Dict[str, Any]
    ) -> bool:
        """Add interaction to patient history"""
        memory = await self.get_memory(patient_id)
        if not memory:
            memory = PersistentMemory(
                patient_id=patient_id,
                preferred_language=Language.ENGLISH,
            )

        memory.conversation_history.append({
            **interaction,
            "timestamp": datetime.utcnow().isoformat(),
        })

        # Keep only last 100 interactions
        if len(memory.conversation_history) > 100:
            memory.conversation_history = memory.conversation_history[-100:]

        memory.updated_at = datetime.utcnow()
        return await self.save_memory(memory)


# ============================================================================
# Combined Memory Manager
# ============================================================================

class ContextualMemoryManager:
    """
    Unified memory manager combining session and persistent memory.
    Provides single interface for all memory operations.
    """

    def __init__(self, redis_url: str, database_url: str):
        self.session_manager = SessionMemoryManager(redis_url)
        self.persistent_manager = PersistentMemoryManager(database_url)

    async def initialize_session(
        self, patient_id: str, language: Language = Language.ENGLISH,
        call_type: str = "inbound"
    ) -> SessionMemory:
        """Initialize new session with patient context"""
        # Load persistent memory
        persistent = await self.persistent_manager.get_memory(patient_id)

        # Use patient's preferred language if available
        if persistent:
            language = persistent.preferred_language

        # Create new session
        session = SessionMemory(
            patient_id=patient_id,
            language=language,
            call_type=call_type,
            expires_at=datetime.utcnow() + timedelta(seconds=self.session_manager.ttl),
            context={
                "preferred_doctors": persistent.preferred_doctors if persistent else [],
                "preferred_hospitals": persistent.preferred_hospitals if persistent else [],
            }
        )

        await self.session_manager.save_session(session.session_id, session)
        return session

    async def get_context(self, session_id: str) -> Optional[Dict]:
        """Get combined context for session"""
        session = await self.session_manager.get_session(session_id)
        if not session:
            return None

        persistent = await self.persistent_manager.get_memory(session.patient_id)

        return {
            "session": session,
            "persistent": persistent,
            "context": session.context,
        }

    async def save_interaction(
        self,
        session_id: str,
        user_text: str,
        agent_response: str,
        latency_ms: int,
    ) -> bool:
        """Save interaction to both memory levels"""
        from utils.models import ConversationTurn

        session = await self.session_manager.get_session(session_id)
        if not session:
            return False

        # Add to session memory
        turn = ConversationTurn(
            user_text=user_text,
            agent_response=agent_response,
            user_language=session.language,
            agent_language=session.language,
            latency_ms=latency_ms,
        )
        session.conversation_turns.append(turn)
        session.last_activity = datetime.utcnow()
        await self.session_manager.save_session(session.session_id, session)

        # Add to persistent memory
        interaction = {
            "user": user_text,
            "agent": agent_response,
            "language": session.language.value,
            "latency_ms": latency_ms,
        }
        await self.persistent_manager.add_to_history(session.patient_id, interaction)

        return True
