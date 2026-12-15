"""Agentic RAG pipeline: question -> agent loop -> answer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from agentic_rag.agent import Agent


class ChatModel(Protocol):
    def chat(self, messages, system=None, temperature=0.0, max_tokens=512, tag=""): ...


@dataclass
class AgenticRAGAnswer:
    question: str
    answer: str
    steps: int
    loop_detected: bool
    max_steps_reached: bool
    tokens_in: int
    tokens_out: int
    cost_usd: float
    step_details: list[dict]


class AgenticRAGPipeline:
    def __init__(self, agent: Agent):
        self.agent = agent

    def ask(self, question: str) -> AgenticRAGAnswer:
        agent_answer = self.agent.run(question)
        return AgenticRAGAnswer(
            question=agent_answer.question,
            answer=agent_answer.answer,
            steps=len(agent_answer.steps),
            loop_detected=agent_answer.loop_detected,
            max_steps_reached=agent_answer.max_steps_reached,
            tokens_in=agent_answer.total_tokens_in,
            tokens_out=agent_answer.total_tokens_out,
            cost_usd=agent_answer.total_cost,
            step_details=[
                {
                    "step": s.step,
                    "tool": s.tool,
                    "input": s.input,
                    "result": s.result[:200],
                    "success": s.success,
                }
                for s in agent_answer.steps
            ],
        )
