"""
Latency measurement and logging module.
Tracks end-to-end latency for the voice AI agent.
"""

import time
import json
import logging
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path
import os

logger = logging.getLogger(__name__)


class LatencyTracker:
    """Tracks latency at different stages of the voice processing pipeline."""
    
    def __init__(self, session_id: str, enable_logging: bool = True):
        self.session_id = session_id
        self.enable_logging = enable_logging
        self.stages: Dict[str, float] = {}
        self.start_time = time.time()
        
    def mark_stage(self, stage_name: str) -> None:
        """Record the completion time of a stage."""
        elapsed = (time.time() - self.start_time) * 1000  # Convert to milliseconds
        self.stages[stage_name] = elapsed
        logger.info(f"Stage '{stage_name}' completed at {elapsed:.2f}ms")
    
    def get_total_latency(self) -> float:
        """Get total latency in milliseconds."""
        return (time.time() - self.start_time) * 1000
    
    def get_stage_latency(self, stage_name: str) -> Optional[float]:
        """Get latency for a specific stage."""
        return self.stages.get(stage_name)
    
    def get_latency_between_stages(self, stage1: str, stage2: str) -> Optional[float]:
        """Get latency between two stages."""
        if stage1 in self.stages and stage2 in self.stages:
            return self.stages[stage2] - self.stages[stage1]
        return None
    
    def export_metrics(self) -> Dict[str, Any]:
        """Export latency metrics as a dictionary."""
        total_latency = self.get_total_latency()
        
        # Calculate stage-specific latencies
        stage_latencies = {}
        stages_list = list(self.stages.keys())
        stage_latencies["speech_recognition"] = self.stages.get("speech_to_text", 0)
        stage_latencies["language_detection"] = self.get_latency_between_stages(
            "speech_to_text", "language_detection"
        )
        stage_latencies["agent_reasoning"] = self.get_latency_between_stages(
            "language_detection", "agent_reasoning"
        )
        stage_latencies["tool_orchestration"] = self.get_latency_between_stages(
            "agent_reasoning", "tool_orchestration"
        )
        stage_latencies["text_to_speech"] = self.get_latency_between_stages(
            "tool_orchestration", "text_to_speech"
        )
        
        return {
            "session_id": self.session_id,
            "timestamp": datetime.utcnow().isoformat(),
            "total_latency_ms": total_latency,
            "target_latency_ms": 450,
            "meets_target": total_latency < 450,
            "stage_latencies": stage_latencies,
            "all_stages": self.stages,
        }
    
    def log_to_file(self, log_file: str = "logs/latency.log") -> None:
        """Log metrics to a file."""
        if not self.enable_logging:
            return
        
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        metrics = self.export_metrics()
        
        with open(log_file, "a") as f:
            f.write(json.dumps(metrics) + "\n")
        
        logger.info(f"Latency metrics logged to {log_file}")
        logger.info(f"Total latency: {metrics['total_latency_ms']:.2f}ms (Target: {metrics['target_latency_ms']}ms)")


class LatencyMiddleware:
    """Middleware for tracking request latency."""
    
    def __init__(self, log_file: str = "logs/latency.log"):
        self.log_file = log_file
    
    async def __call__(self, scope, receive, send):
        """ASGI middleware for latency tracking."""
        if scope["type"] != "http":
            await send(scope, receive, send)
            return
        
        start_time = time.time()
        
        async def send_with_latency(message):
            if message["type"] == "http.response.start":
                latency = (time.time() - start_time) * 1000
                logger.info(f"Request latency: {latency:.2f}ms for {scope['path']}")
            await send(message)
        
        await send(scope, receive, send_with_latency)
