import importlib
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import app.config as config_module
from app.config import Config
from app.services.llm_service import GeminiLLMService, LLMServiceError, SYSTEM_INSTRUCTION


class _FakeModels:
    def __init__(self, response_text: str = "Grounded answer [guide.pdf, p. 1].", error: Exception | None = None):
        self.response_text = response_text
        self.error = error
        self.calls: list[dict] = []

    def generate_content(self, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        if self.error is not None:
            raise self.error
        return SimpleNamespace(text=self.response_text)


class _FakeGenAIClient:
    def __init__(self, models: _FakeModels):
        self.models = models


class GeminiLLMServiceTests(unittest.TestCase):
    def test_default_gemini_model_configuration_and_env_override(self):
        self.assertEqual(Config.GEMINI_MODEL, "gemini-3.5-flash-lite")

        with patch.dict(os.environ, {"GEMINI_MODEL": "gemini-3.5-flash"}, clear=False):
            reloaded = importlib.reload(config_module)
            self.assertEqual(reloaded.Config.GEMINI_MODEL, "gemini-3.5-flash")

        # Restore module state with default config
        importlib.reload(config_module)
        self.assertEqual(config_module.Config.GEMINI_MODEL, "gemini-3.5-flash-lite")

    def test_empty_chunks_returns_insufficient_context_without_calling_api(self):
        called = False

        def factory(_api_key: str):
            nonlocal called
            called = True
            return _FakeGenAIClient(_FakeModels())

        service = GeminiLLMService(client_factory=factory)

        answer = service.generate_grounded_answer(
            question="What is the objective?",
            retrieved_chunks=[],
        )

        self.assertEqual(answer, Config.RAG_INSUFFICIENT_CONTEXT_MESSAGE)
        self.assertFalse(called)

    def test_missing_api_key_raises_503_without_leaking_secrets(self):
        service = GeminiLLMService()

        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
            with self.assertRaises(LLMServiceError) as ctx:
                service.generate_grounded_answer(
                    question="What is the objective?",
                    retrieved_chunks=[
                        {
                            "filename": "guide.pdf",
                            "page_number": 1,
                            "chunk_index": 0,
                            "content": "Objective is RAG intelligence.",
                        }
                    ],
                )

        self.assertEqual(ctx.exception.status_code, 503)
        self.assertIn("not configured", ctx.exception.message)

    def test_generate_grounded_answer_builds_prompt_with_citations(self):
        fake_models = _FakeModels(
            response_text="The main objective is multi-agent RAG intelligence [guide.pdf, p. 1]."
        )
        captured_keys: list[str] = []

        def factory(api_key: str):
            captured_keys.append(api_key)
            return _FakeGenAIClient(fake_models)

        service = GeminiLLMService(client_factory=factory)
        chunks = [
            {
                "filename": "guide.pdf",
                "page_number": 1,
                "chunk_index": 0,
                "content": "The main objective is multi-agent RAG intelligence.",
            },
            {
                "filename": "guide.pdf",
                "page_number": 2,
                "chunk_index": 1,
                "content": "Spring Boot handles authentication and MySQL.",
            },
        ]

        with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-test-key"}, clear=False):
            answer = service.generate_grounded_answer(
                question="What is the main objective?",
                retrieved_chunks=chunks,
            )

        self.assertEqual(captured_keys, ["synthetic-test-key"])
        self.assertIn("multi-agent RAG intelligence", answer)
        self.assertEqual(len(fake_models.calls), 1)

        call = fake_models.calls[0]
        self.assertEqual(call["model"], "gemini-3.5-flash-lite")
        self.assertFalse(call["model"].startswith("models/"))
        self.assertEqual(call["config"].system_instruction, SYSTEM_INSTRUCTION)
        self.assertEqual(call["config"].temperature, Config.GEMINI_TEMPERATURE)
        self.assertEqual(call["config"].max_output_tokens, Config.GEMINI_MAX_OUTPUT_TOKENS)
        self.assertIn("[Source 1: guide.pdf, p. 1, chunk 0]", call["contents"])
        self.assertIn("[Source 2: guide.pdf, p. 2, chunk 1]", call["contents"])
        self.assertIn("What is the main objective?", call["contents"])
        self.assertIn(Config.RAG_INSUFFICIENT_CONTEXT_MESSAGE, call["contents"])

    def test_handles_api_failure_and_empty_response_with_502(self):
        failing_models = _FakeModels(error=RuntimeError("Upstream Gemini error"))
        failing_service = GeminiLLMService(
            client_factory=lambda _key: _FakeGenAIClient(failing_models)
        )

        chunks = [
            {
                "filename": "guide.pdf",
                "page_number": 1,
                "chunk_index": 0,
                "content": "Some context.",
            }
        ]

        with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-test-key"}, clear=False):
            with self.assertRaises(LLMServiceError) as err_ctx:
                failing_service.generate_grounded_answer("Question?", chunks)
            self.assertEqual(err_ctx.exception.status_code, 502)

            empty_models = _FakeModels(response_text="   ")
            empty_service = GeminiLLMService(
                client_factory=lambda _key: _FakeGenAIClient(empty_models)
            )
            with self.assertRaises(LLMServiceError) as empty_ctx:
                empty_service.generate_grounded_answer("Question?", chunks)
            self.assertEqual(empty_ctx.exception.status_code, 502)

    def test_strips_models_prefix_if_provided(self):
        fake_models = _FakeModels(response_text="Answer [guide.pdf, p. 1].")
        service = GeminiLLMService(
            model_name="models/gemini-3.5-flash-lite",
            client_factory=lambda _key: _FakeGenAIClient(fake_models),
        )

        with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-test-key"}, clear=False):
            service.generate_grounded_answer(
                "Question?",
                [
                    {
                        "filename": "guide.pdf",
                        "page_number": 1,
                        "chunk_index": 0,
                        "content": "Context.",
                    }
                ],
            )

        self.assertEqual(fake_models.calls[0]["model"], "gemini-3.5-flash-lite")


if __name__ == "__main__":
    unittest.main()
