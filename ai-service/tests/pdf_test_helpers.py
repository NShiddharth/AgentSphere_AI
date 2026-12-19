def _escape_pdf_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_pdf_bytes(pages_lines: list[list[str]]) -> bytes:
    """Build a minimal valid multi-page PDF 1.4 document in memory."""
    if not pages_lines:
        pages_lines = [[]]

    objects: list[bytes] = []

    # 1: Catalog, 2: Pages, 3: Helvetica Font
    page_ids: list[int] = []
    next_id = 4
    page_entries: list[tuple[int, int, bytes]] = []

    for lines in pages_lines:
        page_id = next_id
        content_id = next_id + 1
        next_id += 2
        page_ids.append(page_id)

        stream_commands = ["BT", "/F1 12 Tf", "72 720 Td"]
        for line_idx, line in enumerate(lines):
            if line_idx > 0:
                stream_commands.append("0 -16 Td")
            stream_commands.append(f"({_escape_pdf_text(line)}) Tj")
        stream_commands.append("ET")
        stream_bytes = "\n".join(stream_commands).encode("latin-1")
        page_entries.append((page_id, content_id, stream_bytes))

    kids_ref = " ".join(f"{pid} 0 R" for pid in page_ids)

    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(
        f"2 0 obj\n<< /Type /Pages /Kids [{kids_ref}] /Count {len(page_ids)} >>\nendobj\n".encode(
            "latin-1"
        )
    )
    objects.append(
        b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
    )

    for page_id, content_id, stream_bytes in page_entries:
        page_obj = (
            f"{page_id} 0 obj\n"
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>\n"
            f"endobj\n"
        ).encode("latin-1")
        content_obj = (
            f"{content_id} 0 obj\n"
            f"<< /Length {len(stream_bytes)} >>\n"
            f"stream\n".encode("latin-1")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        )
        objects.append(page_obj)
        objects.append(content_obj)

    header = b"%PDF-1.4\n"
    body = bytearray(header)
    offsets = [0]

    for obj in objects:
        offsets.append(len(body))
        body.extend(obj)

    xref_offset = len(body)
    xref_lines = [f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("latin-1")]
    for offset in offsets[1:]:
        xref_lines.append(f"{offset:010d} 00000 n \n".encode("latin-1"))

    trailer = (
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode("latin-1")

    return bytes(body) + b"".join(xref_lines) + trailer
