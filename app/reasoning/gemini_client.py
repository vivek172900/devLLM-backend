"""
Gemini client using google-generativeai directly.
API key is read fresh from settings on every server start.
"""

from __future__ import annotations
import asyncio
import logging
import google.generativeai as genai
from app.core.config import get_settings

logger = logging.getLogger("devllm.reasoning.gemini")

_model = None
_configured_key: str | None = None


def get_model():
    global _model, _configured_key
    settings = get_settings()

    # Reconfigure if key changed (e.g. after .env update + server restart)
    if _configured_key != settings.GEMINI_API_KEY:
        logger.info(f"📦 Configuring Gemini — model={settings.GEMINI_MODEL} key={settings.GEMINI_API_KEY[:12]}...")
        genai.configure(api_key=settings.GEMINI_API_KEY)
        _model = genai.GenerativeModel(settings.GEMINI_MODEL)
        _configured_key = settings.GEMINI_API_KEY
        logger.info("✅ Gemini model ready")

    return _model


async def generate(prompt: str, temperature: float = 0.2) -> str:
    """Send a prompt to Gemini and return the response text."""
    logger.debug(f"🤖 Calling Gemini | prompt_chars={len(prompt)}")
    model = get_model()

    loop = asyncio.get_event_loop()
    try:
        response = await loop.run_in_executor(
            None,
            lambda: model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(temperature=temperature),
            ),
        )
        text = response.text
        logger.debug(f"✅ Gemini responded — {len(text)} chars")
        return text
    except Exception as exc:
        logger.error(f"❌ Gemini call failed: {exc}")
        raise RuntimeError(f"Gemini generation failed: {exc}") from exc
