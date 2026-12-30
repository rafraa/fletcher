"""Access to language models. Everything that needs a model goes through a `Chat`."""

import os
from typing import Literal, Protocol, TypedDict

import httpx

LONGEST_WAIT = 120  # seconds


class Message(TypedDict):
    role: Literal["system", "user", "assistant"]
    content: str


class ModelUnavailable(RuntimeError):
    """The model can't answer. The message can be shown as it is."""


class ReplyCutOff(RuntimeError):
    """The reply reached its limit before the model was done."""


class Chat(Protocol):
    def __call__(self, messages: list[Message], limit: int, stop: str | None = None) -> str:
        """Send a conversation and get the model's reply. Raises `ModelUnavailable`, or
        `ReplyCutOff` if it isn't done after `limit` tokens.

        If the last message is the assistant's, the model carries on from it, and the reply is
        only what comes next. The reply ends before `stop`.
        """


class ChatModel:
    """A model behind an OpenAI-style chat API, such as Ollama's."""

    def __init__(self, address: str, name: str):
        self.address = address.rstrip("/")
        self.name = name

    def __call__(self, messages: list[Message], limit: int, stop: str | None = None) -> str:
        try:
            response = httpx.post(
                f"{self.address}/chat/completions",
                json={
                    "model": self.name,
                    "messages": messages,
                    "temperature": 0.8,
                    "max_tokens": limit,
                    "stop": [stop] if stop else None,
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
            choice = response.json()["choices"][0]
            reply = choice["message"]["content"] or ""
        except (httpx.HTTPStatusError, ValueError, LookupError, TypeError) as error:
            raise ModelUnavailable("The model that writes patterns failed. Try again.") from error
        if choice.get("finish_reason") == "length":
            raise ReplyCutOff(f"cut off after {limit} tokens")
        return reply


def model_from_environment() -> ChatModel:
    """The model named by FLETCHER_MODEL at FLETCHER_MODEL_URL, by default qwen3:4b in Ollama."""
    return ChatModel(
        os.environ.get("FLETCHER_MODEL_URL", "http://127.0.0.1:11434/v1"),
        os.environ.get("FLETCHER_MODEL", "qwen3:4b"),
    )
