import gc
import io
import tempfile
import unittest
import uuid

from app import create_app
from app.config import Config
from app.services.embedding_service import EmbeddingService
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
            elif "database" in lowered or "mysql" in lowered:
                vectors.append(_basis_vector(1))
            else:
                vectors.append(_basis_vector(2))
        return vectors


class _FailingEmbeddingModel:
    def encode(self, texts, convert_to_numpy=True, normalize_embeddings=True):
        raise RuntimeError("Mocked embedding failure")


class RetrievalRouteTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.app = self._build_test_app()
        self.client = self.app.test_client()

    def tearDown(self):
        self.app = None
        gc.collect()
        self.temp_dir.cleanup()

    def _build_test_app(self, model_loader=None):
        app = create_app(
            {
                "TESTING": True,
                "CHROMA_PERSIST_DIRECTORY": self.temp_dir.name,
                "CHROMA_COLLECTION_NAME": "test_retrieval_route_docs",
                "INTERNAL_SERVICE_TOKEN": "test-internal-secret",
            }
        )
        embedding_service = EmbeddingService(
            model_loader=model_loader or (lambda *_args: _DirectionalEmbeddingModel())
        )
        vector_store_service = app.extensions["vector_store_service"]
        app.extensions["embedding_service"] = embedding_service
        app.extensions["retrieval_service"] = RetrievalService(
            embedding_service=embedding_service,
            vector_store_service=vector_store_service,
        )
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

    def test_search_uploaded_document_returns_ranked_chunks_without_vectors(self):
        doc_id = self._upload_pdf(
            "overview.pdf",
            [
                ["The main objective of the system is multi-agent RAG intelligence."],
                ["MySQL database stores users, conversations, and messages."],
            ],
        )

        response = self.client.post(
            "/api/v1/documents/search",
            headers=self._auth_headers(),
            json={
                "question": "What is the main objective of the system?",
                "document_id": doc_id,
                "top_k": 2,
            },
        )

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["question"], "What is the main objective of the system?")
        self.assertEqual(payload["document_id"], doc_id)
        self.assertEqual(payload["top_k"], 2)
        self.assertEqual(payload["result_count"], 2)
        self.assertEqual(len(payload["results"]), 2)

        first = payload["results"][0]
        self.assertEqual(first["document_id"], doc_id)
        self.assertEqual(first["filename"], "overview.pdf")
        self.assertEqual(first["page_number"], 1)
        self.assertEqual(first["chunk_index"], 0)
        self.assertIn("main objective", first["content"])
        self.assertIn("distance", first)
        self.assertIn("score", first)
        self.assertNotIn("embedding", first)
        self.assertNotIn("embeddings", payload)

    def test_search_filters_strictly_by_document_id(self):
        doc_one = self._upload_pdf("doc_one.pdf", [["The main objective is clarity."]])
        doc_two = self._upload_pdf("doc_two.pdf", [["MySQL database schema overview."]])

        response = self.client.post(
            "/api/v1/documents/search",
            headers=self._auth_headers(),
            json={
                "question": "What is the main objective?",
                "document_id": doc_two,
                "top_k": 5,
            },
        )

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["result_count"], 1)
        self.assertEqual(payload["results"][0]["document_id"], doc_two)
        self.assertEqual(payload["results"][0]["filename"], "doc_two.pdf")
        self.assertNotEqual(payload["results"][0]["document_id"], doc_one)

    def test_search_empty_vector_store_returns_empty_results(self):
        response = self.client.post(
            "/api/v1/documents/search",
            headers=self._auth_headers(),
            json={"question": "Anything stored yet?"},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["top_k"], Config.RETRIEVAL_DEFAULT_TOP_K)
        self.assertEqual(payload["result_count"], 0)
        self.assertEqual(payload["results"], [])

    def test_search_missing_document_id_returns_404(self):
        self._upload_pdf("overview.pdf", [["The main objective is reliability."]])

        response = self.client.post(
            "/api/v1/documents/search",
            headers=self._auth_headers(),
            json={
                "question": "What is the objective?",
                "document_id": str(uuid.uuid4()),
            },
        )

        self.assertEqual(response.status_code, 404)
        self.assertIn("not found", response.get_json()["error"].lower())

    def test_search_cross_user_isolation_and_auth_enforcement(self):
        doc_user1 = self._upload_pdf(
            "user1.pdf",
            [["The main objective belongs strictly to user one."]],
            user_id="user-1",
        )
        doc_user2 = self._upload_pdf(
            "user2.pdf",
            [["MySQL database notes for user two."]],
            user_id="user-2",
        )

        # Missing / invalid service token rejected
        self.assertEqual(
            self.client.post(
                "/api/v1/documents/search",
                headers={Config.USER_ID_HEADER: "user-2"},
                json={"question": "What is the main objective?"},
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/documents/search",
                headers=self._auth_headers(user_id="user-2", token="wrong-token"),
                json={"question": "What is the main objective?"},
            ).status_code,
            403,
        )

        # User 2 cannot search User 1's specific document_id
        cross_doc_res = self.client.post(
            "/api/v1/documents/search",
            headers=self._auth_headers(user_id="user-2"),
            json={"question": "What is the main objective?", "document_id": doc_user1},
        )
        self.assertEqual(cross_doc_res.status_code, 404)

        # User 2 global search (without document_id) only returns User 2's document
        global_res = self.client.post(
            "/api/v1/documents/search",
            headers=self._auth_headers(user_id="user-2"),
            json={"question": "What is the main objective?", "top_k": 5},
        )
        self.assertEqual(global_res.status_code, 200)
        global_payload = global_res.get_json()
        self.assertEqual(global_payload["result_count"], 1)
        self.assertEqual(global_payload["results"][0]["document_id"], doc_user2)

    def test_search_invalid_requests_return_400(self):
        # Missing / invalid JSON body
        bad_json_res = self.client.post(
            "/api/v1/documents/search",
            headers=self._auth_headers(),
            data="{ invalid json",
            content_type="application/json",
        )
        self.assertEqual(bad_json_res.status_code, 400)

        # Empty question
        empty_q_res = self.client.post(
            "/api/v1/documents/search",
            headers=self._auth_headers(),
            json={"question": "   "},
        )
        self.assertEqual(empty_q_res.status_code, 400)

        # Invalid UUID
        bad_id_res = self.client.post(
            "/api/v1/documents/search",
            headers=self._auth_headers(),
            json={"question": "Valid question?", "document_id": "12345"},
        )
        self.assertEqual(bad_id_res.status_code, 400)

        # Invalid top_k
        bad_k_res = self.client.post(
            "/api/v1/documents/search",
            headers=self._auth_headers(),
            json={"question": "Valid question?", "top_k": 50},
        )
        self.assertEqual(bad_k_res.status_code, 400)

    def test_search_handles_embedding_failure_with_500(self):
        self._upload_pdf("overview.pdf", [["The main objective is reliability."]])

        # Swap embedding service to a failing one on the existing app
        failing_embedding = EmbeddingService(
            model_loader=lambda *_args: _FailingEmbeddingModel()
        )
        self.app.extensions["embedding_service"] = failing_embedding
        self.app.extensions["retrieval_service"] = RetrievalService(
            embedding_service=failing_embedding,
            vector_store_service=self.app.extensions["vector_store_service"],
        )

        response = self.client.post(
            "/api/v1/documents/search",
            headers=self._auth_headers(),
            json={"question": "What is the main objective?"},
        )

        self.assertEqual(response.status_code, 500)
        self.assertIn("Failed to generate embeddings", response.get_json()["error"])


if __name__ == "__main__":
    unittest.main()
