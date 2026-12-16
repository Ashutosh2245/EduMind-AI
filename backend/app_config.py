"""Centralized configuration for the AI Virtual Teaching Assistant backend."""

from pathlib import Path
from typing import Optional
import torch
from pydantic import ConfigDict
from pydantic_settings import BaseSettings

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
STORAGE_DIR = BACKEND_DIR / "storage"


class Settings(BaseSettings):
    """Application settings loaded from environment variables or defaults."""

    model_config = ConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "AI Virtual Teaching Assistant"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = True
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Optional external LLM key (local PyTorch/Transformer RAG works offline/standalone)
    GROQ_API_KEY: Optional[str] = None
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    HF_TOKEN: Optional[str] = None
    JWT_SECRET_KEY: str = "edumind-dev-secret-change-in-production"
    JWT_EXPIRES_HOURS: int = 72
    GOOGLE_CLIENT_ID: Optional[str] = None

    # Deep Learning / NLP Models
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    QA_MODEL: str = "deepset/roberta-base-squad2"
    WHISPER_MODEL: str = "tiny"
    ENABLE_REMOTE_HF_MODELS: bool = True

    # Storage paths
    STORAGE_DIR: Path = STORAGE_DIR
    UPLOAD_DIR: Path = STORAGE_DIR / "uploads"
    INDEX_DIR: Path = STORAGE_DIR / "faiss_index"
    MODEL_ARTIFACTS_DIR: Path = STORAGE_DIR / "models"
    AUDIO_DIR: Path = STORAGE_DIR / "audio"
    DATABASE_URL: str = f"sqlite:///{(STORAGE_DIR / 'teaching_assistant.db').as_posix()}"

    # RAG & Chunking
    CHUNK_SIZE: int = 180
    CHUNK_OVERLAP: int = 35
    TOP_K_RETRIEVAL: int = 5
    SIMILARITY_THRESHOLD: float = 0.20

    @property
    def device(self) -> str:
        """Auto-detect CUDA GPU vs CPU for PyTorch models."""
        return "cuda" if torch.cuda.is_available() else "cpu"

    def ensure_directories(self) -> None:
        """Create required runtime storage directories."""
        for folder in (
            self.STORAGE_DIR,
            self.UPLOAD_DIR,
            self.INDEX_DIR,
            self.MODEL_ARTIFACTS_DIR,
            self.AUDIO_DIR,
        ):
            folder.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_directories()
