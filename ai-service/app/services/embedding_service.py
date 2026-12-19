import logging
import threading
from typing import Any, Callable

from app.config import Config

logger = logging.getLogger(__name__)


class EmbeddingServiceError(Exception):
    def __init__(self, message: str, status_code: int = 500):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class EmbeddingService:
    """Lazy-loading local Hugging Face embedding service running on CPU by default."""

    def __init__(
        self,
        model_name: str = Config.EMBEDDING_MODEL_NAME,
        device: str = Config.EMBEDDING_DEVICE,
        expected_dimensions: int = Config.EMBEDDING_DIMENSIONS,
        model_loader: Callable[[str, str], Any] | None = None,
    ):
        self.model_name = model_name
        self.device = device
        self.expected_dimensions = expected_dimensions
        self._model_loader = model_loader
        self._model: Any = None
        self._lock = threading.Lock()

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def _get_model(self) -> Any:
        if self._model is not None:
            return self._model

        with self._lock:
            if self._model is not None:
                return self._model

            logger.info(
                "Initializing embedding model '%s' on device '%s'",
                self.model_name,
                self.device,
            )

            try:
                if self._model_loader is not None:
                    self._model = self._model_loader(self.model_name, self.device)
                else:
                    from sentence_transformers import SentenceTransformer

                    self._model = SentenceTransformer(
                        self.model_name,
                        device=self.device,
                    )
            except Exception as exc:
                logger.exception(
                    "Failed to load embedding model '%s' on device '%s'",
                    self.model_name,
                    self.device,
                )
                raise EmbeddingServiceError(
                    "Failed to load the local embedding model.",
                    status_code=503,
                ) from exc

        return self._model

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts or any(not isinstance(text, str) or not text.strip() for text in texts):
            raise EmbeddingServiceError(
                "Cannot generate embeddings for empty text chunks.",
                status_code=400,
            )

        model = self._get_model()

        try:
            raw_embeddings = model.encode(
                texts,
                convert_to_numpy=True,
                normalize_embeddings=True,
            )
        except Exception as exc:
            logger.exception(
                "Embedding generation failed for %d chunk(s)",
                len(texts),
            )
            raise EmbeddingServiceError(
                "Failed to generate embeddings for document chunks.",
                status_code=500,
            ) from exc

        embeddings = self._normalize_vectors(raw_embeddings, expected_count=len(texts))
        logger.info("Generated %d embedding vector(s)", len(embeddings))
        return embeddings

    def _normalize_vectors(
        self,
        raw_embeddings: Any,
        expected_count: int,
    ) -> list[list[float]]:
        if hasattr(raw_embeddings, "tolist"):
            vectors = raw_embeddings.tolist()
        else:
            vectors = [
                vec.tolist() if hasattr(vec, "tolist") else list(vec)
                for vec in raw_embeddings
            ]

        if len(vectors) != expected_count:
            raise EmbeddingServiceError(
                "Embedding count mismatch while encoding document chunks.",
                status_code=500,
            )

        normalized: list[list[float]] = []
        for vector in vectors:
            if len(vector) != self.expected_dimensions:
                raise EmbeddingServiceError(
                    "Unexpected embedding vector dimensions.",
                    status_code=500,
                )
            normalized.append([float(value) for value in vector])

        return normalized

    def get_model_info(self) -> dict[str, Any]:
        return {
            "model": self.model_name,
            "dimensions": self.expected_dimensions,
            "device": self.device,
        }
