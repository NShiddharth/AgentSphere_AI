import unittest

from app.config import Config
from app.services.document_service import (
    DocumentTooLargeError,
    EmptyDocumentError,
    InvalidDocumentError,
    PageText,
    UnsupportedMediaTypeError,
    process_pdf_document,
    split_pages_into_chunks,
)
from tests.pdf_test_helpers import build_pdf_bytes


class DocumentServiceTests(unittest.TestCase):
    def test_process_valid_multipage_pdf_preserves_page_metadata(self):
        pdf_bytes = build_pdf_bytes([
            ["Page one introduces AgentSphere AI architecture."],
            ["Page two describes LangGraph multi-agent orchestration."],
        ])

        result = process_pdf_document(
            filename="../unsafe/Architecture Overview.pdf",
            content_type="application/pdf",
            file_bytes=pdf_bytes,
        )

        self.assertEqual(result["filename"], "unsafe_Architecture_Overview.pdf")
        self.assertEqual(result["page_count"], 2)
        self.assertEqual(result["chunk_count"], 2)
        self.assertEqual(len(result["chunks"]), 2)

        first_chunk = result["chunks"][0]
        second_chunk = result["chunks"][1]

        self.assertEqual(first_chunk["chunk_index"], 0)
        self.assertIn("AgentSphere AI", first_chunk["content"])
        self.assertEqual(
            first_chunk["metadata"],
            {
                "filename": "unsafe_Architecture_Overview.pdf",
                "page_number": 1,
                "chunk_index": 0,
            },
        )

        self.assertEqual(second_chunk["chunk_index"], 1)
        self.assertIn("LangGraph", second_chunk["content"])
        self.assertEqual(
            second_chunk["metadata"],
            {
                "filename": "unsafe_Architecture_Overview.pdf",
                "page_number": 2,
                "chunk_index": 1,
            },
        )

    def test_chunking_uses_configured_size_and_overlap(self):
        long_text = " ".join(f"word{i:04d}" for i in range(300))
        pages = [PageText(page_number=1, text=long_text)]

        chunks = split_pages_into_chunks(
            pages=pages,
            filename="long.pdf",
            chunk_size=Config.PDF_CHUNK_SIZE,
            chunk_overlap=Config.PDF_CHUNK_OVERLAP,
        )

        self.assertGreater(len(chunks), 1)
        for index, chunk in enumerate(chunks):
            self.assertLessEqual(len(chunk["content"]), Config.PDF_CHUNK_SIZE)
            self.assertEqual(chunk["chunk_index"], index)
            self.assertEqual(chunk["metadata"]["page_number"], 1)
            self.assertEqual(chunk["metadata"]["chunk_index"], index)

        # Verify overlap between consecutive chunks
        tail_of_first = chunks[0]["content"][-120:]
        self.assertIn(tail_of_first, chunks[1]["content"])

    def test_rejects_empty_text_pdf(self):
        empty_pdf = build_pdf_bytes([[], ["   "]])

        with self.assertRaises(EmptyDocumentError) as ctx:
            process_pdf_document(
                filename="empty.pdf",
                content_type="application/pdf",
                file_bytes=empty_pdf,
            )

        self.assertEqual(ctx.exception.status_code, 422)

    def test_rejects_non_pdf_extension_and_mime_type(self):
        pdf_bytes = build_pdf_bytes([["Valid PDF bytes"]])

        with self.assertRaises(UnsupportedMediaTypeError):
            process_pdf_document(
                filename="notes.txt",
                content_type="text/plain",
                file_bytes=pdf_bytes,
            )

        with self.assertRaises(UnsupportedMediaTypeError):
            process_pdf_document(
                filename="disguised.pdf",
                content_type="text/plain",
                file_bytes=pdf_bytes,
            )

    def test_rejects_fake_pdf_signature_and_malformed_pdf(self):
        with self.assertRaises(InvalidDocumentError) as fake_ctx:
            process_pdf_document(
                filename="fake.pdf",
                content_type="application/pdf",
                file_bytes=b"This is plain text disguised as PDF",
            )
        self.assertEqual(fake_ctx.exception.status_code, 400)

        with self.assertRaises(InvalidDocumentError) as malformed_ctx:
            process_pdf_document(
                filename="corrupt.pdf",
                content_type="application/pdf",
                file_bytes=b"%PDF-1.4\n1 0 obj\n<< /broken",
            )
        self.assertEqual(malformed_ctx.exception.status_code, 400)

    def test_rejects_oversized_file(self):
        oversized_bytes = b"%PDF-1.4\n" + (b"0" * (Config.MAX_FILE_SIZE_BYTES + 1))

        with self.assertRaises(DocumentTooLargeError) as ctx:
            process_pdf_document(
                filename="huge.pdf",
                content_type="application/pdf",
                file_bytes=oversized_bytes,
            )

        self.assertEqual(ctx.exception.status_code, 413)


if __name__ == "__main__":
    unittest.main()
