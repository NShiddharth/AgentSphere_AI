import logging

from flask import Flask, jsonify
from werkzeug.exceptions import RequestEntityTooLarge

from app.config import Config
from app.routes.document import document_bp
from app.routes.health import health_bp
from app.services.embedding_service import EmbeddingService
from app.services.llm_service import GeminiLLMService
from app.services.rag_service import RAGService
from app.services.retrieval_service import RetrievalService
from app.services.vector_store_service import ChromaVectorStoreService


def create_app(test_config: dict | None = None):
    app = Flask(__name__)
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    # Allow slight multipart boundary overhead so exact 10 MB PDFs reach file-size validation.
    max_file_size = app.config.get("MAX_FILE_SIZE_BYTES", Config.MAX_FILE_SIZE_BYTES)
    app.config["MAX_CONTENT_LENGTH"] = max_file_size + (256 * 1024)

    if not logging.getLogger().handlers:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        )

    # Services are lazy-initialized and do not load the model or touch disk on app startup.
    embedding_service = EmbeddingService(
        model_name=app.config["EMBEDDING_MODEL_NAME"],
        device=app.config["EMBEDDING_DEVICE"],
        expected_dimensions=app.config["EMBEDDING_DIMENSIONS"],
    )
    vector_store_service = ChromaVectorStoreService(
        persist_directory=app.config["CHROMA_PERSIST_DIRECTORY"],
        collection_name=app.config["CHROMA_COLLECTION_NAME"],
    )

    retrieval_service = RetrievalService(
        embedding_service=embedding_service,
        vector_store_service=vector_store_service,
        default_top_k=app.config["RETRIEVAL_DEFAULT_TOP_K"],
        min_top_k=app.config["RETRIEVAL_MIN_TOP_K"],
        max_top_k=app.config["RETRIEVAL_MAX_TOP_K"],
        max_question_length=app.config["RETRIEVAL_MAX_QUESTION_LENGTH"],
    )
    llm_service = GeminiLLMService(
        model_name=app.config["GEMINI_MODEL"],
        temperature=app.config["GEMINI_TEMPERATURE"],
        max_output_tokens=app.config["GEMINI_MAX_OUTPUT_TOKENS"],
        insufficient_context_message=app.config["RAG_INSUFFICIENT_CONTEXT_MESSAGE"],
    )
    rag_service = RAGService(
        retrieval_service=retrieval_service,
        llm_service=llm_service,
        insufficient_context_message=app.config["RAG_INSUFFICIENT_CONTEXT_MESSAGE"],
    )

    app.extensions["embedding_service"] = embedding_service
    app.extensions["vector_store_service"] = vector_store_service
    app.extensions["retrieval_service"] = retrieval_service
    app.extensions["llm_service"] = llm_service
    app.extensions["rag_service"] = rag_service

    app.register_blueprint(health_bp, url_prefix="/api/v1")
    app.register_blueprint(document_bp, url_prefix="/api/v1")

    @app.errorhandler(RequestEntityTooLarge)
    def handle_file_too_large(_error):
        return jsonify({"error": "File size exceeds the 10 MB limit."}), 413

    return app
