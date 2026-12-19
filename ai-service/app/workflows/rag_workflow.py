import logging
import re
from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.config import Config
from app.services.embedding_service import EmbeddingServiceError
from app.services.llm_service import GeminiLLMService, LLMServiceError
from app.services.retrieval_service import RetrievalError, RetrievalService
from app.services.vector_store_service import VectorStoreError

logger = logging.getLogger(__name__)

_CITATION_PATTERN = re.compile(r"\[([^\]\n,]+?),\s*p\.?\s*(\d+)\]")
_WORD_PATTERN = re.compile(r"[a-zA-Z0-9]{4,}")
_STOPWORDS = frozenset(
    {
        "this",
        "that",
        "with",
        "from",
        "have",
        "were",
        "been",
        "will",
        "would",
        "could",
        "should",
        "about",
        "there",
        "their",
        "which",
        "when",
        "where",
        "what",
        "into",
        "only",
        "also",
        "than",
        "then",
        "them",
        "they",
        "these",
        "those",
        "such",
        "using",
        "based",
        "according",
        "document",
        "documents",
        "page",
        "pages",
        "source",
        "sources",
    }
)


class RAGWorkflowError(Exception):
    def __init__(self, message: str, status_code: int = 500):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class RAGWorkflowState(TypedDict, total=False):
    question: Any
    normalized_question: str
    document_id: Any
    normalized_document_id: str | None
    user_id: Any
    normalized_user_id: str
    top_k: Any
    resolved_top_k: int
    retrieved_chunks: list[dict[str, Any]]
    sources: list[dict[str, Any]]
    generated_answer: str
    final_answer: str
    model: str
    verification_status: Literal[
        "pending",
        "verified",
        "insufficient_context",
        "failed",
        "error",
    ]
    verification_reason: str | None
    verified: bool
    route: str
    error_message: str | None
    error_status_code: int | None


