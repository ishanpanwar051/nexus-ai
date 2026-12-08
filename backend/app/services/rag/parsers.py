import csv
import io
import re
from typing import Dict, Tuple
from bs4 import BeautifulSoup
import pypdf
import docx

from app.core.exceptions import NexusException


class DocumentParser:
    @staticmethod
    def clean_text(text: str) -> str:
        """Normalize whitespace, remove non-printable characters and control codes."""
        if not text:
            return ""
        # Remove null bytes and non-printable control characters
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
        # Normalize carriage returns and tabs
        text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
        # Collapse multiple blank lines into maximum two newlines
        text = re.sub(r"\n{3,}", "\n\n", text)
        # Collapse multiple inline spaces
        text = re.sub(r" {2,}", " ", text)
        return text.strip()

    @classmethod
    def parse(cls, content_bytes: bytes, file_type: str) -> str:
        """Parse raw document bytes into normalized UTF-8 text."""
        file_type = file_type.lower().strip().lstrip(".")
        
        if file_type == "txt" or file_type == "md":
            try:
                raw_text = content_bytes.decode("utf-8")
            except UnicodeDecodeError:
                raw_text = content_bytes.decode("latin-1", errors="replace")
            return cls.clean_text(raw_text)

        elif file_type == "pdf":
            try:
                reader = pypdf.PdfReader(io.BytesIO(content_bytes))
                pages = []
                for page_num, page in enumerate(reader.pages):
                    page_text = page.extract_text() or ""
                    if page_text.strip():
                        pages.append(f"[Page {page_num + 1}]\n{page_text}")
                return cls.clean_text("\n\n".join(pages))
            except Exception as e:
                raise NexusException(
                    status_code=400,
                    detail=f"Failed to parse PDF document: {str(e)}",
                    error_code="PDF_PARSING_FAILED",
                )

        elif file_type == "docx":
            try:
                doc = docx.Document(io.BytesIO(content_bytes))
                paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
                # Also extract table text
                for table in doc.tables:
                    for row in table.rows:
                        row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                        if row_text:
                            paragraphs.append(row_text)
                return cls.clean_text("\n\n".join(paragraphs))
            except Exception as e:
                raise NexusException(
                    status_code=400,
                    detail=f"Failed to parse DOCX document: {str(e)}",
                    error_code="DOCX_PARSING_FAILED",
                )

        elif file_type == "html":
            try:
                soup = BeautifulSoup(content_bytes, "html.parser")
                # Remove script and style elements
                for element in soup(["script", "style", "nav", "footer", "header"]):
                    element.decompose()
                text = soup.get_text(separator="\n\n")
                return cls.clean_text(text)
            except Exception as e:
                raise NexusException(
                    status_code=400,
                    detail=f"Failed to parse HTML document: {str(e)}",
                    error_code="HTML_PARSING_FAILED",
                )

        elif file_type == "csv":
            try:
                text_stream = io.StringIO(content_bytes.decode("utf-8", errors="replace"))
                reader = csv.reader(text_stream)
                rows = list(reader)
                if not rows:
                    return ""
                header = rows[0]
                records = []
                for row_idx, row in enumerate(rows[1:]):
                    record_parts = [
                        f"{header[i]}: {val.strip()}"
                        for i, val in enumerate(row)
                        if i < len(header) and val.strip()
                    ]
                    if record_parts:
                        records.append(f"[Row {row_idx + 1}] " + ", ".join(record_parts))
                return cls.clean_text("\n\n".join(records))
            except Exception as e:
                raise NexusException(
                    status_code=400,
                    detail=f"Failed to parse CSV document: {str(e)}",
                    error_code="CSV_PARSING_FAILED",
                )

        else:
            raise NexusException(
                status_code=400,
                detail=f"Unsupported document file type: '{file_type}'. Supported types: PDF, DOCX, TXT, MD, CSV, HTML.",
                error_code="UNSUPPORTED_FILE_TYPE",
            )
