import gc
import tempfile
import unittest
import uuid

from app.config import Config
from app.services.embedding_service import EmbeddingService, EmbeddingServiceError
from app.services.retrieval_service import RetrievalError, RetrievalService
from app.services.vector_store_service import ChromaVectorStoreService


def _basis_vector(axis: int, dimensions: int = Config.EMBEDDING_DIMENSIONS) -> list[float]:
    vec = [0.0] * dimensions
    vec[axis] = 1.0
    return vec


class _DirectionalEmbeddingModel:
    def encode(self, texts, convert_to_numpy=True, normalize_embeddings=True):
        vectors = []
        for text in texts:
            lowered = text.lower()
            if "security" in lowered or "jwt" in lowered:
                vectors.append(_basis_vector(0))
            elif "langgraph" in lowered or "agent" in lowered:
                vectors.append(_basis_vector(1))
            else:
                vectors.append(_basis_vector(2))
        return vectors


class _FailingEmbeddingModel:
    def encode(self, texts, convert_to_numpy=True, normalize_embeddings=True):
        raise RuntimeError("Simulated embedding failure")


class RetrievalServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.embedding_service = EmbeddingService(
            model_loader=lambda *_args: _DirectionalEmbeddingModel()
        )
        self.vector_store = ChromaVectorStoreService(
            persist_directory=self.temp_dir.name,
            collection_name="test_retrieval_docs",
        )
        self.retrieval_service = RetrievalService(
            embedding_service=self.embedding_service,
            vector_store_service=self.vector_store,
        )

        self.doc_a = str(uuid.uuid4())
        self.doc_b = str(uuid.uuid4())

    def tearDown(self):
        self.vector_store = None
        gc.collect()
        self.temp_dir.cleanup()

    def _seed_documents(self, user_a: str = "user-1", user_b: str = "user-1"):
        self.vector_store.store_document_chunks(
            document_id=self.doc_a,
            chunks=[
                {
                    "chunk_index": 0,
                    "content": "Spring Security validates JWT tokens.",
                    "metadata": {"filename": "security.pdf", "page_number": 1, "chunk_index": 0},
                },
                {
                    "chunk_index": 1,
                    "content": "General architecture notes.",
                    "metadata": {"filename": "security.pdf", "page_number": 2, "chunk_index": 1},
                },
            ],
            embeddings=[_basis_vector(0), _basis_vector(2)],
            user_id=user_a,
        )
        self.vector_store.store_document_chunks(
            document_id=self.doc_b,
            chunks=[
                {
                    "chunk_index": 0,
                    "content": "LangGraph orchestrates multi-agent workflows.",
                    "metadata": {"filename": "agents.pdf", "page_number": 1, "chunk_index": 0},
                }
            ],
            embeddings=[_basis_vector(1)],
            user_id=user_b,
        )

    def test_search_across_all_documents_ranks_most_similar_first(self):
        self._seed_documents()

        result = self.retrieval_service.search(
            question="How does JWT security work?",
            top_k=2,
            user_id="user-1",
        )

        self.assertEqual(result["question"], "How does JWT security work?")
        self.assertIsNone(result["document_id"])
        self.assertEqual(result["user_id"], "user-1")
        self.assertEqual(result["top_k"], 2)
        self.assertEqual(result["result_count"], 2)

        top_match = result["results"][0]
        self.assertEqual(top_match["document_id"], self.doc_a)
        self.assertEqual(top_match["filename"], "security.pdf")
        self.assertEqual(top_match["page_number"], 1)
        self.assertEqual(top_match["chunk_index"], 0)
        self.assertEqual(top_match["content"], "Spring Security validates JWT tokens.")
        self.assertLessEqual(top_match["distance"], 0.0001)
        self.assertGreaterEqual(top_match["score"], 0.9999)

    def test_search_filters_by_document_id_and_respects_top_k(self):
        self._seed_documents()

        result = self.retrieval_service.search(
            question="How does JWT security work?",
            document_id=self.doc_b,
            top_k=5,
            user_id="user-1",
        )

        self.assertEqual(result["document_id"], self.doc_b)
        self.assertEqual(result["result_count"], 1)
        self.assertEqual(result["results"][0]["document_id"], self.doc_b)
        self.assertEqual(result["results"][0]["filename"], "agents.pdf")

    def test_search_enforces_user_ownership_and_blocks_cross_user_access(self):
        self._seed_documents(user_a="user-1", user_b="user-2")

        # User 2 cannot access User 1's specific document_id
        with self.assertRaises(RetrievalError) as ctx:
            self.retrieval_service.search(
                question="How does JWT security work?",
                document_id=self.doc_a,
                user_id="user-2",
            )
        self.assertEqual(ctx.exception.status_code, 404)

        # User 2 searching without document_id only sees User 2's document
        user2_result = self.retrieval_service.search(
            question="How does JWT security work?",
            user_id="user-2",
        )
        self.assertEqual(user2_result["result_count"], 1)
        self.assertEqual(user2_result["results"][0]["document_id"], self.doc_b)

    def test_search_empty_collection_returns_empty_results(self):
        result = self.retrieval_service.search(question="Any topic?", user_id="user-1")

        self.assertEqual(result["result_count"], 0)
        self.assertEqual(result["results"], [])

    def test_search_missing_document_id_raises_404(self):
        self._seed_documents()
        missing_id = str(uuid.uuid4())

        with self.assertRaises(RetrievalError) as ctx:
            self.retrieval_service.search(
                question="What is in this missing doc?",
                document_id=missing_id,
                user_id="user-1",
            )

        self.assertEqual(ctx.exception.status_code, 404)

    def test_search_validates_question_document_id_and_top_k(self):
        for bad_question in ("", "   ", None, 123):
            with self.assertRaises(RetrievalError) as ctx:
                self.retrieval_service.search(question=bad_question, user_id="user-1")
            self.assertEqual(ctx.exception.status_code, 400)

        with self.assertRaises(RetrievalError) as long_ctx:
            self.retrieval_service.search(
                question="a" * (Config.RETRIEVAL_MAX_QUESTION_LENGTH + 1),
                user_id="user-1",
            )
        self.assertEqual(long_ctx.exception.status_code, 400)

        with self.assertRaises(RetrievalError) as uuid_ctx:
            self.retrieval_service.search(
                question="Valid question",
                document_id="not-a-uuid",
                user_id="user-1",
            )
        self.assertEqual(uuid_ctx.exception.status_code, 400)

        for bad_k in (0, -1, Config.RETRIEVAL_MAX_TOP_K + 1, "5", True):
            with self.assertRaises(RetrievalError) as k_ctx:
                self.retrieval_service.search(
                    question="Valid question",
                    top_k=bad_k,
                    user_id="user-1",
                )
            self.assertEqual(k_ctx.exception.status_code, 400)

        for bad_user in (None, "", "   ", True, "invalid user!"):
            with self.assertRaises(RetrievalError) as user_ctx:
                self.retrieval_service.search(
                    question="Valid question",
                    user_id=bad_user,
                )
            self.assertEqual(user_ctx.exception.status_code, 400)

    def test_search_propagates_embedding_error(self):
        self._seed_documents()
        failing_embedding = EmbeddingService(
            model_loader=lambda *_args: _FailingEmbeddingModel()
        )
        failing_retrieval = RetrievalService(
            embedding_service=failing_embedding,
            vector_store_service=self.vector_store,
        )

        with self.assertRaises(EmbeddingServiceError) as ctx:
            failing_retrieval.search(question="What is the objective?", user_id="user-1")

        self.assertEqual(ctx.exception.status_code, 500)


if __name__ == "__main__":
    unittest.main()
