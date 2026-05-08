"""Anthropic Claude client with prompt caching and ai_suggestion logging."""

import time
from typing import Any

import anthropic
import psycopg2

from restauro_api.config import Settings


class ClaudeClient:
    def __init__(self, settings: Settings) -> None:
        self._client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        self._model = settings.anthropic_model_default
        self._db_url = settings.database_url

    def complete(
        self,
        *,
        system: str,
        messages: list[dict],
        max_tokens: int = 4096,
        cache_system: bool = True,
        thinking_budget: int | None = None,
    ) -> tuple[str, dict]:
        """
        Send a completion request with optional prompt caching.

        Returns (text_response, usage_dict).
        Logs to restauro.ai_suggestion automatically.
        """
        # Wrap system prompt in a cache block when caching is enabled
        system_param: Any
        if cache_system:
            system_param = [
                {
                    "type": "text",
                    "text": system,
                    "cache_control": {"type": "ephemeral"},
                }
            ]
        else:
            system_param = system

        extra: dict = {}
        if thinking_budget:
            extra["thinking"] = {
                "type": "enabled",
                "budget_tokens": min(thinking_budget, 2000),
            }

        started = time.monotonic()
        response = self._client.messages.create(
            model=self._model,
            max_tokens=max_tokens,
            system=system_param,
            messages=messages,
            **extra,
        )
        latency_ms = int((time.monotonic() - started) * 1000)

        usage = response.usage
        cache_hit = getattr(usage, "cache_read_input_tokens", 0) > 0
        text = next((b.text for b in response.content if hasattr(b, "text")), "")

        self._log_suggestion(
            agent_name="claude_client",
            model=self._model,
            prompt_tokens=usage.input_tokens,
            completion_tokens=usage.output_tokens,
            cache_hit=cache_hit,
            latency_ms=latency_ms,
        )

        return text, {
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "cache_hit": cache_hit,
            "latency_ms": latency_ms,
        }

    def _log_suggestion(
        self,
        *,
        agent_name: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        cache_hit: bool,
        latency_ms: int,
    ) -> None:
        try:
            conn = psycopg2.connect(self._db_url)
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO restauro_ai_suggestion
                            (agent_name, model, prompt_tokens, completion_tokens,
                             cache_hit, latency_ms, create_date)
                        VALUES (%s, %s, %s, %s, %s, %s, NOW())
                        """,
                        (
                            agent_name,
                            model,
                            prompt_tokens,
                            completion_tokens,
                            cache_hit,
                            latency_ms,
                        ),
                    )
            conn.close()
        except Exception:
            pass  # Never let logging crash the main path
