import gc
import tempfile
import unittest

from app.config import Config
from app.services.vector_store_service import ChromaVectorStoreService, VectorStoreError


class VectorStoreServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)

    def tearDown(self):
        gc.collect()
        self.temp_dir.cleanup()

    def test_store_and_persist_chunks_with_metadata_across_service_recreation(self):
        store = ChromaVectorStoreService(
            persist_directory=self.temp_dir.name,
            collection_name="test_docs",
        )

        chunks = [
            {
                "chunk_index": 0,
                "content": "First chunk content",
                "metadata": {"filename": "guide.pdf", "page_number": 1, "chunk_index": 0},
            },
            {
                "chunk_index": 1,
                "content": "Second chunk content",
                "metadata": {"filename": "guide.pdf", "page_number": 2, "chunk_index": 1},
            },
        ]
        embeddings = [
            [0.1] * Config.EMBEDDING_DIMENSIONS,
            [0.2] * Config.EMBEDDING_DIMENSIONS,
        ]

        stored_count = store.store_document_chunks(
            "doc-uuid-1",
            chunks,
            embeddings,
            user_id="user-1",
        )
        self.assertEqual(stored_count, 2)
        self.assertEqual(store.count_vectors(), 2)

        # Simulate app restart with a fresh ChromaVectorStoreService pointing at the same directory
        del store
        gc.collect()

        reloaded_store = ChromaVectorStoreService(
            persist_directory=self.temp_dir.name,
            collection_name="test_docs",
        )
        self.assertEqual(reloaded_store.count_vectors(), 2)

        persisted = reloaded_store.get_document_chunks("doc-uuid-1", user_id="user-1")
        self.assertEqual(
            persisted["ids"],
            ["doc-uuid-1_chunk_0", "doc-uuid-1_chunk_1"],
        )
        self.assertEqual(
            persisted["documents"],
            ["First chunk content", "Second chunk content"],
        )
        self.assertEqual(
            persisted["metadatas"],
            [
                {
                    "document_id": "doc-uuid-1",
                    "user_id": "user-1",
                    "filename": "guide.pdf",
                    "page_number": 1,
                    "chunk_index": 0,
                },
                {
                    "document_id": "doc-uuid-1",
                    "user_id": "user-1",
                    "filename": "guide.pdf",
                    "page_number": 2,
                    "chunk_index": 1,
                },
            ],
        )

    def test_rejects_invalid_inputs_and_duplicate_chunk_indices(self):
        store = ChromaVectorStoreService(
            persist_directory=self.temp_dir.name,
            collection_name="test_docs",
        )

        with self.assertRaises(VectorStoreError) as empty_ctx:
            store.store_document_chunks("doc-1", [], [], user_id="user-1")
        self.assertEqual(empty_ctx.exception.status_code, 400)

        for bad_user in (None, "", "   ", True, "bad user!"):
            with self.assertRaises(VectorStoreError) as user_ctx:
                store.store_document_chunks(
                    "doc-1",
                    [{"chunk_index": 0, "content": "A", "metadata": {"filename": "a.pdf", "page_number": 1}}],
                    [[0.1] * Config.EMBEDDING_DIMENSIONS],
                    user_id=bad_user,
                )
            self.assertEqual(user_ctx.exception.status_code, 400)

        duplicate_chunks = [
            {
                "chunk_index": 0,
                "content": "A",
                "metadata": {"filename": "a.pdf", "page_number": 1, "chunk_index": 0},
            },
            {
                "chunk_index": 0,
                "content": "B",
                "metadata": {"filename": "a.pdf", "page_number": 1, "chunk_index": 0},
            },
        ]
        embeddings = [
            [0.1] * Config.EMBEDDING_DIMENSIONS,
            [0.2] * Config.EMBEDDING_DIMENSIONS,
        ]

        with self.assertRaises(VectorStoreError) as dup_ctx:
            store.store_document_chunks("doc-1", duplicate_chunks, embeddings, user_id="user-1")
        self.assertEqual(dup_ctx.exception.status_code, 500)

    def test_legacy_vectors_without_user_id_are_never_retrieved(self):
        store = ChromaVectorStoreService(
            persist_directory=self.temp_dir.name,
            collection_name="test_docs",
        )
        collection = store._get_collection()
        collection.add(
            ids=["legacy-doc_chunk_0"],
            embeddings=[[0.5] * Config.EMBEDDING_DIMENSIONS],
            documents=["Legacy unowned content"],
            metadatas=[
                {
                    "document_id": "legacy-doc",
                    "filename": "legacy.pdf",
                    "page_number": 1,
                    "chunk_index": 0,
                }
            ],
        )

        self.assertEqual(store.count_document_chunks("legacy-doc", user_id="user-1"), 0)
        self.assertEqual(store.count_user_chunks("user-1"), 0)
        self.assertEqual(
            store.query_similar_chunks(
                query_embedding=[0.5] * Config.EMBEDDING_DIMENSIONS,
                top_k=5,
                document_id=None,
                user_id="user-1",
            ),
            [],
        )
        self.assertEqual(
            store.query_similar_chunks(
                query_embedding=[0.5] * Config.EMBEDDING_DIMENSIONS,
                top_k=5,
                document_id="legacy-doc",
                user_id="user-1",
            ),
            [],
        )


if __name__ == "__main__":
    unittest.main()
