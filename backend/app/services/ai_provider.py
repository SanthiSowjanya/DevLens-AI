"""Pluggable AI provider layer supporting Google Gemini, OpenAI, and local fallback."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import AsyncGenerator

import httpx

from app.config import Settings
from app.schemas import AnalysisResult, ProviderChoice
from app.services.local_analyzer import analyze_locally, answer_question_locally

logger = logging.getLogger(__name__)

REVIEW_SYSTEM_PROMPT = """You are DevLens AI, a principal software engineer performing a rigorous code and PR review.
Return STRICT JSON matching this exact schema (no markdown fences, no commentary outside JSON):
{
  "summary": "2-3 sentence executive summary of code quality and risk",
  "overall_score": 0-100,
  "security_score": 0-100,
  "performance_score": 0-100,
  "maintainability_score": 0-100,
  "complexity_grade": "A" | "B" | "C" | "D" | "F",
  "risk_level": "critical" | "high" | "medium" | "low",
  "findings": [
    {
      "rule_id": "SHORT-ID",
      "severity": "critical" | "high" | "medium" | "low" | "info",
      "category": "security" | "performance" | "bug" | "maintainability" | "style",
      "title": "Concise issue title",
      "description": "Why this matters technically",
      "line_start": integer or null,
      "line_end": integer or null,
      "snippet": "short relevant code line(s) or null",
      "suggestion": "Actionable remediation advice",
      "patch_code": "improved code snippet or null",
      "confidence": 1-100
    }
  ]
}
Be accurate, practical, and prioritize genuine bugs, security issues, and performance risks."""


def _extract_json_object(raw_text: str) -> dict:
    """Extract a JSON object even if an LLM wraps it in markdown fences."""
    cleaned = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


class AIProviderService:
    """Routes code reviews and contextual chat to Gemini, OpenAI, or the local analyzer."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def available_providers(self) -> list[str]:
        providers = ["local"]
        if self.settings.gemini_api_key:
            providers.insert(0, "gemini")
        if self.settings.openai_api_key:
            providers.insert(0 if not self.settings.gemini_api_key else 1, "openai")
        return providers

    def select_provider(self, requested: ProviderChoice = "auto") -> str:
        if requested == "local":
            return "local"
        if requested == "gemini" and self.settings.gemini_api_key:
            return "gemini"
        if requested == "openai" and self.settings.openai_api_key:
            return "openai"
        return self.settings.resolved_provider

    async def analyze_code(
        self,
        *,
        code: str,
        language: str,
        input_mode: str,
        focus_areas: list[str],
        requested_provider: ProviderChoice = "auto",
    ) -> AnalysisResult:
        provider = self.select_provider(requested_provider)
        user_prompt = (
            f"Analyze the following {language} {input_mode}.\n"
            f"Focus areas: {', '.join(focus_areas)}.\n"
            f"Code (numbered lines):\n"
            + "\n".join(f"{i + 1}: {line}" for i, line in enumerate(code.splitlines()))
        )

        if provider == "gemini":
            try:
                raw = await self._call_gemini(REVIEW_SYSTEM_PROMPT, user_prompt, json_mode=True)
                parsed = _extract_json_object(raw)
                return AnalysisResult(
                    **parsed,
                    provider_used="gemini",
                    model_used=self.settings.gemini_model,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("Gemini analysis failed, falling back to local engine: %s", exc)

        if provider == "openai":
            try:
                raw = await self._call_openai(REVIEW_SYSTEM_PROMPT, user_prompt, json_mode=True)
                parsed = _extract_json_object(raw)
                return AnalysisResult(
                    **parsed,
                    provider_used="openai",
                    model_used=self.settings.openai_model,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("OpenAI analysis failed, falling back to local engine: %s", exc)

        return analyze_locally(
            code=code,
            language=language,
            input_mode=input_mode,
            focus_areas=focus_areas,
        )

    async def chat_reply(
        self,
        *,
        question: str,
        title: str,
        language: str,
        code: str,
        summary: str,
        overall_score: int,
        findings: list[dict],
        history: list[dict],
        requested_provider: ProviderChoice = "auto",
    ) -> tuple[str, str]:
        provider = self.select_provider(requested_provider)
        system_prompt = (
            "You are DevLens AI, a senior code review assistant. Answer concisely using Markdown "
            "and code blocks when helpful. Ground every claim in the provided code and findings."
        )
        findings_digest = json.dumps(findings[:15], indent=2)
        context_prompt = (
            f"Review Title: {title}\nLanguage: {language}\nOverall Score: {overall_score}/100\n"
            f"Summary: {summary}\n\nFindings:\n{findings_digest}\n\n"
            f"Code excerpt:\n```{language}\n{code[:6000]}\n```\n\n"
            f"User question: {question}"
        )

        if provider == "gemini":
            try:
                text = await self._call_gemini(system_prompt, context_prompt, json_mode=False)
                return text.strip(), "gemini"
            except Exception as exc:  # noqa: BLE001
                logger.warning("Gemini chat failed, falling back to local reply: %s", exc)

        if provider == "openai":
            try:
                text = await self._call_openai(
                    system_prompt, context_prompt, json_mode=False, history=history[-6:]
                )
                return text.strip(), "openai"
            except Exception as exc:  # noqa: BLE001
                logger.warning("OpenAI chat failed, falling back to local reply: %s", exc)

        local_text = answer_question_locally(
            question=question,
            title=title,
            language=language,
            summary=summary,
            overall_score=overall_score,
            findings=findings,
        )
        return local_text, "local"

    async def stream_text_chunks(self, text: str) -> AsyncGenerator[str, None]:
        """Yield smooth word-boundary chunks for SSE streaming UI responsiveness."""
        tokens = re.findall(r"\S+\s*|\n+", text)
        for token in tokens:
            yield token
            await asyncio.sleep(0.012)

    async def _call_gemini(self, system_prompt: str, user_prompt: str, *, json_mode: bool) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent"
        )
        generation_config: dict = {"temperature": 0.2, "maxOutputTokens": 4096}
        if json_mode:
            generation_config["responseMimeType"] = "application/json"

        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": generation_config,
        }
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                url,
                params={"key": self.settings.gemini_api_key},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            return data["candidates"][0]["content"]["parts"][0]["text"]

    async def _call_openai(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        json_mode: bool,
        history: list[dict] | None = None,
    ) -> str:
        url = "https://api.openai.com/v1/chat/completions"
        messages: list[dict] = [{"role": "system", "content": system_prompt}]
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": user_prompt})

        payload: dict = {
            "model": self.settings.openai_model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 3000,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {self.settings.openai_api_key}"},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]
