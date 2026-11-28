from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import ai_service
import config


def _client(monkeypatch, content="generated response"):
    completion = Mock(return_value=SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))]))
    client = SimpleNamespace(chat=SimpleNamespace(
        completions=SimpleNamespace(create=completion)))
    factory = Mock(return_value=client)
    monkeypatch.setattr(ai_service, "Groq", factory)
    monkeypatch.setattr(config, "GROQ_API_KEY", "test-key")
    return factory, completion


def test_is_available_uses_groq_api_key(monkeypatch):
    monkeypatch.setattr(config, "GROQ_API_KEY", "")
    assert not ai_service.is_available()
    monkeypatch.setattr(config, "GROQ_API_KEY", "configured")
    assert ai_service.is_available()


def test_generate_text_uses_chat_completion_and_temperature(monkeypatch):
    factory, completion = _client(monkeypatch, "  Answer  ")

    assert ai_service.generate_text("system", "question", temperature=0.6) == "Answer"

    factory.assert_called_once_with(api_key="test-key", timeout=30.0, max_retries=0)
    call = completion.call_args.kwargs
    assert call["model"] == config.GROQ_MODEL
    assert call["messages"] == [
        {"role": "system", "content": "system"},
        {"role": "user", "content": "question"},
    ]
    assert call["temperature"] == 0.6
    assert "response_format" not in call


def test_generate_json_requests_json_mode_and_parses_response(monkeypatch):
    _, completion = _client(monkeypatch, '{"ok": true}')

    assert ai_service.generate_json("system", "question") == {"ok": True}
    assert completion.call_args.kwargs["response_format"] == {"type": "json_object"}


@pytest.mark.parametrize("content", ["", "   "])
def test_empty_response_is_not_reported_as_success(monkeypatch, content):
    _client(monkeypatch, content)

    with pytest.raises(ai_service.AIUnavailable, match="Empty response"):
        ai_service.generate_text("system", "question")


def test_invalid_json_is_reported_as_unavailable(monkeypatch):
    _client(monkeypatch, "not json")

    with pytest.raises(ai_service.AIUnavailable, match="invalid JSON"):
        ai_service.generate_json("system", "question")


def test_authentication_error_is_not_retried(monkeypatch):
    class FakeAuthenticationError(Exception):
        status_code = 401

    _, completion = _client(monkeypatch)
    completion.side_effect = FakeAuthenticationError()
    monkeypatch.setattr(ai_service, "AuthenticationError", FakeAuthenticationError)

    with pytest.raises(ai_service.AIUnavailable, match="authentication failed"):
        ai_service.generate_text("system", "question")
    completion.assert_called_once()


def test_temporary_errors_retry_with_bounded_backoff(monkeypatch):
    class TemporaryError(Exception):
        pass

    _, completion = _client(monkeypatch)
    completion.side_effect = [TemporaryError(), TemporaryError(), TemporaryError()]
    monkeypatch.setattr(ai_service, "_RETRYABLE_ERRORS", (TemporaryError,))
    sleeps = []
    monkeypatch.setattr(ai_service.time, "sleep", sleeps.append)

    with pytest.raises(ai_service.AIUnavailable, match="temporarily unavailable"):
        ai_service.generate_text("system", "question")

    assert completion.call_count == ai_service._MAX_RETRIES + 1
    assert sleeps == [0.5, 1.0]
