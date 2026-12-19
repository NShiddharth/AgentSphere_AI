import gc
import io
import tempfile
import unittest
import uuid

from app import create_app
from app.config import Config
from app.services.embedding_service import EmbeddingService
from app.services.vector_store_service import ChromaVectorStoreService
from tests.pdf_test_helpers import build_pdf_bytes


class _MockEmbeddingModel:
    def encode(self, texts, convert_to_numpy=True, normalize_embeddings=True):
        return [[0.05] * Config.EMBEDDING_DIMENSIONS for _ in texts]


class _FailingEmbeddingModel:
    def encode(self, texts, convert_to_numpy=True, normalize_embeddings=True):
        raise RuntimeError("Mocked embedding failure")


class DocumentRouteTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.app = self._build_test_app()
        self.client = self.app.test_client()

    def tearDown(self):
        self.app = None
        gc.collect()
        self.temp_dir.cleanup()

    def _build_test_app(self, model_loader=None, internal_token: str = "test-internal-secret"):
        app = create_app(
            {
                "TESTING": True,
                "CHROMA_PERSIST_DIRECTORY": self.temp_dir.name,
                "CHROMA_COLLECTION_NAME": "test_agentsphere_docs",
                "INTERNAL_SERVICE_TOKEN": internal_token,
            }
        )
        app.extensions["embedding_service"] = EmbeddingService(
            model_loader=model_loader or (lambda *_args: _MockEmbeddingModel()),
        )
        return app

    @staticmethod
    def _auth_headers(user_id: str = "user-1", token: str = "test-internal-secret") -> dict[str, str]:
        return {
            Config.INTERNAL_SERVICE_HEADER: token,
            Config.USER_ID_HEADER: user_id,
        }

    def test_health_endpoint_is_preserved(self):
        response = self.client.get("/api/v1/health")

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["status"], "UP")
        self.assertEqual(data["application"], "AgentSphere AI Service")

    def test_upload_valid_pdf_embeds_persists_and_survives_restart(self):
        pdf_bytes = build_pdf_bytes([
            ["First page content for AgentSphere RAG."],
            ["Second page content with verification notes."],
        ])

        response = self.client.post(
            "/api/v1/documents/upload",
            headers=self._auth_headers(),
            data={"file": (io.BytesIO(pdf_bytes), "sample.pdf", "application/pdf")},
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()

        # Validate UUID document_id and expected summary fields
        parsed_uuid = uuid.UUID(payload["document_id"])
        self.assertEqual(str(parsed_uuid), payload["document_id"])
        self.assertEqual(payload["user_id"], "user-1")
        self.assertEqual(payload["filename"], "sample.pdf")
        self.assertEqual(payload["page_count"], 2)
        self.assertEqual(payload["chunk_count"], 2)
        self.assertEqual(
            payload["embedding"],
            {
                "model": Config.EMBEDDING_MODEL_NAME,
                "dimensions": Config.EMBEDDING_DIMENSIONS,
                "device": Config.EMBEDDING_DEVICE,
            },
        )
        # Ensure raw embedding vectors or chunk payloads are not exposed
        self.assertNotIn("embeddings", payload)
        self.assertNotIn("vectors", payload)

        # Simulate Flask application restart using a new app instance on the same persist dir
        self.app = None
        gc.collect()

        restarted_app = self._build_test_app()
        restarted_store: ChromaVectorStoreService = restarted_app.extensions["vector_store_service"]
        self.assertEqual(restarted_store.count_vectors(), 2)

        stored = restarted_store.get_document_chunks(payload["document_id"], user_id="user-1")
        self.assertEqual(len(stored["ids"]), 2)
        self.assertEqual(stored["metadatas"][0]["user_id"], "user-1")
        self.assertEqual(stored["metadatas"][0]["filename"], "sample.pdf")
        self.assertEqual(stored["metadatas"][0]["page_number"], 1)
        self.assertEqual(stored["metadatas"][0]["chunk_index"], 0)
        self.assertEqual(stored["metadatas"][1]["page_number"], 2)
        self.assertEqual(stored["metadatas"][1]["chunk_index"], 1)

    def test_duplicate_file_uploads_generate_unique_document_and_vector_ids(self):
        pdf_bytes = build_pdf_bytes([["Repeated document upload test."]])

        first_res = self.client.post(
            "/api/v1/documents/upload",
            headers=self._auth_headers(),
            data={"file": (io.BytesIO(pdf_bytes), "repeat.pdf", "application/pdf")},
            content_type="multipart/form-data",
        )
        second_res = self.client.post(
            "/api/v1/documents/upload",
            headers=self._auth_headers(),
            data={"file": (io.BytesIO(pdf_bytes), "repeat.pdf", "application/pdf")},
            content_type="multipart/form-data",
        )

        self.assertEqual(first_res.status_code, 200)
        self.assertEqual(second_res.status_code, 200)

        first_id = first_res.get_json()["document_id"]
        second_id = second_res.get_json()["document_id"]
        self.assertNotEqual(first_id, second_id)

        store: ChromaVectorStoreService = self.app.extensions["vector_store_service"]
        self.assertEqual(store.count_vectors(), 2)

    def test_upload_validation_failures_do_not_store_vectors(self):
        store: ChromaVectorStoreService = self.app.extensions["vector_store_service"]

        # Missing file field
        missing_res = self.client.post(
            "/api/v1/documents/upload",
            headers=self._auth_headers(),
            data={},
            content_type="multipart/form-data",
        )
        self.assertEqual(missing_res.status_code, 400)

        # Non-PDF file
        non_pdf_res = self.client.post(
            "/api/v1/documents/upload",
            headers=self._auth_headers(),
            data={"file": (io.BytesIO(b"hello"), "notes.txt", "text/plain")},
            content_type="multipart/form-data",
        )
        self.assertEqual(non_pdf_res.status_code, 415)

        # Spoofed PDF signature
        spoofed_res = self.client.post(
            "/api/v1/documents/upload",
            headers=self._auth_headers(),
            data={"file": (io.BytesIO(b"not a real pdf"), "fake.pdf", "application/pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(spoofed_res.status_code, 400)

        # Empty-text PDF
        empty_pdf = build_pdf_bytes([[]])
        empty_res = self.client.post(
            "/api/v1/documents/upload",
            headers=self._auth_headers(),
            data={"file": (io.BytesIO(empty_pdf), "blank.pdf", "application/pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(empty_res.status_code, 422)

        # Oversized PDF (> 10 MB)
        oversized_bytes = b"%PDF-1.4\n" + (b"0" * (Config.MAX_FILE_SIZE_BYTES + 1))
        large_res = self.client.post(
            "/api/v1/documents/upload",
            headers=self._auth_headers(),
            data={"file": (io.BytesIO(oversized_bytes), "large.pdf", "application/pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(large_res.status_code, 413)

        self.assertEqual(store.count_vectors(), 0)

    def test_upload_handles_embedding_failure_without_storing_vectors(self):
        failing_app = self._build_test_app(
            model_loader=lambda *_args: _FailingEmbeddingModel()
        )
        failing_client = failing_app.test_client()
        pdf_bytes = build_pdf_bytes([["Valid PDF content"]])

        response = failing_client.post(
            "/api/v1/documents/upload",
            headers=self._auth_headers(),
            data={"file": (io.BytesIO(pdf_bytes), "sample.pdf", "application/pdf")},
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 500)
        self.assertIn("Failed to generate embeddings", response.get_json()["error"])

        store: ChromaVectorStoreService = failing_app.extensions["vector_store_service"]
        self.assertEqual(store.count_vectors(), 0)

    def test_internal_service_auth_fail_closed_and_user_id_validation(self):
        pdf_bytes = build_pdf_bytes([["Protected upload test."]])

        # Missing token -> 401
        missing_token_res = self.client.post(
            "/api/v1/documents/upload",
            headers={Config.USER_ID_HEADER: "user-1"},
            data={"file": (io.BytesIO(pdf_bytes), "sample.pdf", "application/pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(missing_token_res.status_code, 401)
        self.assertNotIn("test-internal-secret", missing_token_res.get_json()["error"])

        # Wrong token -> 403
        bad_token_res = self.client.post(
            "/api/v1/documents/upload",
            headers=self._auth_headers(token="wrong-secret"),
            data={"file": (io.BytesIO(pdf_bytes), "sample.pdf", "application/pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(bad_token_res.status_code, 403)
        self.assertNotIn("test-internal-secret", bad_token_res.get_json()["error"])
        self.assertNotIn("wrong-secret", bad_token_res.get_json()["error"])

        # Unconfigured server token -> 503 (fail-closed)
        unconfigured_app = self._build_test_app(internal_token="")
        unconfigured_res = unconfigured_app.test_client().post(
            "/api/v1/documents/upload",
            headers=self._auth_headers(),
            data={"file": (io.BytesIO(pdf_bytes), "sample.pdf", "application/pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(unconfigured_res.status_code, 503)

        # Missing user_id -> 400
        missing_user_res = self.client.post(
            "/api/v1/documents/upload",
            headers={Config.INTERNAL_SERVICE_HEADER: "test-internal-secret"},
            data={"file": (io.BytesIO(pdf_bytes), "sample.pdf", "application/pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(missing_user_res.status_code, 400)

        # Conflicting header vs form user_id -> 400
        conflict_user_res = self.client.post(
            "/api/v1/documents/upload",
            headers=self._auth_headers(user_id="user-1"),
            data={
                "user_id": "user-2",
                "file": (io.BytesIO(pdf_bytes), "sample.pdf", "application/pdf"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(conflict_user_res.status_code, 400)


if __name__ == "__main__":
    unittest.main()
