"""Custom exceptions for the basket analytics pipeline."""


class MissingColumnError(ValueError):
    """Raised when a required column is absent from the source file."""

    def __init__(self, missing: list[str]) -> None:
        self.missing = missing
        super().__init__(f"Required columns missing: {missing}")


class InvalidFileError(OSError):
    """Raised when the source file cannot be read or has an unsupported format."""
