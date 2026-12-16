"""Shared AI service container and starter corpus bootstrapper."""

from typing import Optional
from sqlalchemy.orm import Session

from backend.app_config import settings
from backend.core.logger import logger
from backend.db import crud
from backend.ml.answer_generator import AdaptiveAnswerGenerator
from backend.ml.concept_graph import ConceptGraphEngine
from backend.ml.document_processor import BUILTIN_STUDY_NOTES, DocumentProcessor
from backend.ml.embedding_engine import HybridVectorStore
from backend.ml.neural_nlp import NeuralNLPEngine
from backend.ml.quiz_and_grader import QuizAndGraderEngine
from backend.ml.quiz_arena import ArenaManager
from backend.ml.study_tools import StudyToolsEngine


class AIServiceContainer:
    """Lazy-initialized singleton container for ML/DL engines."""

    _instance: Optional["AIServiceContainer"] = None

    def __init__(self) -> None:
        self.doc_processor = DocumentProcessor(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
        )
        self.vector_store = HybridVectorStore()
        self.nlp_engine = NeuralNLPEngine()
        self.answer_generator = AdaptiveAnswerGenerator()
        self.quiz_engine = QuizAndGraderEngine(self.vector_store)
        self.concept_graph = ConceptGraphEngine(self.vector_store)
        self.study_tools = StudyToolsEngine(self.vector_store)
        self.arena_manager = ArenaManager.get()

    @classmethod
    def get(cls) -> "AIServiceContainer":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def seed_starter_materials_if_empty(self, db: Session) -> None:
        """Seed built-in ML/DL academic study notes & flashcards on first startup."""
        student = crud.get_or_create_student(db)
        existing_docs = crud.list_documents(db)
        if existing_docs and len(self.vector_store.chunks) > 0:
            return

        logger.info("Seeding built-in study materials into FAISS & SQLite...")
        for filename, spec in BUILTIN_STUDY_NOTES.items():
            analysis = self.doc_processor.process_builtin_note(filename, spec)
            self.vector_store.add_chunks(analysis.chunks, replace_source=filename)
            crud.upsert_document_record(
                db=db,
                filename=analysis.filename,
                file_type=analysis.file_type,
                page_count=analysis.page_count,
                chunk_count=len(analysis.chunks),
                word_count=analysis.word_count,
                readability_score=analysis.readability_score,
                difficulty_label=analysis.difficulty_label,
                topics=analysis.topics,
                keywords=analysis.keywords,
                summary=analysis.summary,
            )

        if not crud.list_flashcards(db, student.id):
            cards = self.quiz_engine.generate_flashcards(limit=8)
            if cards:
                crud.create_flashcards_bulk(db, student.id, cards)
        logger.info("Starter corpus ready (%d chunks indexed).", len(self.vector_store.chunks))
