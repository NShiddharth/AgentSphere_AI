import io
from dataclasses import dataclass
from typing import Any

from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from werkzeug.utils import secure_filename

from app.config import Config

PDF_MAGIC_PREFIX = b"%PDF-"


class DocumentProcessingError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class InvalidDocumentError(DocumentProcessingError):
    def __init__(self, message: str):
        super().__init__(message, status_code=400)


class DocumentTooLargeError(DocumentProcessingError):
    def __init__(self, message: str = "File size exceeds the 10 MB limit."):
        super().__init__(message, status_code=413)


class UnsupportedMediaTypeError(DocumentProcessingError):
    def __init__(self, message: str = "Only PDF files are supported."):
        super().__init__(message, status_code=415)


class EmptyDocumentError(DocumentProcessingError):
    def __init__(self, message: str = "The uploaded PDF contains no extractable text."):
        super().__init__(message, status_code=422)


@dataclass(frozen=True)
class PageText:
    page_number: int
    text: str


def validate_pdf_upload(
    filename: str | None,
    content_type: str | None,
    file_bytes: bytes,
    max_size_bytes: int = Config.MAX_FILE_SIZE_BYTES,
) -> str:
    if not filename or not filename.strip():
        raise InvalidDocumentError("Filename is required.")

    sanitized_name = secure_filename(filename.strip())
    if not sanitized_name:
        raise InvalidDocumentError("Invalid filename.")

    if "." not in sanitized_name:
        raise UnsupportedMediaTypeError("Only PDF files (.pdf) are supported.")

    extension = sanitized_name.rsplit(".", 1)[1].lower()
    if extension not in Config.ALLOWED_EXTENSIONS:
        raise UnsupportedMediaTypeError("Only PDF files (.pdf) are supported.")

    if content_type:
        normalized_mime = content_type.split(";", 1)[0].strip().lower()
        if normalized_mime and normalized_mime not in Config.ALLOWED_MIME_TYPES:
            raise UnsupportedMediaTypeError(
                f"Unsupported media type '{normalized_mime}'. Only PDF files are supported."
            )

    if not file_bytes:
        raise InvalidDocumentError("Uploaded file is empty.")

    if len(file_bytes) > max_size_bytes:
        raise DocumentTooLargeError(
            f"File size exceeds the maximum allowed limit of {max_size_bytes // (1024 * 1024)} MB."
        )

    header_slice = file_bytes[:1024].lstrip(b"\xef\xbb\xbf \t\r\n")
    if not header_slice.startswith(PDF_MAGIC_PREFIX):
        raise InvalidDocumentError(
            "Invalid PDF file content. The file does not have a valid PDF signature."
        )

    return sanitized_name


def extract_pdf_pages(file_bytes: bytes) -> list[PageText]:
    try:
        reader = PdfReader(io.BytesIO(file_bytes), strict=False)
    except (PdfReadError, ValueError, TypeError, OSError) as exc:
        raise InvalidDocumentError("Malformed or unreadable PDF file.") from exc

    if reader.is_encrypted:
        raise InvalidDocumentError("Encrypted or password-protected PDFs are not supported.")

    try:
        raw_pages = list(reader.pages)
    except (PdfReadError, ValueError, TypeError, KeyError, IndexError) as exc:
        raise InvalidDocumentError("Malformed or corrupted PDF page structure.") from exc

    if not raw_pages:
        raise EmptyDocumentError("The uploaded PDF has no pages.")

    extracted_pages: list[PageText] = []
    for page_number, page in enumerate(raw_pages, start=1):
        try:
            page_text = (page.extract_text() or "").strip()
        except (PdfReadError, ValueError, TypeError, KeyError) as exc:
            raise InvalidDocumentError(
                f"Failed to extract text from PDF page {page_number}."
            ) from exc

        extracted_pages.append(PageText(page_number=page_number, text=page_text))

    if not any(page.text for page in extracted_pages):
        raise EmptyDocumentError("The uploaded PDF contains no extractable text.")

    return extracted_pages


def split_pages_into_chunks(
    pages: list[PageText],
    filename: str,
    chunk_size: int = Config.PDF_CHUNK_SIZE,
    chunk_overlap: int = Config.PDF_CHUNK_OVERLAP,
) -> list[dict[str, Any]]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
    )

    non_empty_pages = [page for page in pages if page.text]
    if not non_empty_pages:
        raise EmptyDocumentError("The uploaded PDF contains no extractable text.")

    texts = [page.text for page in non_empty_pages]
    metadatas = [
        {"filename": filename, "page_number": page.page_number}
        for page in non_empty_pages
    ]

    documents = splitter.create_documents(texts=texts, metadatas=metadatas)

    chunks: list[dict[str, Any]] = []
    for index, doc in enumerate(documents):
        chunks.append(
            {
                "chunk_index": index,
                "content": doc.page_content,
                "metadata": {
                    "filename": filename,
                    "page_number": doc.metadata.get("page_number"),
                    "chunk_index": index,
                },
            }
        )

    return chunks


def process_pdf_document(
    filename: str | None,
    content_type: str | None,
    file_bytes: bytes,
    max_size_bytes: int = Config.MAX_FILE_SIZE_BYTES,
    chunk_size: int = Config.PDF_CHUNK_SIZE,
    chunk_overlap: int = Config.PDF_CHUNK_OVERLAP,
) -> dict[str, Any]:
    sanitized_filename = validate_pdf_upload(
        filename=filename,
        content_type=content_type,
        file_bytes=file_bytes,
        max_size_bytes=max_size_bytes,
    )
    pages = extract_pdf_pages(file_bytes)
    chunks = split_pages_into_chunks(
        pages=pages,
        filename=sanitized_filename,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    return {
        "filename": sanitized_filename,
        "page_count": len(pages),
        "chunk_count": len(chunks),
        "chunks": chunks,
    }
