"""
Latency tracking and performance monitoring.
Critical for meeting 450ms end-to-end latency target.
"""

import time
import logging
from typing import Dict, Optional, List
from contextlib import contextmanager
from datetime import datetime
import json
from dataclasses import dataclass, asdict
from enum import Enum


logger = logging.getLogger(__name__)


class PipelineStage(str, Enum):
    """Stages in the voice processing pipeline"""
    STT = "stt"
    LANGUAGE_DETECTION = "language_detection"
    AGENT_REASONING = "agent_reasoning"
    TOOL_EXECUTION = "tool_execution"
    TTS = "tts"
    WEBSOCKET_SEND = "websocket_send"
    TOTAL = "total"


@dataclass
class LatencyMeasurement:
    """Single latency measurement"""
    stage: str
    duration_ms: float
    timestamp: datetime
    details: Optional[Dict] = None


class LatencyTracker:
    """
    Tracks latency across all pipeline stages.
    Provides detailed metrics for optimization and monitoring.
    """

    def __init__(self, call_id: str):
        self.call_id = call_id
        self.measurements: Dict[str, List[LatencyMeasurement]] = {}
        self.start_time = time.time()
        self.stage_start_times: Dict[str, float] = {}

    @contextmanager
    def measure_stage(self, stage: PipelineStage, details: Optional[Dict] = None):
        """Context manager for measuring stage latency"""
        start = time.time()
        stage_name = stage.value

        try:
            yield
        finally:
            duration_ms = (time.time() - start) * 1000

            measurement = LatencyMeasurement(
                stage=stage_name,
                duration_ms=duration_ms,
                timestamp=datetime.utcnow(),
                details=details,
            )

            if stage_name not in self.measurements:
                self.measurements[stage_name] = []

            self.measurements[stage_name].append(measurement)

            # Log if stage exceeds target
            targets = {
                "stt": 100,
                "language_detection": 50,
                "agent_reasoning": 200,
                "tool_execution": 150,
                "tts": 100,
                "websocket_send": 50,
            }

            target = targets.get(stage_name, float("inf"))
            if duration_ms > target:
                logger.warning(
                    f"Stage {stage_name} exceeded target: {duration_ms:.2f}ms > {target}ms"
                )

    def get_total_latency(self) -> float:
        """Calculate total pipeline latency"""
        return (time.time() - self.start_time) * 1000

    def get_stage_latency(self, stage: PipelineStage) -> float:
        """Get average latency for a specific stage"""
        stage_name = stage.value
        measurements = self.measurements.get(stage_name, [])

        if not measurements:
            return 0.0

        return sum(m.duration_ms for m in measurements) / len(measurements)

    def get_summary(self) -> Dict:
        """Get latency summary for all stages"""
        total = self.get_total_latency()

        summary = {
            "call_id": self.call_id,
            "total_latency_ms": round(total, 2),
            "target_met": total <= 450,
            "stages": {},
        }

        for stage, measurements in self.measurements.items():
            durations = [m.duration_ms for m in measurements]
            summary["stages"][stage] = {
                "avg_ms": round(sum(durations) / len(durations), 2) if durations else 0,
                "min_ms": round(min(durations), 2) if durations else 0,
                "max_ms": round(max(durations), 2) if durations else 0,
                "count": len(measurements),
                "total_ms": round(sum(durations), 2),
            }

        return summary

    def log_summary(self):
        """Log latency summary"""
        summary = self.get_summary()
        logger.info(f"Latency Summary: {json.dumps(summary, indent=2)}")


class MetricsCollector:
    """
    Collects and aggregates performance metrics across calls.
    Provides insights for system optimization.
    """

    def __init__(self):
        self.call_metrics: List[Dict] = []
        self.aggregate_metrics: Dict = {}

    def add_call_metrics(self, call_id: str, metrics: Dict):
        """Add metrics for a completed call"""
        self.call_metrics.append({"call_id": call_id, "metrics": metrics})
        self._update_aggregates()

    def _update_aggregates(self):
        """Update aggregate statistics"""
        if not self.call_metrics:
            return

        total_latencies = [m["metrics"]["total_latency_ms"] for m in self.call_metrics]
        stt_latencies = [
            m["metrics"].get("stages", {}).get("stt", {}).get("avg_ms", 0)
            for m in self.call_metrics
        ]
        agent_latencies = [
            m["metrics"].get("stages", {}).get("agent_reasoning", {}).get("avg_ms", 0)
            for m in self.call_metrics
        ]
        tts_latencies = [
            m["metrics"].get("stages", {}).get("tts", {}).get("avg_ms", 0)
            for m in self.call_metrics
        ]

        def safe_avg(values):
            return sum(values) / len(values) if values else 0

        self.aggregate_metrics = {
            "total_calls": len(self.call_metrics),
            "avg_total_latency_ms": round(safe_avg(total_latencies), 2),
            "min_total_latency_ms": round(min(total_latencies), 2) if total_latencies else 0,
            "max_total_latency_ms": round(max(total_latencies), 2) if total_latencies else 0,
            "target_achievement_rate": round(
                sum(1 for l in total_latencies if l <= 450) / len(total_latencies) * 100, 2
            )
            if total_latencies
            else 0,
            "avg_stt_latency_ms": round(safe_avg(stt_latencies), 2),
            "avg_agent_latency_ms": round(safe_avg(agent_latencies), 2),
            "avg_tts_latency_ms": round(safe_avg(tts_latencies), 2),
            "timestamp": datetime.utcnow().isoformat(),
        }

    def get_aggregates(self) -> Dict:
        """Get aggregate metrics"""
        return self.aggregate_metrics

    def log_aggregates(self):
        """Log aggregate metrics"""
        logger.info(f"Aggregate Metrics: {json.dumps(self.aggregate_metrics, indent=2)}")


# Global metrics collector
metrics_collector = MetricsCollector()


def create_latency_tracker(call_id: str) -> LatencyTracker:
    """Factory function for creating latency trackers"""
    return LatencyTracker(call_id)
