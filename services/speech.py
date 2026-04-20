"""
Speech recognition and synthesis services.
Handles STT, TTS, and language detection with latency optimization.
"""

import logging
import time
from typing import Optional, Tuple
from abc import ABC, abstractmethod
import asyncio

from google.cloud import speech_v1, texttospeech_v1
from google.cloud.speech_v1 import types as speech_types
import librosa
import numpy as np
from scipy.io import wavfile
from datetime import datetime

from utils.models import Language, SpeechToTextResponse, TextToSpeechResponse
from utils.latency import LatencyTracker, PipelineStage

logger = logging.getLogger(__name__)


# ============================================================================
# Language Detection
# ============================================================================

class LanguageDetector:
    """
    Detects language from text.
    Supports English, Hindi, Tamil.
    """

    LANGUAGE_KEYWORDS = {
        Language.ENGLISH: ["hello", "yes", "no", "book", "cancel", "appointment"],
        Language.HINDI: ["नमस्ते", "हां", "नहीं", "बुक", "रद्द", "मिलना"],
        Language.TAMIL: ["வணக்கம்", "ஆம்", "இல்லை", "பதிவு", "ரद்து", "சந்திப்பு"],
    }

    @staticmethod
    async def detect(text: str) -> Tuple[Language, float]:
        """
        Detect language from text.

        Returns:
            Tuple of (Language, confidence)
        """
        # Try with langdetect first
        try:
            import langdetect
            detected = langdetect.detect(text)

            # Map language codes
            lang_map = {
                "en": Language.ENGLISH,
                "hi": Language.HINDI,
                "ta": Language.TAMIL,
            }

            if detected in lang_map:
                confidence = langdetect.detect_langs(text)[0].prob
                logger.debug(f"Detected language: {detected} (confidence: {confidence})")
                return lang_map[detected], confidence

        except Exception as e:
            logger.warning(f"Langdetect failed: {e}, falling back to keyword matching")

        # Fallback to keyword matching
        scores = {}
        text_lower = text.lower()

        for lang, keywords in LanguageDetector.LANGUAGE_KEYWORDS.items():
            matches = sum(1 for kw in keywords if kw.lower() in text_lower)
            scores[lang] = matches

        detected_lang = max(scores, key=scores.get)
        confidence = scores[detected_lang] / len(LanguageDetector.LANGUAGE_KEYWORDS[detected_lang])
        confidence = min(confidence, 1.0)

        logger.debug(f"Detected language via keywords: {detected_lang} (confidence: {confidence})")
        return detected_lang, confidence


# ============================================================================
# Speech-to-Text Services
# ============================================================================

class SpeechToTextService(ABC):
    """Abstract base for STT services"""

    @abstractmethod
    async def transcribe(
        self, audio_bytes: bytes, language: Language
    ) -> SpeechToTextResponse:
        pass


class GoogleSpeechToTextService(SpeechToTextService):
    """
    Google Cloud Speech-to-Text service.
    High accuracy with multilingual support.
    """

    def __init__(self, credentials_path: Optional[str] = None):
        self.client = speech_v1.SpeechClient()
        self.language_codes = {
            Language.ENGLISH: "en-US",
            Language.HINDI: "hi-IN",
            Language.TAMIL: "ta-IN",
        }
        logger.info("Google STT service initialized")

    async def transcribe(
        self, audio_bytes: bytes, language: Language
    ) -> SpeechToTextResponse:
        """Transcribe audio to text"""
        start_time = time.time()

        try:
            # Create audio object
            audio = speech_types.RecognitionAudio(content=audio_bytes)

            # Configure request
            config = speech_types.RecognitionConfig(
                encoding=speech_types.RecognitionConfig.AudioEncoding.LINEAR16,
                sample_rate_hertz=16000,
                language_code=self.language_codes.get(language, "en-US"),
                enable_automatic_punctuation=True,
            )

            # Perform transcription
            response = self.client.recognize(config=config, audio=audio)

            # Extract text and confidence
            text = ""
            confidence = 0.0

            if response.results:
                best_result = response.results[0]
                if best_result.alternatives:
                    best_alternative = best_result.alternatives[0]
                    text = best_alternative.transcript
                    confidence = best_alternative.confidence

            latency_ms = (time.time() - start_time) * 1000

            logger.info(f"STT transcribed: '{text}' (confidence: {confidence:.2f}, latency: {latency_ms:.2f}ms)")

            return SpeechToTextResponse(
                text=text,
                confidence=confidence,
                language=language,
                latency_ms=int(latency_ms),
            )

        except Exception as e:
            logger.error(f"STT error: {e}")
            latency_ms = (time.time() - start_time) * 1000
            raise


