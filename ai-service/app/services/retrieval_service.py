import logging
import uuid
from typing import Any

from app.config import Config
from app.security import validate_user_id
from app.services.embedding_service import EmbeddingService
from app.services.vector_store_service import ChromaVectorStoreService

logger = logging.getLogger(__name__)


class RetrievalError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class RetrievalService:
    """Semantic similarity retrieval service backed by local embeddings and ChromaDB."""

    def __init__(
        self,
        embedding_service: EmbeddingService,
        vector_store_service: ChromaVectorStoreService,
        default_top_k: int = Config.RETRIEVAL_DEFAULT_TOP_K,
        min_top_k: int = Config.RETRIEVAL_MIN_TOP_K,
        max_top_k: int = Config.RETRIEVAL_MAX_TOP_K,
        max_question_length: int = Config.RETRIEVAL_MAX_QUESTION_LENGTH,
    ):
        self.embedding_service = embedding_service
        self.vector_store_service = vector_store_service
        self.default_top_k = default_top_k
        self.min_top_k = min_top_k
        self.max_top_k = max_top_k
        self.max_question_length = max_question_length

    def validate_query(
        self,
        question: Any,
        document_id: Any = None,
        top_k: Any = None,
        user_id: Any = None,
    ) -> tuple[str, str | None, int, str]:
        """Validate and normalize query parameters without executing vector search."""
        normalized_question = self._validate_question(question)
        normalized_document_id = self._validate_document_id(document_id)
        resolved_top_k = self._validate_top_k(top_k)
        normalized_user_id = self._validate_user_id(user_id)
        return normalized_question, normalized_document_id, resolved_top_k, normalized_user_id

    def search(
        self,
        question: Any,
        document_id: Any = None,
        top_k: Any = None,
        user_id: Any = None,
    ) -> dict[str, Any]:
        (
            normalized_question,
            normalized_document_id,
            resolved_top_k,
            normalized_user_id,
        ) = self.validate_query(
            question=question,
            document_id=document_id,
            top_k=top_k,
            user_id=user_id,
        )

        if normalized_document_id is not None:
            chunk_count = self.vector_store_service.count_document_chunks(
                normalized_document_id,
                user_id=normalized_user_id,
            )
            if chunk_count == 0:
                raise RetrievalError(
                    f"Document '{normalized_document_id}' was not found for this user.",
                    status_code=404,
                )

        embeddings = self.embedding_service.embed_texts([normalized_question])
        query_embedding = embeddings[0]

        results = self.vector_store_service.query_similar_chunks(
            query_embedding=query_embedding,
            top_k=resolved_top_k,
            document_id=normalized_document_id,
            user_id=normalized_user_id,
        )

        logger.info(
            "Retrieval completed (user_id=%s, document_id=%s, top_k=%d, result_count=%d)",
            normalized_user_id,
            normalized_document_id,
            resolved_top_k,
            len(results),
        )

        return {
            "question": normalized_question,
            "document_id": normalized_document_id,
            "user_id": normalized_user_id,
            "top_k": resolved_top_k,
            "result_count": len(results),
            "results": results,
        }

    def _validate_question(self, question: Any) -> str:
        if not isinstance(question, str):
            raise RetrievalError("Question must be a non-empty string.", status_code=400)

        trimmed = question.strip()
        if not trimmed:
            raise RetrievalError("Question is required.", status_code=400)

        if len(trimmed) > self.max_question_length:
            raise RetrievalError(
                f"Question cannot exceed {self.max_question_length} characters.",
                status_code=400,
            )

        return trimmed

    def _validate_document_id(self, document_id: Any) -> str | None:
        if document_id is None:
            return None

        if not isinstance(document_id, str):
            raise RetrievalError("document_id must be a valid UUID string.", status_code=400)

        trimmed = document_id.strip()
        if not trimmed:
            return None

        try:
            parsed = uuid.UUID(trimmed)
        except ValueError as exc:
            raise RetrievalError(
                "document_id must be a valid UUID string.",
                status_code=400,
            ) from exc

        return str(parsed)

    def _validate_top_k(self, top_k: Any) -> int:
        if top_k is None:
            return self.default_top_k

        if isinstance(top_k, bool) or not isinstance(top_k, int):
            raise RetrievalError(
                f"top_k must be an integer between {self.min_top_k} and {self.max_top_k}.",
                status_code=400,
            )

        if top_k < self.min_top_k or top_k > self.max_top_k:
            raise RetrievalError(
                f"top_k must be between {self.min_top_k} and {self.max_top_k}.",
                status_code=400,
            )

        return top_k

    def _validate_user_id(self, user_id: Any) -> str:
        try:
            return validate_user_id(user_id)
        except ValueError as exc:
            raise RetrievalError(str(exc), status_code=400) from exc
