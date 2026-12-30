"""Tests for reaching a model over the OpenAI-style chat API, with a small server in its place."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from fletcher.api import create_app
from fletcher.chat import ChatModel

ONE_BAR = "Tempo_100 Bar_None Position_3 PitchDrum_36 Velocity_99"


@pytest.fixture
def model_server():
    """Answers every request with `server.answer`, and keeps the requests."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.server.requests.append((self.path, body))
            status, answer = self.server.answer
            data = answer.encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.requests = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def ask(address):
    client = TestClient(create_app(chat=ChatModel(address, "tiny")))
    return client.post("/api/patterns", json={"description": "funk, 1 bar"})


def address_of(server):
    return f"http://127.0.0.1:{server.server_port}/v1"


def test_a_model_behind_the_chat_api_writes_the_pattern(model_server):
    reply = {"choices": [{"message": {"role": "assistant", "content": ONE_BAR}}]}
    model_server.answer = (200, json.dumps(reply))

    response = ask(address_of(model_server))

    assert response.status_code == 200
    assert response.json()["pattern"]["tempo"] == 100
    [(path, body)] = model_server.requests
    assert path == "/v1/chat/completions"
    assert body["model"] == "tiny"
    assert body["messages"][0]["role"] == "system"
    assert body["max_tokens"] > 0
    assert body["stop"] == ["\n"]


def test_a_model_that_is_not_running_gets_a_clear_message(model_server):
    address = address_of(model_server)
    model_server.shutdown()
    model_server.server_close()

    response = ask(address)

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Can't reach the model that writes patterns. Check that Ollama is running, then try again."
    )


def test_a_model_that_is_not_installed_gets_a_clear_message(model_server):
    model_server.answer = (404, '{"error": {"message": "model \\"tiny\\" not found"}}')

    response = ask(address_of(model_server))

    assert response.status_code == 503
    assert response.json()["detail"] == ("The model tiny isn't installed. Run: ollama pull tiny")
    assert len(model_server.requests) == 1


@pytest.mark.parametrize(
    "choice",
    [
        {"message": {"content": None}},
        {"message": {"content": ONE_BAR.removesuffix("99") + "9"}, "finish_reason": "length"},
    ],
    ids=["empty", "cut off"],
)
def test_an_empty_or_unfinished_reply_is_tried_again(model_server, choice):
    model_server.answer = (200, json.dumps({"choices": [choice]}))

    response = ask(address_of(model_server))

    assert response.status_code == 502
    assert len(model_server.requests) == 3


@pytest.mark.parametrize("answer", [(500, "out of memory"), (200, "not json"), (200, "{}")])
def test_a_model_that_fails_gets_a_clear_message(model_server, answer):
    model_server.answer = answer

    response = ask(address_of(model_server))

    assert response.status_code == 503
    assert response.json()["detail"] == "The model that writes patterns failed. Try again."
