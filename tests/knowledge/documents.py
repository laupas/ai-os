import io
import zipfile


class Documents:
    """Small real documents for tests: a PDF and a Word file built by hand."""

    @staticmethod
    def pdf(pages: list[str]) -> bytes:
        """A PDF with one line of Helvetica text per page."""
        objects: list[bytes] = []
        kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(len(pages)))
        objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
        objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode())
        font = 3 + 2 * len(pages)
        for i, text in enumerate(pages):
            content = 4 + 2 * i
            objects.append(
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                f"/Resources << /Font << /F1 {font} 0 R >> >> /Contents {content} 0 R >>".encode()
            )
            escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode()
            objects.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream))
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
        out = io.BytesIO()
        out.write(b"%PDF-1.4\n")
        offsets = []
        for number, body in enumerate(objects, start=1):
            offsets.append(out.tell())
            out.write(b"%d 0 obj\n%s\nendobj\n" % (number, body))
        xref = out.tell()
        out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
        for offset in offsets:
            out.write(b"%010d 00000 n \n" % offset)
        out.write(
            b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
            % (len(objects) + 1, xref)
        )
        return out.getvalue()

    @staticmethod
    def docx(paragraphs: list[tuple[str | None, str]]) -> bytes:
        """A Word file: (style id or None, text) per paragraph; `Heading1` is a heading."""
        w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        body = "".join(
            "<w:p>"
            + (f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else "")
            + f"<w:r><w:t>{text}</w:t></w:r></w:p>"
            for style, text in paragraphs
        )
        document = (
            f'<?xml version="1.0"?><w:document xmlns:w="{w}"><w:body>{body}</w:body></w:document>'
        )
        styles = (
            f'<?xml version="1.0"?><w:styles xmlns:w="{w}">'
            '<w:style w:styleId="Heading1"><w:name w:val="heading 1"/></w:style>'
            '<w:style w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>'
        )
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as archive:
            archive.writestr("[Content_Types].xml", "<Types/>")
            archive.writestr("word/document.xml", document)
            archive.writestr("word/styles.xml", styles)
        return out.getvalue()
