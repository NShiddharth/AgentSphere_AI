import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


class Config:
    MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB
    MAX_CONTENT_LENGTH = MAX_FILE_SIZE_BYTES
    ALLOWED_EXTENSIONS = frozenset({"pdf"})
    ALLOWED_MIME_TYPES = frozenset({
        "application/pdf",
        "application/x-pdf",
        "application/octet-stream",
    })
    PDF_CHUNK_SIZE = 1000
    PDF_CHUNK_OVERLAP = 200

    # Local Hugging Face embedding configuration (CPU by default)
    EMBEDDING_MODEL_NAME = os.environ.get(
        "EMBEDDING_MODEL_NAME",
        "sentence-transformers/all-MiniLM-L6-v2",
    )
    EMBEDDING_DIMENSIONS = int(os.environ.get("EMBEDDING_DIMENSIONS", "384"))
    EMBEDDING_DEVICE = os.environ.get("EMBEDDING_DEVICE", "cpu")

    # Persistent local ChromaDB storage
    CHROMA_PERSIST_DIRECTORY = os.environ.get(
        "CHROMA_PERSIST_DIRECTORY",
        str(BASE_DIR / "vector_store"),
    )
    CHROMA_COLLECTION_NAME = os.environ.get(
        "CHROMA_COLLECTION_NAME",
        "agentsphere_documents",
    )

    # RAG retrieval defaults and bounds
    RETRIEVAL_DEFAULT_TOP_K = int(os.environ.get("RETRIEVAL_DEFAULT_TOP_K", "5"))
    RETRIEVAL_MIN_TOP_K = 1
    RETRIEVAL_MAX_TOP_K = 20
    RETRIEVAL_MAX_QUESTION_LENGTH = 2000

    # Google Gemini LLM configuration (reads GEMINI_API_KEY lazily from environment)
    GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    GEMINI_TEMPERATURE = float(os.environ.get("GEMINI_TEMPERATURE", "0.1"))
    GEMINI_MAX_OUTPUT_TOKENS = int(os.environ.get("GEMINI_MAX_OUTPUT_TOKENS", "1024"))
    RAG_INSUFFICIENT_CONTEXT_MESSAGE = (
        "The uploaded document does not provide sufficient information to answer this question."
    )

    # Internal service-to-service authentication (Spring Boot -> Flask)
    INTERNAL_SERVICE_TOKEN = os.environ.get("AI_SERVICE_INTERNAL_TOKEN", "")
    INTERNAL_SERVICE_HEADER = "X-Internal-Service-Token"
    USER_ID_HEADER = "X-User-Id"
    MAX_USER_ID_LENGTH = 128
