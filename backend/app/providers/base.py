from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ImagePayload:
    evidence_id: str
    title: str
    mime_type: str
    data_bytes: bytes


@dataclass
class InferenceResult:
    raw_text: str
    parsed_json: Dict[str, Any] = field(default_factory=dict)
    token_usage: Dict[str, Any] = field(default_factory=dict)
    latency_ms: float = 0.0
    model_version: str = ""


class ModelAdapter(ABC):
    """Common provider-agnostic interface for multimodal VLM inference."""

    provider_id: str

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True only when required credentials/config are present."""

    @abstractmethod
    def list_models(self) -> List[Dict[str, Any]]:
        """Return catalog of supported vision-capable models for this provider."""

    @abstractmethod
    def run_multimodal_inference(
        self,
        model_name: str,
        prompt: str,
        images: List[ImagePayload],
    ) -> InferenceResult:
        """Execute real multimodal inference and return raw response + usage + latency."""
