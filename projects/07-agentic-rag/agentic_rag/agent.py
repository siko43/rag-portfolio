"""Agent loop: LLM selects tools autonomously until answer is found or step limit reached."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Protocol

from agentic_rag.tools import ToolResult


class ChatModel(Protocol):
    def chat(self, messages, system=None, temperature=0.0, max_tokens=512, tag=""): ...


@dataclass
class AgentStep:
    step: int
    tool: str
    input: str
    result: str
    success: bool


@dataclass
class AgentAnswer:
    question: str
    answer: str = ""
    steps: list[AgentStep] = field(default_factory=list)
    total_tokens_in: int = 0
    total_tokens_out: int = 0
    total_cost: float = 0.0
    loop_detected: bool = False
    max_steps_reached: bool = False


MAX_STEPS = 5
MAX_SAME_TOOL_CONSECUTIVE = 3


SYSTEM_PROMPT = """You are an autonomous agent that answers questions by selecting tools.
Available tools:
- document_search: Search documents for information. Input: a search query string.
- sql: Execute a SQL query on a SQLite database. Input: a SELECT SQL statement.
- calculator: Perform arithmetic. Input: a math expression
  (numbers, +, -, *, /, parentheses).
- answer: Provide the final answer. Input: your complete answer text.

Rules:
- You must select exactly one tool per step.
- Reply with ONLY a JSON object: {{"tool": "tool_name", "input": "tool input"}}
- Maximum 5 steps. If you reach 5 steps without answering, stop.
- Do not call the same tool 3 times in a row.
- When you have enough information, use the "answer" tool with your final answer.
- Answer in the same language as the question (Swedish or English).

Question: {question}

Step {step}: What tool do you select and what input do you give it?"""


class Agent:
    def __init__(self, llm: ChatModel, tools: dict[str, object], max_steps: int = MAX_STEPS):
        self.llm = llm
        self.tools = tools
        self.max_steps = max_steps

    def run(self, question: str) -> AgentAnswer:
        answer = AgentAnswer(question=question)
        recent_tools: list[str] = []

        for step in range(1, self.max_steps + 1):
            # Build context from previous steps
            context = (
                "\n".join(f"Step {s.step}: used {s.tool} -> {s.result[:200]}" for s in answer.steps)
                if answer.steps
                else "No previous steps."
            )

            system = SYSTEM_PROMPT.format(question=question, step=step)
            user_msg = (
                f"{context}\n\nStep {step}: What tool do you select and what input do you give it?"
            )

            response = (
                self.llm.chat(
                    [{"role": "user", "content": user_msg}],
                    system=system,
                    temperature=0.0,
                    max_tokens=300,
                    tag="agent",
                )
                if self.llm
                else None
            )

            if response:
                answer.total_tokens_in += response.input_tokens
                answer.total_tokens_out += response.output_tokens
                answer.total_cost += response.cost_usd or 0.0

            # Parse tool selection
            if response:
                try:
                    parsed = json.loads(response.text.strip())
                    tool_name = parsed.get("tool", "")
                    tool_input = parsed.get("input", "")
                except (json.JSONDecodeError, AttributeError):
                    tool_name = "answer"
                    tool_input = response.text.strip()
            else:
                # --no-llm mode: default to answer with the question as input
                tool_name = "answer"
                tool_input = question

            # Check for loop: same tool 3 times in a row
            recent_tools.append(tool_name)
            if len(recent_tools) >= MAX_SAME_TOOL_CONSECUTIVE and all(
                t == recent_tools[-1] for t in recent_tools[-MAX_SAME_TOOL_CONSECUTIVE:]
            ):
                answer.loop_detected = True
                break

            # Execute tool
            if tool_name == "answer":
                answer.answer = tool_input
                break

            tool = self.tools.get(tool_name)
            if tool is None:
                step_result = ToolResult(
                    tool=tool_name, success=False, result="", error=f"Unknown tool: {tool_name}"
                )
            elif tool_name == "document_search":
                step_result = tool.search(tool_input)
            elif tool_name == "sql":
                step_result = tool.execute(tool_input)
            elif tool_name == "calculator":
                step_result = tool.calculate(tool_input)
            else:
                step_result = ToolResult(
                    tool=tool_name, success=False, result="", error=f"Unknown tool: {tool_name}"
                )

            answer.steps.append(
                AgentStep(
                    step=step,
                    tool=tool_name,
                    input=tool_input,
                    result=step_result.result,
                    success=step_result.success,
                )
            )

            if step == self.max_steps:
                answer.max_steps_reached = True
                if not answer.answer:
                    answer.answer = (
                        "Jag kunde inte hitta ett tillräckligt bra svar inom max antal steg."
                    )

        return answer
