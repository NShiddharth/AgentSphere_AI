import logging
from typing import Any

from app.config import Config
from app.services.llm_service import GeminiLLMService
from app.services.retrieval_service import RetrievalService
from app.workflows.rag_workflow import RAGWorkflow

logger = logging.getLogger(__name__)


class RAGService:
    """Coordinates semantic retrieval and grounded LLM answer generation via LangGraph."""

    def __init__(
        self,
        retrieval_service: RetrievalService,
        llm_service: GeminiLLMService,
        insufficient_context_message: str = Config.RAG_INSUFFICIENT_CONTEXT_MESSAGE,
        workflow: RAGWorkflow | None = None,
    ):
        self.retrieval_service = retrieval_service
        self.llm_service = llm_service
        self.insufficient_context_message = insufficient_context_message
        self.workflow = workflow or RAGWorkflow(
            retrieval_service=retrieval_service,
            llm_service=llm_service,
            insufficient_context_message=insufficient_context_message,
        )

    def ask(
        self,
        question: Any,
        document_id: Any = None,
        top_k: Any = None,
        user_id: Any = None,
    ) -> dict[str, Any]:
        state = self.workflow.run(
            question=question,
            document_id=document_id,
            top_k=top_k,
            user_id=user_id,
        )

        sources = state.get("sources", [])
        model_name = state.get("model") or self.llm_service.model_name

        logger.info(
            "RAG workflow completed (document_id=%s, verification_status=%s, sources=%d, model=%s)",
            state.get("normalized_document_id"),
            state.get("verification_status"),
            len(sources),
            model_name,
        )

        return {
            "question": state["normalized_question"],
            "document_id": state.get("normalized_document_id"),
            "answer": state["final_answer"],
            "sources": sources,
            "model": model_name,
        }
