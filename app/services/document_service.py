from pathlib import Path

import pymupdf
from docx import Document


def extract_text_from_pdf(file_path: str) -> str:
    """
    Extract text from a PDF document.
    """

    text_parts = []

    with pymupdf.open(file_path) as pdf:

        if pdf.is_encrypted:
            raise ValueError("Encrypted PDFs are not supported.")

        for page_number, page in enumerate(pdf, start=1):

            page_text = page.get_text("text")

            if page_text.strip():
                text_parts.append(
                    f"\n--- Page {page_number} ---\n"
                    f"{page_text}"
                )

    return "\n".join(text_parts).strip()


def extract_text_from_docx(file_path: str) -> str:
    """
    Extract paragraphs and table contents from a DOCX document.
    """

    document = Document(file_path)

    text_parts = []

    # Extract paragraphs
    for paragraph in document.paragraphs:

        if paragraph.text.strip():
            text_parts.append(paragraph.text)

    # Extract tables
    for table in document.tables:

        for row in table.rows:

            row_text = [
                cell.text.strip()
                for cell in row.cells
            ]

            if any(row_text):
                text_parts.append(" | ".join(row_text))

    return "\n".join(text_parts).strip()


def extract_text_from_txt(file_path: str) -> str:
    """
    Extract text from a TXT document.
    """

    return Path(file_path).read_text(
        encoding="utf-8-sig"
    ).strip()


def extract_text_from_file(file_path: str) -> str:
    """
    Identify document format and extract its text.
    """

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(
            f"File not found: {file_path}"
        )

    if not path.is_file():
        raise ValueError("Provided path is not a file.")

    extension = path.suffix.lower()

    if extension == ".pdf":
        text = extract_text_from_pdf(str(path))

    elif extension == ".docx":
        text = extract_text_from_docx(str(path))

    elif extension == ".txt":
        text = extract_text_from_txt(str(path))

    else:
        raise ValueError(
            f"Unsupported file format: {extension}"
        )

    if not text:
        raise ValueError(
            "No readable text was found in the document."
        )

    return text