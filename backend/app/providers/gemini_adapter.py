import base64
import time
from typing import Any, Dict, List

from app.config import settings
from app.providers.base import ImagePayload, InferenceResult, ModelAdapter


GEMINI_MODELS: List[Dict[str, Any]] = [
    {
        "provider": "gemini",
        "model_name": "gemini-4-hydrogen",
        "display_name": "Gemini 4 Hydrogen",
        "model_version": "gemini-4-hydrogen",
        "input_capabilities": ["text", "image"],
        "notes": "Fast, balanced multimodal reasoning model (default).",
    },
    {
        "provider": "gemini",
        "model_name": "gemini-4-argon",
        "display_name": "Gemini 4 Argon",
        "model_version": "gemini-4-argon",
        "input_capabilities": ["text", "image"],
        "notes": "Efficient frontier reasoning model for fast research loops.",
    },
    {
        "provider": "gemini",
        "model_name": "gemini-4-neon",
        "display_name": "Gemini 4 Neon",
        "model_version": "gemini-4-neon",
        "input_capabilities": ["text", "image"],
        "notes": "Frontier-level intelligence with fast end-to-end completion.",
    },
    {
        "provider": "gemini",
        "model_name": "gemini-4-carbon",
        "display_name": "Gemini 4 Carbon",
        "model_version": "gemini-4-carbon",
        "input_capabilities": ["text", "image"],
        "notes": "Strongest frontier reasoning model for complex multimodal tasks.",
    },
    {
        "provider": "gemini",
        "model_name": "gemini-3.5-flash-lite",
        "display_name": "Gemini 3.5 Flash-Lite",
        "model_version": "gemini-3.5-flash-lite",
        "input_capabilities": ["text", "image"],
        "notes": "Lowest-cost, high-throughput multimodal model.",
    },
]


class GeminiAdapter(ModelAdapter):
    """Google Gemini multimodal adapter using the current google-genai Interactions API."""

    provider_id = "gemini"

    def __init__(self, api_key: str | None = None):
        self._api_key = (api_key if api_key is not None else settings.gemini_api_key).strip()

    def is_configured(self) -> bool:
        return bool(self._api_key)

    def list_models(self) -> List[Dict[str, Any]]:
        status = "configured" if self.is_configured() else "unconfigured"
        return [{**m, "configuration_status": status} for m in GEMINI_MODELS]

    def run_multimodal_inference(
        self,
        model_name: str,
        prompt: str,
        images: List[ImagePayload],
    ) -> InferenceResult:
        if not self.is_configured():
            raise RuntimeError(
                "Gemini provider is unconfigured: GEMINI_API_KEY is missing in .env or environment."
            )

        from google import genai

        supported = {m["model_name"] for m in GEMINI_MODELS}
        if model_name not in supported:
            raise ValueError(f"Unsupported Gemini model '{model_name}'. Supported: {sorted(supported)}")

        input_blocks: List[Dict[str, Any]] = [{"type": "text", "text": prompt}]
        for img in images:
            input_blocks.append(
                {
                    "type": "text",
                    "text": f"Visual Evidence ID: {img.evidence_id} ({img.title})",
                }
            )
            input_blocks.append(
                {
                    "type": "image",
                    "data": base64.b64encode(img.data_bytes).decode("utf-8"),
                    "mime_type": img.mime_type,
                }
            )

        client = genai.Client(api_key=self._api_key)
        t0 = time.perf_counter()
        try:
            interaction = client.interactions.create(
                model=model_name,
                input=input_blocks,
                store=False,
            )
        except Exception as exc:
            safe_msg = str(exc).replace(self._api_key, "***") if self._api_key else str(exc)
            raise RuntimeError(f"Gemini inference error: {safe_msg}") from exc
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        raw_text = (getattr(interaction, "output_text", None) or "").strip()
        usage_obj = getattr(interaction, "usage", None)
        token_usage: Dict[str, Any] = {}
        if usage_obj is not None:
            for attr in ("input_tokens", "output_tokens", "total_tokens"):
                val = getattr(usage_obj, attr, None)
                if val is not None:
                    token_usage[attr] = val

        return InferenceResult(
            raw_text=raw_text,
            parsed_json={
                "interaction_id": getattr(interaction, "id", None),
                "status": getattr(interaction, "status", None),
            },
            token_usage=token_usage,
            latency_ms=latency_ms,
            model_version=model_name,
        )
