from aios.conversations.document_error import DocumentError


class SpreadsheetError(DocumentError):
    """A workbook that cannot be opened, or one that cannot be written."""