class WhisperSpeechToTextService(SpeechToTextService):
    """
    OpenAI Whisper speech-to-text.
    Alternative to Google STT for cost optimization.
    """

    def __init__(self, api_key: str):
        from openai import OpenAI

        self.client = OpenAI(api_key=api_key)
        logger.info("Whisper STT service initialized")

    async def transcribe(
        self, audio_bytes: bytes, language: Language
    ) -> SpeechToTextResponse:
        """Transcribe audio using Whisper"""
        start_time = time.time()

        try:
            # Save audio temporarily
            import tempfile
            import os

            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                f.write(audio_bytes)
                temp_path = f.name

            try:
                with open(temp_path, "rb") as audio_file:
                    response = self.client.audio.transcriptions.create(
                        model="whisper-1",
                        file=audio_file,
                        language=language.value[:2],  # en, hi, ta
                    )

                text = response.text
                latency_ms = (time.time() - start_time) * 1000

                logger.info(f"Whisper transcribed: '{text}' (latency: {latency_ms:.2f}ms)")

                return SpeechToTextResponse(
                    text=text,
                    confidence=0.95,  # Whisper doesn't provide confidence
                    language=language,
                    latency_ms=int(latency_ms),
                )
            finally:
                os.unlink(temp_path)

        except Exception as e:
            logger.error(f"Whisper error: {e}")
            raise


# ============================================================================
# Text-to-Speech Services
# ============================================================================

class TextToSpeechService(ABC):
    """Abstract base for TTS services"""

    @abstractmethod
    async def synthesize(
        self, text: str, language: Language, voice_id: Optional[str] = None
    ) -> TextToSpeechResponse:
        pass


class GoogleTextToSpeechService(TextToSpeechService):
    """
    Google Cloud Text-to-Speech service.
    Natural sounding voices with multilingual support.
    """

    def __init__(self, credentials_path: Optional[str] = None):
        self.client = texttospeech_v1.TextToSpeechClient()
        self.language_voices = {
            Language.ENGLISH: {
                "language_code": "en-US",
                "name": "en-US-Neural2-C",  # Professional voice
            },
            Language.HINDI: {
                "language_code": "hi-IN",
                "name": "hi-IN-Neural2-A",
            },
            Language.TAMIL: {
                "language_code": "ta-IN",
                "name": "ta-IN-Neural2-A",
            },
        }
        logger.info("Google TTS service initialized")

    async def synthesize(
        self, text: str, language: Language, voice_id: Optional[str] = None
    ) -> TextToSpeechResponse:
        """Synthesize text to speech"""
        start_time = time.time()

        try:
            voice_config = self.language_voices.get(language, self.language_voices[Language.ENGLISH])

            voice = texttospeech_v1.VoiceSelectionParams(
                language_code=voice_config["language_code"],
                name=voice_id or voice_config["name"],
            )

            audio_config = texttospeech_v1.AudioConfig(
                audio_encoding=texttospeech_v1.AudioEncoding.LINEAR16,
                speaking_rate=0.95,  # Slightly slower for clarity
            )

            request = texttospeech_v1.SynthesizeSpeechRequest(
                input=texttospeech_v1.SynthesisInput(text=text),
                voice=voice,
                audio_config=audio_config,
            )

            response = self.client.synthesize_speech(request=request)
            audio_bytes = response.audio_content

            latency_ms = (time.time() - start_time) * 1000

            logger.info(f"TTS synthesized {len(audio_bytes)} bytes (latency: {latency_ms:.2f}ms)")

            return TextToSpeechResponse(
                audio=audio_bytes,
                latency_ms=int(latency_ms),
                language=language,
            )

        except Exception as e:
            logger.error(f"TTS error: {e}")
            raise


class ElevenLabsTextToSpeechService(TextToSpeechService):
    """
    ElevenLabs TTS for cost-effective, natural sounding audio.
    Lower latency than Google for some use cases.
    """

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.elevenlabs.io/v1"
        import requests
        self.session = requests.Session()
        self.session.headers.update({"xi-api-key": api_key})
        logger.info("ElevenLabs TTS service initialized")

    async def synthesize(
        self, text: str, language: Language, voice_id: Optional[str] = None
    ) -> TextToSpeechResponse:
        """Synthesize using ElevenLabs"""
        start_time = time.time()

        try:
            # Map languages to ElevenLabs accents
            language_map = {
                Language.ENGLISH: "english",
                Language.HINDI: "hindi",
                Language.TAMIL: "tamil",
            }

            voice_id = voice_id or "21m00Tcm4TlvDq8ikWAM"  # Default voice

            url = f"{self.base_url}/text-to-speech/{voice_id}"
            data = {
                "text": text,
                "model_id": "eleven_monolingual_v1",
                "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
            }

            response = self.session.post(url, json=data)
            response.raise_for_status()

            audio_bytes = response.content
            latency_ms = (time.time() - start_time) * 1000

            logger.info(f"ElevenLabs TTS synthesized {len(audio_bytes)} bytes (latency: {latency_ms:.2f}ms)")

            return TextToSpeechResponse(
                audio=audio_bytes,
                latency_ms=int(latency_ms),
                language=language,
            )

        except Exception as e:
            logger.error(f"ElevenLabs TTS error: {e}")
            raise


# ============================================================================
# Service Factory
# ============================================================================

class SpeechServiceFactory:
    """Factory for creating speech services based on configuration"""

    @staticmethod
    def create_stt_service(
        service_type: str = "google", api_key: Optional[str] = None
    ) -> SpeechToTextService:
        """Create STT service"""
        if service_type == "whisper":
            return WhisperSpeechToTextService(api_key or "")
        return GoogleSpeechToTextService()

    @staticmethod
    def create_tts_service(
        service_type: str = "google", api_key: Optional[str] = None
    ) -> TextToSpeechService:
        """Create TTS service"""
        if service_type == "elevenlabs":
            return ElevenLabsTextToSpeechService(api_key or "")
        return GoogleTextToSpeechService()
