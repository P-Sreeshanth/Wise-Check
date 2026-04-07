import asyncio
import json
from typing import Any

from groq import Groq

from app.config import settings


class LLMClient:
    def __init__(self) -> None:
        if settings.groq_api_key:
            self.client = Groq(api_key=settings.groq_api_key)
        else:
            self.client = None

    async def reason(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        if self.client:
            try:
                return await asyncio.to_thread(self._groq_chat, system_prompt, user_prompt)
            except Exception as e:
                print(f"Error: {e}")
                return self._fallback(user_prompt)
        return self._fallback(user_prompt)

    def _groq_chat(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        try:
            completion = self.client.chat.completions.create(
                model=settings.groq_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0,
                max_tokens=1000,
            )

            content = completion.choices[0].message.content
            parsed = json.loads(content)
            return {
                "verdict": parsed.get("verdict", "INSUFFICIENT_EVIDENCE"),
                "confidence": float(parsed.get("confidence", 50)),
                "rationale": parsed.get("rationale", "Unable to determine"),
            }
        except Exception as e:
            print(f"Groq error: {e}")
            return self._fallback(user_prompt)

    @staticmethod
    def _fallback(text: str) -> dict[str, Any]:
        lowered = text.lower()
        if "cures cancer" in lowered or "always" in lowered:
            return {
                "verdict": "FALSE",
                "confidence": 78.0,
                "rationale": "Extraordinary or absolute health claims are usually false without strong evidence.",
            }
        return {
            "verdict": "INSUFFICIENT_EVIDENCE",
            "confidence": 45.0,
            "rationale": "No API key configured; fallback heuristic used.",
        }
