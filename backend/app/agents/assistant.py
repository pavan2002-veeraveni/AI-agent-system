from __future__ import annotations

from dataclasses import dataclass

from app.llm.client import LLMClient
from app.llm.prompts import (
    MEMORY_ASSISTANT_SYSTEM_PROMPT,
    STATELESS_ASSISTANT_SYSTEM_PROMPT,
)


@dataclass
class AssistantResponse:
    reply: str
    agent_level: str
    llm_provider: str


class StatelessAssistant:
    """
    Task 1 – Level L0 Stateless Assistant.
    - Accepts a single user prompt.
    - Sends one completion request to the configured LLM.
    - No memory, no tools, no autonomous loop.
    """

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm = llm_client or LLMClient()

    async def ask(self, prompt: str) -> AssistantResponse:
        reply = await self.llm.complete_text(
            system_prompt=STATELESS_ASSISTANT_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )
        return AssistantResponse(
            reply=reply,
            agent_level="L0",
            llm_provider=self.llm.provider_name,
        )


class MemoryAssistant:
    """
    Level L1 Assistant with conversation history and persistent long-term memory.
    Still does not execute tools or run autonomous loops.
    """

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm = llm_client or LLMClient()

    async def chat(
        self,
        messages: list[dict[str, str]],
        long_term_context: str = "",
    ) -> AssistantResponse:
        system_prompt = MEMORY_ASSISTANT_SYSTEM_PROMPT
        if long_term_context:
            system_prompt = f"{system_prompt}\n\n{long_term_context}"
        reply = await self.llm.complete_text(
            system_prompt=system_prompt,
            messages=messages,
        )
        return AssistantResponse(
            reply=reply,
            agent_level="L1",
            llm_provider=self.llm.provider_name,
        )
