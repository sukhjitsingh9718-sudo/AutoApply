"""Binary document checks before retaining or parsing an upload."""

from __future__ import annotations

from typing import BinaryIO
from zipfile import BadZipFile, ZipFile

_MAX_DOCX_EXPANDED_SIZE = 64 * 1024 * 1024
_MAX_DOCX_ENTRIES = 2048
_DOCX_REQUIRED_PARTS = {"[Content_Types].xml", "word/document.xml"}


class InvalidDocumentError(ValueError):
    """The document does not match its declared format."""


class DocumentExpansionLimitError(ValueError):
    """The document exceeds the configured expansion policy."""


def validate_binary_document(stream: BinaryIO, suffix: str) -> None:
    """Check binary type and declared expansion, then rewind the stream."""
    try:
        if suffix == ".pdf" and stream.read(5) != b"%PDF-":
            raise InvalidDocumentError("Invalid PDF document")
        if suffix == ".docx":
            with ZipFile(stream) as document:
                members = document.infolist()
                if len(members) > _MAX_DOCX_ENTRIES or sum(
                    member.file_size for member in members
                ) > _MAX_DOCX_EXPANDED_SIZE:
                    raise DocumentExpansionLimitError("DOCX exceeds expansion limit")
                if not _DOCX_REQUIRED_PARTS.issubset(document.namelist()):
                    raise InvalidDocumentError("Invalid DOCX document")
    except (BadZipFile, UnicodeDecodeError) as exc:
        raise InvalidDocumentError("Invalid DOCX document") from exc
    finally:
        stream.seek(0)
