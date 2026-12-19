import logging
import uuid

from flask import Blueprint, current_app, jsonify, request

from app.config import Config
from app.security import require_internal_service_auth, validate_user_id
from app.services.document_service import (
    DocumentProcessingError,
    process_pdf_document,
)
from app.services.embedding_service import EmbeddingServiceError
from app.services.llm_service import LLMServiceError
from app.services.retrieval_service import RetrievalError
from app.services.vector_store_service import VectorStoreError
from app.workflows.rag_workflow import RAGWorkflowError

logger = logging.getLogger(__name__)

document_bp = Blueprint("documents", __name__)


def _resolve_user_id(body_user_id=None):
    header_name = current_app.config.get("USER_ID_HEADER", Config.USER_ID_HEADER)
    header_user_id = request.headers.get(header_name)

    if header_user_id is not None and body_user_id is not None:
        if str(header_user_id).strip() != str(body_user_id).strip():
            raise ValueError("Conflicting user_id values supplied.")

    raw_user_id = header_user_id if header_user_id is not None else body_user_id
    return validate_user_id(raw_user_id)


@document_bp.post("/documents/upload")
@require_internal_service_auth
def upload_document():
    if "file" not in request.files:
        return jsonify({"error": "Missing 'file' field in multipart form-data."}), 400

    uploaded_file = request.files["file"]
    if uploaded_file is None or not uploaded_file.filename or not uploaded_file.filename.strip():
        return jsonify({"error": "No file selected for upload."}), 400

    try:
        user_id = _resolve_user_id(request.form.get("user_id"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    file_bytes = uploaded_file.read()
    max_size_bytes = current_app.config.get(
        "MAX_FILE_SIZE_BYTES",
        Config.MAX_FILE_SIZE_BYTES,
    )

    try:
        processed = process_pdf_document(
            filename=uploaded_file.filename,
            content_type=uploaded_file.mimetype,
            file_bytes=file_bytes,
            max_size_bytes=max_size_bytes,
        )

        document_id = str(uuid.uuid4())
        chunks = processed["chunks"]
        texts = [chunk["content"] for chunk in chunks]

        embedding_service = current_app.extensions["embedding_service"]
        vector_store_service = current_app.extensions["vector_store_service"]

        embeddings = embedding_service.embed_texts(texts)
        stored_count = vector_store_service.store_document_chunks(
            document_id=document_id,
            chunks=chunks,
            embeddings=embeddings,
            user_id=user_id,
        )

        logger.info(
            "Processed and indexed document_id=%s user_id=%s filename='%s' pages=%d chunks=%d",
            document_id,
            user_id,
            processed["filename"],
            processed["page_count"],
            stored_count,
        )

        return jsonify(
            {
                "document_id": document_id,
                "user_id": user_id,
                "filename": processed["filename"],
                "page_count": processed["page_count"],
                "chunk_count": stored_count,
                "embedding": embedding_service.get_model_info(),
            }
        ), 200

    except (DocumentProcessingError, EmbeddingServiceError, VectorStoreError) as exc:
        logger.warning("Document upload rejected (%d): %s", exc.status_code, exc.message)
        return jsonify({"error": exc.message}), exc.status_code


@document_bp.post("/documents/search")
@require_internal_service_auth
def search_documents():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be a valid JSON object."}), 400

    try:
        user_id = _resolve_user_id(payload.get("user_id"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    retrieval_service = current_app.extensions["retrieval_service"]

    try:
        result = retrieval_service.search(
            question=payload.get("question"),
            document_id=payload.get("document_id"),
            top_k=payload.get("top_k"),
            user_id=user_id,
        )
        return jsonify(result), 200

    except (RetrievalError, EmbeddingServiceError, VectorStoreError) as exc:
        logger.warning("Document search rejected (%d): %s", exc.status_code, exc.message)
        return jsonify({"error": exc.message}), exc.status_code


@document_bp.post("/documents/ask")
@require_internal_service_auth
def ask_documents():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be a valid JSON object."}), 400

    try:
        user_id = _resolve_user_id(payload.get("user_id"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    rag_service = current_app.extensions["rag_service"]

    try:
        result = rag_service.ask(
            question=payload.get("question"),
            document_id=payload.get("document_id"),
            top_k=payload.get("top_k"),
            user_id=user_id,
        )
        return jsonify(result), 200

    except (
        RetrievalError,
        EmbeddingServiceError,
        VectorStoreError,
        LLMServiceError,
        RAGWorkflowError,
    ) as exc:
        logger.warning("Document ask rejected (%d): %s", exc.status_code, exc.message)
        return jsonify({"error": exc.message}), exc.status_code
