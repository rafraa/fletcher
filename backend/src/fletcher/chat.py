"""Access to language models. Everything that needs a model goes through a `Chat`."""

import os
from collections.abc import Callable
from typing import Literal, TypedDict

import httpx

LONGEST_WAIT = 120  # seconds
# Room for eight bars of a busy pattern, so that a model that never stops is cut off.
LONGEST_REPLY = 6000  # tokens


class Message(TypedDict):
    role: Literal["system", "user", "assistant"]
    content: str


Chat = Callable[[list[Message]], str]
"""Send a conversation and get the model's reply. Raises `ModelUnavailable`."""


class ModelUnavailable(RuntimeError):
    """The model can't answer. The message can be shown as it is."""


class ChatModel:
    """A model behind an OpenAI-style chat API, such as Ollama's."""

    def __init__(self, address: str, name: str):
        self.address = address.rstrip("/")
        self.name = name

    def __call__(self, messages: list[Message]) -> str:
        try:
            response = httpx.post(
                f"{self.address}/chat/completions",
                json={
                    "model": self.name,
                    "messages": messages,
                    "temperature": 0.8,
                    "max_tokens": LONGEST_REPLY,
                    "reasoning_effort": "none",
                },
                timeout=LONGEST_WAIT,
            )
        except httpx.ReadTimeout as error:
            raise ModelUnavailable(
                "The model that writes patterns took too long. Try again, or ask for fewer bars."
            ) from error
        except httpx.TransportError as error:
            raise ModelUnavailable(
                "Can't reach the model that writes patterns. "
                "Check that Ollama is running, then try again."
            ) from error
        if response.status_code == 404:
            raise ModelUnavailable(
                f"The model {self.name} isn't installed. Run: ollama pull {self.name}"
            )
        try:
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
        except (httpx.HTTPStatusError, ValueError, LookupError, TypeError) as error:
            raise ModelUnavailable("The model that writes patterns failed. Try again.") from error


def model_from_environment() -> ChatModel:
    """The model named by FLETCHER_MODEL at FLETCHER_MODEL_URL, by default qwen3:4b in Ollama."""
    return ChatModel(
        os.environ.get("FLETCHER_MODEL_URL", "http://127.0.0.1:11434/v1"),
        os.environ.get("FLETCHER_MODEL", "qwen3:4b"),
    )
