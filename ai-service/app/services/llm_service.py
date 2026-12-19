import logging
import os
import threading
from typing import Any, Callable

from app.config import Config

logger = logging.getLogger(__name__)

SYSTEM_INSTRUCTION = (
    "You are a grounded document question-answering assistant for AgentSphere AI. "
    "Answer the user's question using ONLY the provided document excerpts. "
    "Cite supporting sources inline using [filename, p. page_number] when available. "
    "Do not use outside knowledge, do not speculate, and do not fabricate facts. "
    "If the provided excerpts do not contain enough information to answer the question, "
    "respond with the exact insufficient-information message specified in the prompt."
)


class LLMServiceError(Exception):
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class GeminiLLMService:
    """Lazy-loading Google Gemini client for grounded RAG answer generation."""

    def __init__(
        self,
        model_name: str = Config.GEMINI_MODEL,
        temperature: float = Config.GEMINI_TEMPERATURE,
        max_output_tokens: int = Config.GEMINI_MAX_OUTPUT_TOKENS,
        insufficient_context_message: str = Config.RAG_INSUFFICIENT_CONTEXT_MESSAGE,
        client_factory: Callable[[str], Any] | None = None,
    ):
        self.model_name = (model_name or Config.GEMINI_MODEL).strip().removeprefix("models/")
        self.temperature = temperature
        self.max_output_tokens = max_output_tokens
        self.insufficient_context_message = insufficient_context_message
        self._client_factory = client_factory
        self._client: Any = None
        self._lock = threading.Lock()

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client

        with self._lock:
            if self._client is not None:
                return self._client

            api_key = os.environ.get("GEMINI_API_KEY", "").strip()
            if not api_key:
                logger.error("GEMINI_API_KEY environment variable is not configured.")
                raise LLMServiceError(
                    "Gemini API key is not configured on the server.",
                    status_code=503,
                )

            try:
                if self._client_factory is not None:
                    self._client = self._client_factory(api_key)
                else:
                    from google import genai

                    self._client = genai.Client(api_key=api_key)
            except LLMServiceError:
                raise
            except Exception as exc:
                logger.error("Failed to initialize Google Gemini client: %s", type(exc).__name__)
                raise LLMServiceError(
                    "Failed to initialize the Gemini LLM client.",
                    status_code=503,
                ) from exc

        return self._client

    def build_grounded_prompt(
        self,
        question: str,
        retrieved_chunks: list[dict[str, Any]],
    ) -> str:
        context_blocks: list[str] = []
        for idx, chunk in enumerate(retrieved_chunks, start=1):
            filename = chunk.get("filename") or "unknown.pdf"
            page_number = chunk.get("page_number")
            chunk_index = chunk.get("chunk_index")
            content = (chunk.get("content") or "").strip()

            page_label = f"p. {page_number}" if page_number is not None else "p. ?"
            context_blocks.append(
                f"[Source {idx}: {filename}, {page_label}, chunk {chunk_index}]\n{content}"
            )

        joined_context = "\n\n---\n\n".join(context_blocks)
        return (
            f"Document Excerpts:\n{joined_context}\n\n"
            f"Question:\n{question}\n\n"
            "Instructions:\n"
            "- Answer strictly based on the Document Excerpts above.\n"
            "- Include inline citations such as [filename, p. N].\n"
            f"- If the excerpts do not contain the answer, respond exactly with: "
            f'"{self.insufficient_context_message}"'
        )

    def generate_grounded_answer(
        self,
        question: str,
        retrieved_chunks: list[dict[str, Any]],
    ) -> str:
        if not retrieved_chunks:
            return self.insufficient_context_message

        client = self._get_client()
        prompt = self.build_grounded_prompt(question=question, retrieved_chunks=retrieved_chunks)

        try:
            from google.genai import types

            config = types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=self.temperature,
                max_output_tokens=self.max_output_tokens,
            )
            response = client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=config,
            )
        except LLMServiceError:
            raise
        except Exception as exc:
            logger.error(
                "Gemini answer generation failed (%s) for model '%s'",
                type(exc).__name__,
                self.model_name,
            )
            raise LLMServiceError(
                "Failed to generate an answer from the Gemini service.",
                status_code=502,
            ) from exc

        answer_text = (getattr(response, "text", None) or "").strip()
        if not answer_text:
            logger.warning("Gemini returned an empty response for model '%s'", self.model_name)
            raise LLMServiceError(
                "Gemini returned an empty answer.",
                status_code=502,
            )

        return answer_text
