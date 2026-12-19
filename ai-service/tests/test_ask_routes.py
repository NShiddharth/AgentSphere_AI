import gc
import io
import os
import tempfile
import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import patch

from app import create_app
from app.config import Config
from app.services.embedding_service import EmbeddingService
from app.services.llm_service import GeminiLLMService
from app.services.rag_service import RAGService
from app.services.retrieval_service import RetrievalService
from tests.pdf_test_helpers import build_pdf_bytes


def _basis_vector(axis: int, dimensions: int = Config.EMBEDDING_DIMENSIONS) -> list[float]:
    vec = [0.0] * dimensions
    vec[axis] = 1.0
    return vec


class _DirectionalEmbeddingModel:
    def encode(self, texts, convert_to_numpy=True, normalize_embeddings=True):
        vectors = []
        for text in texts:
            lowered = text.lower()
            if "objective" in lowered or "mission" in lowered:
                vectors.append(_basis_vector(0))
            else:
                vectors.append(_basis_vector(1))
        return vectors


class _FakeModels:
    def __init__(self, response_text: str | None = None, error: Exception | None = None):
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


class AskRouteTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.fake_models = _FakeModels(
            response_text=(
                "The main objective of the system is multi-agent RAG intelligence "
                "[overview.pdf, p. 1]."
            )
        )
        self.app = self._build_test_app(self.fake_models)
        self.client = self.app.test_client()

    def tearDown(self):
        self.app = None
        gc.collect()
        self.temp_dir.cleanup()

    def _build_test_app(self, fake_models: _FakeModels):
        app = create_app(
            {
                "TESTING": True,
                "CHROMA_PERSIST_DIRECTORY": self.temp_dir.name,
                "CHROMA_COLLECTION_NAME": "test_ask_route_docs",
                "INTERNAL_SERVICE_TOKEN": "test-internal-secret",
            }
        )
        embedding_service = EmbeddingService(
            model_loader=lambda *_args: _DirectionalEmbeddingModel()
        )
        vector_store_service = app.extensions["vector_store_service"]
        retrieval_service = RetrievalService(
            embedding_service=embedding_service,
            vector_store_service=vector_store_service,
        )
        llm_service = GeminiLLMService(
            client_factory=lambda _key: _FakeGenAIClient(fake_models)
        )
        rag_service = RAGService(
            retrieval_service=retrieval_service,
            llm_service=llm_service,
        )

        app.extensions["embedding_service"] = embedding_service
        app.extensions["retrieval_service"] = retrieval_service
        app.extensions["llm_service"] = llm_service
        app.extensions["rag_service"] = rag_service
        return app

    @staticmethod
    def _auth_headers(user_id: str = "user-1", token: str = "test-internal-secret") -> dict[str, str]:
        return {
            Config.INTERNAL_SERVICE_HEADER: token,
            Config.USER_ID_HEADER: user_id,
        }

    def _upload_pdf(self, filename: str, pages: list[list[str]], user_id: str = "user-1") -> str:
        pdf_bytes = build_pdf_bytes(pages)
        response = self.client.post(
            "/api/v1/documents/upload",
            headers=self._auth_headers(user_id=user_id),
            data={"file": (io.BytesIO(pdf_bytes), filename, "application/pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 200)
        return response.get_json()["document_id"]

    def test_ask_returns_grounded_answer_and_sources_without_vectors(self):
        doc_id = self._upload_pdf(
            "overview.pdf",
            [
                ["The main objective of the system is multi-agent RAG intelligence."],
                ["Spring Boot provides JWT security and MySQL persistence."],
            ],
        )

        with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-test-key"}, clear=False):
            response = self.client.post(
                "/api/v1/documents/ask",
                headers=self._auth_headers(),
                json={
                    "question": "What is the main objective?",
                    "document_id": doc_id,
                    "top_k": 2,
                },
            )

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["question"], "What is the main objective?")
        self.assertEqual(payload["document_id"], doc_id)
        self.assertIn("multi-agent RAG intelligence", payload["answer"])
        self.assertEqual(payload["model"], Config.GEMINI_MODEL)
        self.assertEqual(len(payload["sources"]), 2)

        first_source = payload["sources"][0]
        self.assertEqual(first_source["document_id"], doc_id)
        self.assertEqual(first_source["filename"], "overview.pdf")
        self.assertEqual(first_source["page_number"], 1)
        self.assertEqual(first_source["chunk_index"], 0)
        self.assertNotIn("embedding", first_source)
        self.assertNotIn("embeddings", payload)

    def test_ask_empty_vector_store_returns_insufficient_information(self):
        response = self.client.post(
            "/api/v1/documents/ask",
            headers=self._auth_headers(),
            json={"question": "What is the main objective?"},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["answer"], Config.RAG_INSUFFICIENT_CONTEXT_MESSAGE)
        self.assertEqual(payload["sources"], [])
        self.assertEqual(len(self.fake_models.calls), 0)

    def test_ask_insufficient_context_from_llm_is_returned_cleanly(self):
        insufficient_models = _FakeModels(
            response_text=Config.RAG_INSUFFICIENT_CONTEXT_MESSAGE
        )
        app = self._build_test_app(insufficient_models)
        client = app.test_client()

        pdf_bytes = build_pdf_bytes([["This PDF only covers database indexing."]])
        upload_res = client.post(
            "/api/v1/documents/upload",
            headers=self._auth_headers(),
            data={"file": (io.BytesIO(pdf_bytes), "db.pdf", "application/pdf")},
            content_type="multipart/form-data",
        )
        doc_id = upload_res.get_json()["document_id"]

        with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-test-key"}, clear=False):
            response = client.post(
                "/api/v1/documents/ask",
                headers=self._auth_headers(),
                json={
                    "question": "What is the quarterly revenue?",
                    "document_id": doc_id,
                },
            )

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["answer"], Config.RAG_INSUFFICIENT_CONTEXT_MESSAGE)
        self.assertEqual(len(payload["sources"]), 1)

    def test_ask_validates_inputs_and_missing_document_id(self):
        self._upload_pdf("overview.pdf", [["The main objective is reliability."]])

        bad_json_res = self.client.post(
            "/api/v1/documents/ask",
            headers=self._auth_headers(),
            data="{ invalid json",
            content_type="application/json",
        )
        self.assertEqual(bad_json_res.status_code, 400)

        empty_q_res = self.client.post(
            "/api/v1/documents/ask",
            headers=self._auth_headers(),
            json={"question": "   "},
        )
        self.assertEqual(empty_q_res.status_code, 400)

        bad_uuid_res = self.client.post(
            "/api/v1/documents/ask",
            headers=self._auth_headers(),
            json={"question": "What is the objective?", "document_id": "invalid-id"},
        )
        self.assertEqual(bad_uuid_res.status_code, 400)

        missing_doc_res = self.client.post(
            "/api/v1/documents/ask",
            headers=self._auth_headers(),
            json={
                "question": "What is the objective?",
                "document_id": str(uuid.uuid4()),
            },
        )
        self.assertEqual(missing_doc_res.status_code, 404)

    def test_ask_enforces_user_ownership_and_internal_service_auth(self):
        doc_user1 = self._upload_pdf(
            "secret_user1.pdf",
            [["The main objective is confidential to user one."]],
            user_id="user-1",
        )

        # Missing / invalid service token -> 401 / 403
        self.assertEqual(
            self.client.post(
                "/api/v1/documents/ask",
                headers={Config.USER_ID_HEADER: "user-2"},
                json={"question": "What is the main objective?", "document_id": doc_user1},
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/documents/ask",
                headers=self._auth_headers(user_id="user-2", token="bad-token"),
                json={"question": "What is the main objective?", "document_id": doc_user1},
            ).status_code,
            403,
        )

        # User 2 cannot ask against User 1's document_id
        with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-test-key"}, clear=False):
            cross_user_res = self.client.post(
                "/api/v1/documents/ask",
                headers=self._auth_headers(user_id="user-2"),
                json={"question": "What is the main objective?", "document_id": doc_user1},
            )
        self.assertEqual(cross_user_res.status_code, 404)
        self.assertEqual(len(self.fake_models.calls), 0)

        # User 2 asking without document_id gets insufficient context, never User 1's chunks
        with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-test-key"}, clear=False):
            unscoped_res = self.client.post(
                "/api/v1/documents/ask",
                headers=self._auth_headers(user_id="user-2"),
                json={"question": "What is the main objective?"},
            )
        self.assertEqual(unscoped_res.status_code, 200)
        self.assertEqual(
            unscoped_res.get_json()["answer"],
            Config.RAG_INSUFFICIENT_CONTEXT_MESSAGE,
        )
        self.assertEqual(unscoped_res.get_json()["sources"], [])
        self.assertEqual(len(self.fake_models.calls), 0)

    def test_ask_handles_missing_api_key_and_upstream_errors_safely(self):
        doc_id = self._upload_pdf("overview.pdf", [["The main objective is reliability."]])

        # Missing GEMINI_API_KEY -> 503
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
            missing_key_res = self.client.post(
                "/api/v1/documents/ask",
                headers=self._auth_headers(),
                json={"question": "What is the objective?", "document_id": doc_id},
            )
        self.assertEqual(missing_key_res.status_code, 503)
        self.assertIn("not configured", missing_key_res.get_json()["error"])

        # Upstream Gemini API error -> 502 without leaking secret or stack trace
        error_app = self._build_test_app(
            _FakeModels(error=RuntimeError("Upstream secret trace"))
        )
        error_app.extensions["vector_store_service"] = self.app.extensions["vector_store_service"]
        error_app.extensions["retrieval_service"] = RetrievalService(
            embedding_service=error_app.extensions["embedding_service"],
            vector_store_service=self.app.extensions["vector_store_service"],
        )
        error_app.extensions["rag_service"] = RAGService(
            retrieval_service=error_app.extensions["retrieval_service"],
            llm_service=error_app.extensions["llm_service"],
        )

        with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-test-key"}, clear=False):
            upstream_res = error_app.test_client().post(
                "/api/v1/documents/ask",
                headers=self._auth_headers(),
                json={"question": "What is the objective?", "document_id": doc_id},
            )

        self.assertEqual(upstream_res.status_code, 502)
        error_text = upstream_res.get_json()["error"]
        self.assertNotIn("synthetic-test-key", error_text)
        self.assertNotIn("Upstream secret trace", error_text)


if __name__ == "__main__":
    unittest.main()
