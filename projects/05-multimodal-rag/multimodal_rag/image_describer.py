"""Image description: describe figures with a local vision model via Ollama.

Uses core.llm.LLMClient with gemma3:4b (which has vision capability) to
describe PDF page images. The description is returned as text that can be
embedded and indexed like any other chunk.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
from typing import Protocol

from core.llm import LLMResponse


class ChatModel(Protocol):
    def chat(self, messages, system=None, temperature=0.0, max_tokens=512, tag=""): ...


@dataclass
class ImageDescription:
    page: int
    description: str
    llm: LLMResponse | None = None


class ImageDescriber:
    def __init__(self, llm: ChatModel, model_name: str = "gemma3:4b"):
        self.llm = llm
        self.model_name = model_name

    def describe_image(self, image_path: str, page: int) -> ImageDescription:
        """Describe a PDF page image using a vision model.

        The image is sent as a base64-encoded data URL in the user message.
        gemma3:4b supports vision input through Ollama's chat API.
        """
        with open(image_path, "rb") as f:
            image_b64 = base64.b64encode(f.read()).decode("utf-8")

        system = """You are an assistant that describes figures and diagrams
from PDF pages. Describe what is visible in the image: charts, graphs, tables,
diagrams, and any text that can be read. Focus on factual content that could
help answer questions about the document. Be concise but complete."""

        user_msg = {
            "role": "user",
            "content": (
                f"Describe this PDF page (page {page}). What tables, figures, charts, "
                f"or diagrams are visible? What data or information do they contain?"
            ),
            "images": [image_b64],
        }

        response = self.llm.chat(
            [user_msg],
            system=system,
            temperature=0.0,
            max_tokens=300,
            tag="image_description",
        )

        return ImageDescription(
            page=page,
            description=response.text.strip(),
            llm=response,
        )
