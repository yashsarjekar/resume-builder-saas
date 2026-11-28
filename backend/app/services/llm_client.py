"""
Provider-agnostic LLM client with a free-first fallback chain.

Every AI feature in the app goes through ``llm_client.complete()``.  The
client tries providers in order and moves to the next one on rate limits,
timeouts, 5xx errors or empty output, so a single free tier running out
never takes a feature down.

Default order:  gemini → groq → openrouter → anthropic
  * gemini      – Google AI Studio free tier (OpenAI-compatible endpoint)
  * groq        – Groq free tier (very fast, smaller per-minute token budget)
  * openrouter  – OpenRouter ":free" models
  * anthropic   – paid, used only as last resort when ANTHROPIC_API_KEY is set
                  and LLM_ALLOW_PAID_FALLBACK=true

Providers without an API key are skipped.  Model names are env-configurable
because free-tier model line-ups change frequently.
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from typing import Optional

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


class LLMError(Exception):
    """Raised when every configured provider failed."""


@dataclass
class _Provider:
    name: str
    base_url: str
    api_key: Optional[str]
    model: str
    long_model: str           # used for long-form tasks (blog posts)
    max_output_tokens: int    # hard cap we send to this provider
    extra_headers: dict


# Status codes worth retrying on the same provider once before moving on
_RETRYABLE = {408, 429, 500, 502, 503, 504}


def _rate_limit_wait_seconds(resp: "httpx.Response") -> Optional[float]:
    """How long a 429 asks us to wait (Retry-After header or 'try again in 26.8s')."""
    header = resp.headers.get("retry-after")
    if header:
        try:
            return float(header)
        except ValueError:
            pass
    m = re.search(r"try again in (?:(\d+)m)?([\d.]+)s", resp.text)
    if m:
        return int(m.group(1) or 0) * 60 + float(m.group(2))
    return None


class LLMClient:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.timeout = httpx.Timeout(self.settings.LLM_TIMEOUT_SECONDS, connect=10.0)
        self._http = httpx.Client(timeout=self.timeout)
        self._anthropic = None

    # ── provider registry ────────────────────────────────────────────────

    def _providers(self) -> dict[str, _Provider]:
        s = self.settings
        return {
            "gemini": _Provider(
                name="gemini",
                base_url="https://generativelanguage.googleapis.com/v1beta/openai",
                api_key=s.GEMINI_API_KEY,
                model=s.GEMINI_MODEL,
                long_model=s.GEMINI_LONG_MODEL or s.GEMINI_MODEL,
                max_output_tokens=16000,
                extra_headers={},
            ),
            "groq": _Provider(
                name="groq",
                base_url="https://api.groq.com/openai/v1",
                api_key=s.GROQ_API_KEY,
                model=s.GROQ_MODEL,
                long_model=s.GROQ_LONG_MODEL or s.GROQ_MODEL,
                max_output_tokens=16000,
                extra_headers={},
            ),
            "openrouter": _Provider(
                name="openrouter",
                base_url="https://openrouter.ai/api/v1",
                api_key=s.OPENROUTER_API_KEY,
                model=s.OPENROUTER_MODEL,
                long_model=s.OPENROUTER_LONG_MODEL or s.OPENROUTER_MODEL,
                max_output_tokens=12000,
                extra_headers={"HTTP-Referer": s.SITE_URL, "X-Title": "Resume Builder"},
            ),
        }

    def _order(self, task: str) -> list[str]:
        raw = self.settings.LLM_PROVIDER_ORDER
        if task == "long" and self.settings.LLM_LONG_PROVIDER_ORDER:
            raw = self.settings.LLM_LONG_PROVIDER_ORDER
        order = [p.strip().lower() for p in raw.split(",") if p.strip()]
        if (
            self.settings.LLM_ALLOW_PAID_FALLBACK
            and self.settings.ANTHROPIC_API_KEY
            and "anthropic" not in order
        ):
            order.append("anthropic")
        return order

    def available_providers(self, task: str = "general") -> list[str]:
        providers = self._providers()
        out = []
        for name in self._order(task):
            if name == "anthropic":
                if self.settings.ANTHROPIC_API_KEY:
                    out.append(name)
            elif name in providers and providers[name].api_key:
                out.append(name)
        return out

    # ── public API ───────────────────────────────────────────────────────

    def complete(
        self,
        system: str,
        user: str,
        max_tokens: int = 4096,
        task: str = "general",
        temperature: float = 0.7,
        max_rate_limit_wait: float = 0,
    ) -> str:
        """
        Return the model's text reply.

        task="long" selects each provider's long-form model and the
        LLM_LONG_PROVIDER_ORDER chain (used by the blog generator).

        max_rate_limit_wait: for background jobs, wait up to this many seconds
        when a free provider says "rate limited, retry in Ns" instead of
        falling through to the next (possibly paid) provider. Keep 0 for
        user-facing requests so nobody waits.
        """
        errors: list[str] = []
        providers = self._providers()
        chain = self.available_providers(task)
        if not chain:
            raise LLMError(
                "No LLM provider configured. Set GEMINI_API_KEY, GROQ_API_KEY "
                "or OPENROUTER_API_KEY (all have free tiers)."
            )

        for name in chain:
            t0 = time.time()
            try:
                if name == "anthropic":
                    text = self._call_anthropic(system, user, max_tokens, task, temperature)
                else:
                    text = self._call_openai_compatible(
                        providers[name], system, user, max_tokens, task, temperature,
                        max_rate_limit_wait,
                    )
                if not text or not text.strip():
                    raise LLMError("empty response")
                logger.info(f"LLM {name} ok in {time.time() - t0:.1f}s (task={task})")
                return text
            except Exception as exc:  # noqa: BLE001 — fall through to next provider
                msg = f"{name}: {type(exc).__name__}: {str(exc)[:300]}"
                logger.warning(f"LLM provider failed — {msg}")
                errors.append(msg)

        raise LLMError("All LLM providers failed: " + " | ".join(errors))

    # ── provider implementations ─────────────────────────────────────────

    def _call_openai_compatible(
        self,
        p: _Provider,
        system: str,
        user: str,
        max_tokens: int,
        task: str,
        temperature: float,
        max_rate_limit_wait: float = 0,
    ) -> str:
        model = p.long_model if task == "long" else p.model
        payload: dict = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": min(max_tokens, p.max_output_tokens),
            "temperature": temperature,
        }
        # Gemini 2.5 "thinking" tokens count against max_tokens and can
        # truncate the answer; disable/limit thinking when configured.
        effort = {
            "gemini": self.settings.GEMINI_REASONING_EFFORT,
            "groq": self.settings.GROQ_REASONING_EFFORT,
        }.get(p.name)
        if effort:
            payload["reasoning_effort"] = effort

        headers = {
            "Authorization": f"Bearer {p.api_key}",
            "Content-Type": "application/json",
            **p.extra_headers,
        }
        url = f"{p.base_url}/chat/completions"

        last_exc: Optional[Exception] = None
        waited = 0.0
        attempt = -1
        while attempt < 1:
            attempt += 1
            try:
                resp = self._http.post(url, json=payload, headers=headers)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                time.sleep(2)
                continue

            if resp.status_code == 400 and "reasoning_effort" in payload:
                # Model doesn't accept this reasoning setting — retry without it
                payload.pop("reasoning_effort")
                continue
            if resp.status_code == 429 and max_rate_limit_wait > 0:
                wait = _rate_limit_wait_seconds(resp)
                if wait is not None and waited + wait <= max_rate_limit_wait:
                    logger.info(f"{p.name} rate limited — waiting {wait:.0f}s before retrying")
                    time.sleep(wait + 1)
                    waited += wait + 1
                    attempt -= 1  # a quota wait doesn't use up a retry
                    continue
            if resp.status_code in _RETRYABLE and attempt == 0:
                last_exc = LLMError(f"HTTP {resp.status_code}: {resp.text[:200]}")
                time.sleep(3)
                continue
            if resp.status_code >= 400:
                raise LLMError(f"HTTP {resp.status_code}: {resp.text[:300]}")

            data = resp.json()
            choices = data.get("choices") or []
            if not choices:
                raise LLMError(f"no choices in response: {str(data)[:200]}")
            content = (choices[0].get("message") or {}).get("content") or ""
            if isinstance(content, list):  # some providers return content parts
                content = "".join(
                    part.get("text", "") for part in content if isinstance(part, dict)
                )
            return content

        raise last_exc or LLMError("request failed")

    def _call_anthropic(
        self,
        system: str,
        user: str,
        max_tokens: int,
        task: str,
        temperature: float,
    ) -> str:
        if self._anthropic is None:
            from anthropic import Anthropic

            self._anthropic = Anthropic(api_key=self.settings.ANTHROPIC_API_KEY)
        model = (
            self.settings.ANTHROPIC_LONG_MODEL
            if task == "long"
            else self.settings.ANTHROPIC_MODEL
        )
        resp = self._anthropic.messages.create(
            model=model,
            max_tokens=max_tokens,
            system=system,
            temperature=temperature,
            messages=[{"role": "user", "content": user}],
        )
        return resp.content[0].text


llm_client = LLMClient()
