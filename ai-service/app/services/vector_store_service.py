import logging
import os
import threading
from pathlib import Path
from typing import Any

from app.config import Config
from app.security import validate_user_id

logger = logging.getLogger(__name__)


class VectorStoreError(Exception):
    def __init__(self, message: str, status_code: int = 500):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class ChromaVectorStoreService:
    """Persistent local ChromaDB vector-storage service."""

    def __init__(
        self,
        persist_directory: str | Path = Config.CHROMA_PERSIST_DIRECTORY,
        collection_name: str = Config.CHROMA_COLLECTION_NAME,
        client: Any = None,
    ):
        self.persist_directory = str(persist_directory)
        self.collection_name = collection_name
        self._client = client
        self._collection: Any = None
        self._lock = threading.Lock()

    @staticmethod
    def build_vector_id(document_id: str, chunk_index: int) -> str:
        return f"{document_id}_chunk_{chunk_index}"

    def _get_collection(self) -> Any:
        if self._collection is not None:
            return self._collection

        with self._lock:
            if self._collection is not None:
                return self._collection

            try:
                if self._client is None:
                    import chromadb
                    from chromadb.config import Settings

                    os.makedirs(self.persist_directory, exist_ok=True)
                    self._client = chromadb.PersistentClient(
                        path=self.persist_directory,
                        settings=Settings(anonymized_telemetry=False),
                    )

                self._collection = self._client.get_or_create_collection(
                    name=self.collection_name,
                    metadata={"hnsw:space": "cosine"},
                )
            except Exception as exc:
                logger.exception(
                    "Failed to initialize ChromaDB collection '%s'",
                    self.collection_name,
                )
                raise VectorStoreError(
                    "Failed to initialize persistent vector storage.",
                    status_code=503,
                ) from exc

        return self._collection

    def store_document_chunks(
        self,
        document_id: str,
        chunks: list[dict[str, Any]],
        embeddings: list[list[float]],
        user_id: Any = None,
    ) -> int:
        if not document_id or not document_id.strip():
            raise VectorStoreError("Document ID is required for vector storage.", status_code=400)

        try:
            normalized_user_id = validate_user_id(user_id)
        except ValueError as exc:
            raise VectorStoreError(str(exc), status_code=400) from exc

        if not chunks or not embeddings or len(chunks) != len(embeddings):
            raise VectorStoreError(
                "Chunks and embeddings must be non-empty and equal in length.",
                status_code=400,
            )

        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict[str, Any]] = []

        for chunk in chunks:
            metadata = chunk.get("metadata") or {}
            chunk_index = int(chunk.get("chunk_index", metadata.get("chunk_index", 0)))
            vector_id = self.build_vector_id(document_id, chunk_index)

            ids.append(vector_id)
            documents.append(str(chunk["content"]))
            metadatas.append(
                {
                    "document_id": document_id,
                    "user_id": normalized_user_id,
                    "filename": str(metadata.get("filename", "")),
                    "page_number": int(metadata.get("page_number", 0)),
                    "chunk_index": chunk_index,
                }
            )

        if len(ids) != len(set(ids)):
            raise VectorStoreError(
                "Duplicate vector IDs detected for document chunks.",
                status_code=500,
            )

        collection = self._get_collection()

        try:
            collection.add(
                ids=ids,
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas,
            )
        except Exception as exc:
            logger.exception(
                "Failed to persist %d vector(s) for document_id=%s",
                len(ids),
                document_id,
            )
            raise VectorStoreError(
                "Failed to store document vectors in ChromaDB.",
                status_code=500,
            ) from exc

        logger.info(
            "Stored %d vector(s) for document_id=%s in collection '%s'",
            len(ids),
            document_id,
            self.collection_name,
        )
        return len(ids)

    def get_document_chunks(self, document_id: str, user_id: Any = None) -> dict[str, Any]:
        try:
            normalized_user_id = validate_user_id(user_id)
        except ValueError as exc:
            raise VectorStoreError(str(exc), status_code=400) from exc

        collection = self._get_collection()
        try:
            return collection.get(
                where={
                    "$and": [
                        {"user_id": normalized_user_id},
                        {"document_id": document_id},
                    ]
                },
                include=["documents", "metadatas"],
            )
        except Exception as exc:
            logger.exception(
                "Failed to retrieve vectors for document_id=%s",
                document_id,
            )
            raise VectorStoreError(
                "Failed to read document vectors from ChromaDB.",
                status_code=500,
            ) from exc

    def count_document_chunks(self, document_id: str, user_id: Any = None) -> int:
        try:
            normalized_user_id = validate_user_id(user_id)
        except ValueError as exc:
            raise VectorStoreError(str(exc), status_code=400) from exc

        collection = self._get_collection()
        try:
            result = collection.get(
                where={
                    "$and": [
                        {"user_id": normalized_user_id},
                        {"document_id": document_id},
                    ]
                },
                include=[],
            )
            return len(result.get("ids") or [])
        except Exception as exc:
            logger.exception(
                "Failed to check chunks for document_id=%s",
                document_id,
            )
            raise VectorStoreError(
                "Failed to verify document in ChromaDB.",
                status_code=500,
            ) from exc

    def count_user_chunks(self, user_id: Any) -> int:
        try:
            normalized_user_id = validate_user_id(user_id)
        except ValueError as exc:
            raise VectorStoreError(str(exc), status_code=400) from exc

        collection = self._get_collection()
        try:
            result = collection.get(
                where={"user_id": normalized_user_id},
                include=[],
            )
            return len(result.get("ids") or [])
        except Exception as exc:
            logger.exception(
                "Failed to count chunks for user_id=%s",
                normalized_user_id,
            )
            raise VectorStoreError(
                "Failed to verify user documents in ChromaDB.",
                status_code=500,
            ) from exc

    def query_similar_chunks(
        self,
        query_embedding: list[float],
        top_k: int = Config.RETRIEVAL_DEFAULT_TOP_K,
        document_id: str | None = None,
        user_id: Any = None,
    ) -> list[dict[str, Any]]:
        if not query_embedding:
            raise VectorStoreError("Query embedding must not be empty.", status_code=400)

        try:
            normalized_user_id = validate_user_id(user_id)
        except ValueError as exc:
            raise VectorStoreError(str(exc), status_code=400) from exc

        collection = self._get_collection()

        try:
            if document_id:
                available_count = self.count_document_chunks(
                    document_id,
                    user_id=normalized_user_id,
                )
                where_filter: dict[str, Any] = {
                    "$and": [
                        {"user_id": normalized_user_id},
                        {"document_id": document_id},
                    ]
                }
            else:
                available_count = self.count_user_chunks(normalized_user_id)
                where_filter = {"user_id": normalized_user_id}

            if available_count == 0:
                return []

            n_results = min(top_k, available_count)
            query_kwargs: dict[str, Any] = {
                "query_embeddings": [query_embedding],
                "n_results": n_results,
                "where": where_filter,
                "include": ["documents", "metadatas", "distances"],
            }

            raw_results = collection.query(**query_kwargs)
        except VectorStoreError:
            raise
        except Exception as exc:
            logger.exception(
                "Vector similarity search failed (document_id=%s, top_k=%s)",
                document_id,
                top_k,
            )
            raise VectorStoreError(
                "Failed to query vector storage.",
                status_code=500,
            ) from exc

        documents = (raw_results.get("documents") or [[]])[0]
        metadatas = (raw_results.get("metadatas") or [[]])[0]
        distances = (raw_results.get("distances") or [[]])[0]

        matches: list[dict[str, Any]] = []
        for content, metadata, distance in zip(documents, metadatas, distances):
            meta = metadata or {}
            dist_value = float(distance)
            matches.append(
                {
                    "document_id": meta.get("document_id"),
                    "filename": meta.get("filename"),
                    "page_number": meta.get("page_number"),
                    "chunk_index": meta.get("chunk_index"),
                    "content": content,
                    "distance": round(dist_value, 6),
                    "score": round(max(0.0, 1.0 - dist_value), 6),
                }
            )

        logger.info(
            "Vector search returned %d result(s) (document_id=%s, top_k=%d)",
            len(matches),
            document_id,
            top_k,
        )
        return matches

    def count_vectors(self) -> int:
        collection = self._get_collection()
        try:
            return int(collection.count())
        except Exception as exc:
            logger.exception("Failed to count vectors in collection '%s'", self.collection_name)
            raise VectorStoreError(
                "Failed to query vector count from ChromaDB.",
                status_code=500,
            ) from exc
