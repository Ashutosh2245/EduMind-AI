"""Custom exceptions for clear error reporting across API and ML modules."""


class TeachingAssistantError(Exception):
    """Base application exception."""


class DocumentProcessingError(TeachingAssistantError):
    """Raised when reading or parsing an uploaded study document fails."""


class VectorStoreError(TeachingAssistantError):
    """Raised on FAISS indexing or retrieval failures."""


class AudioProcessingError(TeachingAssistantError):
    """Raised on speech-to-text or text-to-speech failures."""


class ModelInferenceError(TeachingAssistantError):
    """Raised when an ML/DL model fails during training or inference."""