class RAGWorkflow:
    """LangGraph multi-agent workflow for grounded RAG question answering."""

    def __init__(
        self,
        retrieval_service: RetrievalService,
        llm_service: GeminiLLMService,
        insufficient_context_message: str = Config.RAG_INSUFFICIENT_CONTEXT_MESSAGE,
    ):
        self.retrieval_service = retrieval_service
        self.llm_service = llm_service
        self.insufficient_context_message = insufficient_context_message
        self.graph = self._build_graph()

    def _build_graph(self):
        builder = StateGraph(RAGWorkflowState)

        builder.add_node("coordinator", self._coordinator_node)
        builder.add_node("retrieval_agent", self._retrieval_node)
        builder.add_node("answer_agent", self._answer_generation_node)
        builder.add_node("verification_agent", self._verification_node)
        builder.add_node("writer_agent", self._writer_node)

        builder.add_edge(START, "coordinator")
        builder.add_conditional_edges(
            "coordinator",
            self._route_from_coordinator,
            {
                "retrieve": "retrieval_agent",
                "error": END,
            },
        )
        builder.add_conditional_edges(
            "retrieval_agent",
            self._route_from_retrieval,
            {
                "generate": "answer_agent",
                "no_context": "writer_agent",
                "error": END,
            },
        )
        builder.add_conditional_edges(
            "answer_agent",
            self._route_from_answer,
            {
                "verify": "verification_agent",
                "error": END,
            },
        )
        builder.add_conditional_edges(
            "verification_agent",
            self._route_from_verification,
            {
                "write": "writer_agent",
                "unverified": "writer_agent",
                "error": END,
            },
        )
        builder.add_edge("writer_agent", END)

        return builder.compile()

    def _coordinator_node(self, state: RAGWorkflowState) -> dict[str, Any]:
        try:
            (
                normalized_question,
                normalized_document_id,
                resolved_top_k,
                normalized_user_id,
            ) = self.retrieval_service.validate_query(
                question=state.get("question"),
                document_id=state.get("document_id"),
                top_k=state.get("top_k"),
                user_id=state.get("user_id"),
            )
            return {
                "normalized_question": normalized_question,
                "normalized_document_id": normalized_document_id,
                "normalized_user_id": normalized_user_id,
                "resolved_top_k": resolved_top_k,
                "verification_status": "pending",
                "verification_reason": None,
                "verified": False,
                "error_message": None,
                "error_status_code": None,
                "route": "retrieve",
            }
        except RetrievalError as exc:
            return {
                "verification_status": "error",
                "verified": False,
                "error_message": exc.message,
                "error_status_code": exc.status_code,
                "route": "error",
            }
        except Exception as exc:
            logger.error("Coordinator validation failed (%s)", type(exc).__name__)
            return {
                "verification_status": "error",
                "verified": False,
                "error_message": "Invalid RAG workflow request.",
                "error_status_code": 400,
                "route": "error",
            }

    def _retrieval_node(self, state: RAGWorkflowState) -> dict[str, Any]:
        try:
            retrieval_result = self.retrieval_service.search(
                question=state["normalized_question"],
                document_id=state.get("normalized_document_id"),
                top_k=state.get("resolved_top_k"),
                user_id=state.get("normalized_user_id"),
            )
        except (RetrievalError, EmbeddingServiceError, VectorStoreError) as exc:
            return {
                "verification_status": "error",
                "verified": False,
                "error_message": exc.message,
                "error_status_code": exc.status_code,
                "route": "error",
            }
        except Exception as exc:
            logger.error("Retrieval agent failed (%s)", type(exc).__name__)
            return {
                "verification_status": "error",
                "verified": False,
                "error_message": "Document retrieval failed.",
                "error_status_code": 500,
                "route": "error",
            }

        chunks = retrieval_result.get("results", [])
        sources = [
            {
                "document_id": chunk.get("document_id"),
                "filename": chunk.get("filename"),
                "page_number": chunk.get("page_number"),
                "chunk_index": chunk.get("chunk_index"),
                "distance": chunk.get("distance"),
                "score": chunk.get("score"),
            }
            for chunk in chunks
        ]

        if not chunks:
            logger.info(
                "Retrieval agent found no matching chunks (document_id=%s)",
                retrieval_result.get("document_id"),
            )
            return {
                "normalized_question": retrieval_result["question"],
                "normalized_document_id": retrieval_result.get("document_id"),
                "retrieved_chunks": [],
                "sources": [],
                "verification_status": "insufficient_context",
                "verification_reason": "No relevant document chunks were retrieved.",
                "verified": True,
                "route": "no_context",
            }

        return {
            "normalized_question": retrieval_result["question"],
            "normalized_document_id": retrieval_result.get("document_id"),
            "retrieved_chunks": chunks,
            "sources": sources,
            "route": "generate",
        }

    def _answer_generation_node(self, state: RAGWorkflowState) -> dict[str, Any]:
        try:
            answer = self.llm_service.generate_grounded_answer(
                question=state["normalized_question"],
                retrieved_chunks=state.get("retrieved_chunks", []),
            )
            return {
                "generated_answer": answer,
                "model": self.llm_service.model_name,
                "route": "verify",
            }
        except LLMServiceError as exc:
            return {
                "verification_status": "error",
                "verified": False,
                "error_message": exc.message,
                "error_status_code": exc.status_code,
                "route": "error",
            }
        except Exception as exc:
            logger.error("Answer generation agent failed (%s)", type(exc).__name__)
            return {
                "verification_status": "error",
                "verified": False,
                "error_message": "Failed to generate an answer from the LLM service.",
                "error_status_code": 502,
                "route": "error",
            }

    def _verification_node(self, state: RAGWorkflowState) -> dict[str, Any]:
        try:
            answer = (state.get("generated_answer") or "").strip()
            chunks = state.get("retrieved_chunks") or []

            if not answer:
                return {
                    "verification_status": "failed",
                    "verification_reason": "Generated answer is empty.",
                    "verified": False,
                    "route": "unverified",
                }

            if answer == self.insufficient_context_message:
                return {
                    "verification_status": "insufficient_context",
                    "verification_reason": "Model indicated retrieved excerpts lack sufficient information.",
                    "verified": True,
                    "route": "write",
                }

            if not chunks:
                return {
                    "verification_status": "failed",
                    "verification_reason": "Cannot verify an answer without retrieved chunks.",
                    "verified": False,
                    "route": "unverified",
                }

            citation_ok, citation_reason = self._verify_citations(answer, chunks)
            if not citation_ok:
                logger.warning("Verification agent rejected answer: %s", citation_reason)
                return {
                    "verification_status": "failed",
                    "verification_reason": citation_reason,
                    "verified": False,
                    "route": "unverified",
                }

            grounding_ok, grounding_reason = self._verify_grounding(answer, chunks)
            if not grounding_ok:
                logger.warning("Verification agent rejected answer: %s", grounding_reason)
                return {
                    "verification_status": "failed",
                    "verification_reason": grounding_reason,
                    "verified": False,
                    "route": "unverified",
                }

            return {
                "verification_status": "verified",
                "verification_reason": None,
                "verified": True,
                "route": "write",
            }
        except Exception as exc:
            logger.error("Verification agent failed (%s)", type(exc).__name__)
            return {
                "verification_status": "error",
                "verified": False,
                "error_message": "Answer verification failed.",
                "error_status_code": 500,
                "route": "error",
            }

    def _writer_node(self, state: RAGWorkflowState) -> dict[str, Any]:
        status = state.get("verification_status")
        verified = bool(state.get("verified"))
        model_name = state.get("model") or self.llm_service.model_name

        if status == "verified" and verified:
            final_answer = (state.get("generated_answer") or "").strip()
        else:
            # Never return an unsupported or unverified answer as verified.
            final_answer = self.insufficient_context_message

        return {
            "final_answer": final_answer,
            "model": model_name,
            "sources": state.get("sources", []),
        }

    @staticmethod
    def _extract_cited_sentences(
        answer: str,
    ) -> list[tuple[str, list[tuple[str, str]]]]:
        citations: list[tuple[str, str]] = []

        def replace_citation(match: re.Match) -> str:
            citations.append(
                (match.group(1).strip(), match.group(2).strip())
            )
            return f" CITATIONTOKEN{len(citations) - 1} "

        # Mask complete citation expressions before sentence splitting.
        masked_answer = _CITATION_PATTERN.sub(replace_citation, answer)

        segments = re.split(
            r"(?<=[.!?])\s+|\n+",
            masked_answer,
        )

        results: list[tuple[str, list[tuple[str, str]]]] = []

        for segment in segments:
            citation_indexes = [
                int(index)
                for index in re.findall(r"CITATIONTOKEN(\d+)", segment)
            ]

            sentence = re.sub(
                r"CITATIONTOKEN\d+",
                " ",
                segment,
            ).strip()

            sentence_citations = [
                citations[index]
                for index in citation_indexes
            ]

            if sentence:
                results.append((sentence, sentence_citations))
            elif sentence_citations and results:
                previous_sentence, previous_citations = results[-1]
                results[-1] = (
                    previous_sentence,
                    previous_citations + sentence_citations,
                )

        return results
    def _verify_citations(
        self,
        answer: str,
        chunks: list[dict[str, Any]],
    ) -> tuple[bool, str | None]:
        valid_pairs = {
            (
                str(chunk.get("filename") or "").strip().lower(),
                str(chunk.get("page_number"))
                if chunk.get("page_number") is not None
                else None,
            )
            for chunk in chunks
            if chunk.get("filename")
        }

        if not valid_pairs:
            return False, "No valid retrieved document sources are available."

        sentences = self._extract_cited_sentences(answer)

        if not sentences:
            return False, "Answer contains no verifiable content."

        for index, (sentence, citations) in enumerate(sentences, start=1):
            if not citations:
                return (
                    False,
                    f"Answer sentence {index} does not contain an inline source citation.",
                )

            for cited_file, cited_page in citations:
                if (cited_file.lower(), cited_page) not in valid_pairs:
                    return (
                        False,
                        f"Citation [{cited_file}, p. {cited_page}] "
                        "does not match retrieved sources.",
                    )

        return True, None

    def _verify_grounding(
        self,
        answer: str,
        chunks: list[dict[str, Any]],
    ) -> tuple[bool, str | None]:
        sentences = self._extract_cited_sentences(answer)

        if not sentences:
            return False, "Answer contains no verifiable content."

        chunks_by_source: dict[tuple[str, str], list[str]] = {}

        for chunk in chunks:
            filename = str(chunk.get("filename") or "").strip().lower()
            page_number = (
                str(chunk.get("page_number"))
                if chunk.get("page_number") is not None
                else None
            )

            if filename and page_number is not None:
                chunks_by_source.setdefault(
                    (filename, page_number),
                    [],
                ).append(str(chunk.get("content") or ""))

        for index, (sentence, citations) in enumerate(sentences, start=1):
            if not citations:
                return (
                    False,
                    f"Answer sentence {index} does not contain an inline source citation.",
                )

            cited_content: list[str] = []

            for cited_file, cited_page in citations:
                source_key = (cited_file.lower(), cited_page)

                if source_key not in chunks_by_source:
                    return (
                        False,
                        f"Citation [{cited_file}, p. {cited_page}] "
                        "does not match retrieved sources.",
                    )

                cited_content.extend(chunks_by_source[source_key])

            context_tokens = {
                token.lower()
                for token in _WORD_PATTERN.findall(" ".join(cited_content))
                if token.lower() not in _STOPWORDS
            }

            sentence_tokens = {
                token.lower()
                for token in _WORD_PATTERN.findall(sentence)
                if token.lower() not in _STOPWORDS
            }

            if not sentence_tokens:
                continue

            if not context_tokens:
                return (
                    False,
                    f"Cited source for answer sentence {index} "
                    "contains no verifiable content.",
                )

            matching_tokens = sentence_tokens & context_tokens
            overlap_ratio = len(matching_tokens) / len(sentence_tokens)
            minimum_matches = 1 if len(sentence_tokens) == 1 else 2

            if (
                len(matching_tokens) < minimum_matches
                or overlap_ratio < 0.35
            ):
                return (
                    False,
                    f"Answer sentence {index} is not sufficiently grounded "
                    "in its cited document source.",
                )

        return True, None
    @staticmethod
    def _route_from_coordinator(state: RAGWorkflowState) -> str:
        return state.get("route", "error")

    @staticmethod
    def _route_from_retrieval(state: RAGWorkflowState) -> str:
        return state.get("route", "error")

    @staticmethod
    def _route_from_answer(state: RAGWorkflowState) -> str:
        return state.get("route", "error")

    @staticmethod
    def _route_from_verification(state: RAGWorkflowState) -> str:
        return state.get("route", "error")

    def run(
        self,
        question: Any,
        document_id: Any = None,
        top_k: Any = None,
        user_id: Any = None,
    ) -> RAGWorkflowState:
        initial_state: RAGWorkflowState = {
            "question": question,
            "document_id": document_id,
            "top_k": top_k,
            "user_id": user_id,
            "verification_status": "pending",
            "verified": False,
        }
        result: RAGWorkflowState = self.graph.invoke(initial_state)

        if result.get("error_message"):
            raise RAGWorkflowError(
                message=result["error_message"],
                status_code=int(result.get("error_status_code") or 500),
            )

        return result
