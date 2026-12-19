import gc
import io
import os
import tempfile
import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app import create_app
from app.config import Config
from app.services.embedding_service import EmbeddingService
from app.services.llm_service import GeminiLLMService, LLMServiceError
from app.services.rag_service import RAGService
from app.services.retrieval_service import RetrievalService
from app.workflows.rag_workflow import RAGWorkflow, RAGWorkflowError
from tests.pdf_test_helpers import build_pdf_bytes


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


class _DirectionalEmbeddingModel:
    def encode(self, texts, convert_to_numpy=True, normalize_embeddings=True):
        vectors = []
        for text in texts:
            vec = [0.0] * Config.EMBEDDING_DIMENSIONS
            if "objective" in text.lower():
                vec[0] = 1.0
            else:
                vec[1] = 1.0
            vectors.append(vec)
        return vectors


class RAGWorkflowUnitTests(unittest.TestCase):
    def setUp(self):
        self.doc_id = str(uuid.uuid4())
        self.sample_chunks = [
            {
                "document_id": self.doc_id,
                "filename": "architecture.pdf",
                "page_number": 1,
                "chunk_index": 0,
                "distance": 0.12,
                "score": 0.88,
                "content": "AgentSphere AI coordinates multi-agent RAG workflows using LangGraph and Gemini.",
            }
        ]

    def _build_retrieval_mock(self, chunks: list[dict] | None = None) -> RetrievalService:
        retrieval_service = RetrievalService(
            embedding_service=MagicMock(),
            vector_store_service=MagicMock(),
        )
        retrieval_service.search = MagicMock(
            return_value={
                "question": "How does AgentSphere coordinate workflows?",
                "document_id": self.doc_id,
                "top_k": 5,
                "result_count": len(chunks or []),
                "results": chunks if chunks is not None else [],
            }
        )
        return retrieval_service

    def test_workflow_happy_path_executes_all_nodes_and_verifies_answer(self):
        retrieval_service = self._build_retrieval_mock(self.sample_chunks)
        fake_models = _FakeModels(
            response_text=(
                "AgentSphere AI coordinates multi-agent RAG workflows using LangGraph "
                "[architecture.pdf, p. 1]."
            )
        )
        llm_service = GeminiLLMService(
            client_factory=lambda _key: _FakeGenAIClient(fake_models)
        )
        workflow = RAGWorkflow(
            retrieval_service=retrieval_service,
            llm_service=llm_service,
        )

        with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-test-key"}, clear=False):
            state = workflow.run(
                question="  How does AgentSphere coordinate workflows?  ",
                document_id=self.doc_id,
                top_k=5,
                user_id="user-1",
            )

        self.assertEqual(state["normalized_question"], "How does AgentSphere coordinate workflows?")
        self.assertEqual(state["normalized_document_id"], self.doc_id)
        self.assertEqual(state["verification_status"], "verified")
        self.assertTrue(state["verified"])
        self.assertIn("LangGraph", state["final_answer"])
        self.assertEqual(state["model"], Config.GEMINI_MODEL)
        self.assertEqual(len(state["sources"]), 1)
        self.assertEqual(state["sources"][0]["filename"], "architecture.pdf")
        self.assertEqual(len(fake_models.calls), 1)

    def test_coordinator_stops_safely_on_invalid_input_without_calling_retrieval_or_llm(self):
        retrieval_service = self._build_retrieval_mock(self.sample_chunks)
        fake_models = _FakeModels(response_text="Should not be called")
        llm_service = GeminiLLMService(
            client_factory=lambda _key: _FakeGenAIClient(fake_models)
        )
        workflow = RAGWorkflow(
            retrieval_service=retrieval_service,
            llm_service=llm_service,
        )

        with self.assertRaises(RAGWorkflowError) as ctx:
            workflow.run(question="   ", user_id="user-1")

        self.assertEqual(ctx.exception.status_code, 400)
        retrieval_service.search.assert_not_called()
        self.assertEqual(len(fake_models.calls), 0)

    def test_empty_retrieval_skips_llm_and_returns_insufficient_context(self):
        retrieval_service = self._build_retrieval_mock([])
        fake_models = _FakeModels(response_text="Should not be called")
        llm_service = GeminiLLMService(
            client_factory=lambda _key: _FakeGenAIClient(fake_models)
        )
        workflow = RAGWorkflow(
            retrieval_service=retrieval_service,
            llm_service=llm_service,
        )

        state = workflow.run(
            question="How does AgentSphere coordinate workflows?",
            document_id=self.doc_id,
            user_id="user-1",
        )

        self.assertEqual(state["verification_status"], "insufficient_context")
        self.assertTrue(state["verified"])
        self.assertEqual(state["final_answer"], Config.RAG_INSUFFICIENT_CONTEXT_MESSAGE)
        self.assertEqual(state["sources"], [])
        self.assertEqual(len(fake_models.calls), 0)

    def test_verification_rejects_answer_without_citations(self):
        retrieval_service = self._build_retrieval_mock(self.sample_chunks)
        fake_models = _FakeModels(
            response_text="AgentSphere AI coordinates multi-agent RAG workflows using LangGraph."
        )
        llm_service = GeminiLLMService(
            client_factory=lambda _key: _FakeGenAIClient(fake_models)
        )
        workflow = RAGWorkflow(
            retrieval_service=retrieval_service,
            llm_service=llm_service,
        )

        with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-test-key"}, clear=False):
            state = workflow.run(
                question="How does AgentSphere coordinate workflows?",
                document_id=self.doc_id,
                user_id="user-1",
            )

        self.assertEqual(state["verification_status"], "failed")
        self.assertFalse(state["verified"])
        self.assertEqual(state["final_answer"], Config.RAG_INSUFFICIENT_CONTEXT_MESSAGE)

    def test_verification_rejects_fabricated_citation_or_ungrounded_answer(self):
        retrieval_service = self._build_retrieval_mock(self.sample_chunks)

        # Case 1: Fabricated page number not present in retrieved chunks
        wrong_page_models = _FakeModels(
            response_text="AgentSphere AI uses LangGraph [architecture.pdf, p. 99]."
        )
        workflow_wrong_page = RAGWorkflow(
            retrieval_service=retrieval_service,
            llm_service=GeminiLLMService(
                client_factory=lambda _key: _FakeGenAIClient(wrong_page_models)
            ),
        )
        with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-test-key"}, clear=False):
            wrong_page_state = workflow_wrong_page.run(
                question="How does AgentSphere coordinate workflows?",
                document_id=self.doc_id,
                user_id="user-1",
            )
        self.assertEqual(wrong_page_state["verification_status"], "failed")
        self.assertFalse(wrong_page_state["verified"])
        self.assertEqual(
            wrong_page_state["final_answer"],
            Config.RAG_INSUFFICIENT_CONTEXT_MESSAGE,
        )

        # Case 2: Valid citation tag, but zero grounding overlap with retrieved text
        ungrounded_models = _FakeModels(
            response_text="Quantum pineapples orbit Jupiter nightly [architecture.pdf, p. 1]."
        )
        workflow_ungrounded = RAGWorkflow(
            retrieval_service=retrieval_service,
            llm_service=GeminiLLMService(
                client_factory=lambda _key: _FakeGenAIClient(ungrounded_models)
            ),
        )
        with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-test-key"}, clear=False):
            ungrounded_state = workflow_ungrounded.run(
                question="How does AgentSphere coordinate workflows?",
                document_id=self.doc_id,
                user_id="user-1",
            )
        self.assertEqual(ungrounded_state["verification_status"], "failed")
        self.assertFalse(ungrounded_state["verified"])
        self.assertEqual(
            ungrounded_state["final_answer"],
            Config.RAG_INSUFFICIENT_CONTEXT_MESSAGE,
        )

    def test_llm_and_verification_failures_are_handled_safely(self):
        retrieval_service = self._build_retrieval_mock(self.sample_chunks)

        # LLMServiceError propagation via workflow error state
        llm_service = GeminiLLMService(
            client_factory=lambda _key: _FakeGenAIClient(
                _FakeModels(error=LLMServiceError("Upstream unavailable", status_code=502))
            )
        )
        workflow = RAGWorkflow(
            retrieval_service=retrieval_service,
            llm_service=llm_service,
        )
        with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-test-key"}, clear=False):
            with self.assertRaises(RAGWorkflowError) as llm_ctx:
                workflow.run(
                    question="How does AgentSphere coordinate workflows?",
                    document_id=self.doc_id,
                    user_id="user-1",
                )
        self.assertEqual(llm_ctx.exception.status_code, 502)

        # Unexpected exception inside verification node
        ok_llm_service = GeminiLLMService(
            client_factory=lambda _key: _FakeGenAIClient(
                _FakeModels(
                    response_text="AgentSphere AI uses LangGraph [architecture.pdf, p. 1]."
                )
            )
        )
        broken_verify_workflow = RAGWorkflow(
            retrieval_service=retrieval_service,
            llm_service=ok_llm_service,
        )
        with patch.object(
            broken_verify_workflow,
            "_verify_citations",
            side_effect=RuntimeError("Verification crash"),
        ):
            with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-test-key"}, clear=False):
                with self.assertRaises(RAGWorkflowError) as verify_ctx:
                    broken_verify_workflow.run(
                        question="How does AgentSphere coordinate workflows?",
                        document_id=self.doc_id,
                        user_id="user-1",
                    )
        self.assertEqual(verify_ctx.exception.status_code, 500)
        self.assertNotIn("Verification crash", verify_ctx.exception.message)


class RAGWorkflowRouteIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)

    def tearDown(self):
        gc.collect()
        self.temp_dir.cleanup()

    def test_ask_endpoint_does_not_return_unverified_answer_as_verified(self):
        app = create_app(
            {
                "TESTING": True,
                "CHROMA_PERSIST_DIRECTORY": self.temp_dir.name,
                "CHROMA_COLLECTION_NAME": "test_workflow_route_docs",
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
        fake_models = _FakeModels(
            response_text="Uncited speculative claim that should be blocked."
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

        client = app.test_client()
        pdf_bytes = build_pdf_bytes(
            [["The main objective of AgentSphere is grounded multi-agent RAG."]]
        )
        auth_headers = {
            Config.INTERNAL_SERVICE_HEADER: "test-internal-secret",
            Config.USER_ID_HEADER: "user-1",
        }
        upload_res = client.post(
            "/api/v1/documents/upload",
            headers=auth_headers,
            data={"file": (io.BytesIO(pdf_bytes), "overview.pdf", "application/pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(upload_res.status_code, 200)
        doc_id = upload_res.get_json()["document_id"]

        with patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic-test-key"}, clear=False):
            ask_res = client.post(
                "/api/v1/documents/ask",
                headers=auth_headers,
                json={"question": "What is the main objective?", "document_id": doc_id},
            )

        self.assertEqual(ask_res.status_code, 200)
        payload = ask_res.get_json()
        self.assertEqual(payload["question"], "What is the main objective?")
        self.assertEqual(payload["document_id"], doc_id)
        self.assertEqual(payload["model"], Config.GEMINI_MODEL)
        self.assertEqual(payload["answer"], Config.RAG_INSUFFICIENT_CONTEXT_MESSAGE)
        self.assertEqual(len(payload["sources"]), 1)


if __name__ == "__main__":
    unittest.main()
