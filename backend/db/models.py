"""SQLAlchemy ORM models for students, documents, chats, quizzes, and flashcards."""

from datetime import datetime, timezone
from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.database import Base


def utcnow() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Student(Base):
    """Student profile and gamified learning metadata."""

    __tablename__ = "students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(180), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), default="")
    auth_provider: Mapped[str] = mapped_column(String(32), default="local")
    avatar_url: Mapped[str] = mapped_column(String(500), default="")
    role: Mapped[str] = mapped_column(String(32), default="student")
    learning_goal: Mapped[str] = mapped_column(String(255), default="Master AI & Core CS")
    preferred_mode: Mapped[str] = mapped_column(String(50), default="exam_ready")
    xp_points: Mapped[int] = mapped_column(Integer, default=120)
    streak_days: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    chats: Mapped[list["ChatInteraction"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    quiz_attempts: Mapped[list["QuizAttempt"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    flashcards: Mapped[list["Flashcard"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )


class DocumentRecord(Base):
    """Metadata and NLP readability analytics for ingested study materials."""

    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    file_type: Mapped[str] = mapped_column(String(32), nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, default=1)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    word_count: Mapped[int] = mapped_column(Integer, default=0)
    readability_score: Mapped[float] = mapped_column(Float, default=60.0)
    difficulty_label: Mapped[str] = mapped_column(String(50), default="Intermediate")
    topics_json: Mapped[str] = mapped_column(Text, default="[]")
    keywords_json: Mapped[str] = mapped_column(Text, default="[]")
    summary: Mapped[str] = mapped_column(Text, default="")
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ChatInteraction(Base):
    """Persisted multi-turn chat message with ML intent/Bloom classifications."""

    __tablename__ = "chat_interactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    session_id: Mapped[str] = mapped_column(String(100), index=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # 'user' or 'assistant'
    content: Mapped[str] = mapped_column(Text, nullable=False)
    intent: Mapped[str] = mapped_column(String(64), default="general")
    bloom_level: Mapped[str] = mapped_column(String(32), default="Understand")
    topic: Mapped[str] = mapped_column(String(120), default="General")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    teaching_mode: Mapped[str] = mapped_column(String(40), default="exam_ready")
    sources_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    student: Mapped["Student"] = relationship(back_populates="chats")


class QuizAttempt(Base):
    """Evaluated MCQ or subjective quiz session stored for ML analytics."""

    __tablename__ = "quiz_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    topic: Mapped[str] = mapped_column(String(120), index=True)
    difficulty: Mapped[str] = mapped_column(String(32), default="medium")
    question_type: Mapped[str] = mapped_column(String(32), default="mcq")
    score: Mapped[float] = mapped_column(Float, nullable=False)
    max_score: Mapped[float] = mapped_column(Float, nullable=False)
    accuracy: Mapped[float] = mapped_column(Float, nullable=False)
    weak_concepts_json: Mapped[str] = mapped_column(Text, default="[]")
    time_spent_sec: Mapped[int] = mapped_column(Integer, default=60)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    student: Mapped["Student"] = relationship(back_populates="quiz_attempts")


class Flashcard(Base):
    """Spaced-repetition (SM-2) study card auto-generated from uploaded materials."""

    __tablename__ = "flashcards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    topic: Mapped[str] = mapped_column(String(120), index=True)
    front: Mapped[str] = mapped_column(Text, nullable=False)
    back: Mapped[str] = mapped_column(Text, nullable=False)
    source_doc: Mapped[str] = mapped_column(String(255), default="Built-in Notes")
    ease_factor: Mapped[float] = mapped_column(Float, default=2.5)
    interval_days: Mapped[int] = mapped_column(Integer, default=1)
    repetitions: Mapped[int] = mapped_column(Integer, default=0)
    last_quality: Mapped[int] = mapped_column(Integer, default=0)
    next_review_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    student: Mapped["Student"] = relationship(back_populates="flashcards")


class ArenaMatch(Base):
    """Completed multiplayer Quiz Arena match summary for Hall of Fame & analytics."""

    __tablename__ = "arena_matches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    room_code: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    topic: Mapped[str] = mapped_column(String(120), default="All")
    difficulty: Mapped[str] = mapped_column(String(32), default="medium")
    participants_count: Mapped[int] = mapped_column(Integer, default=1)
    winner_name: Mapped[str] = mapped_column(String(120), default="")
    winner_score: Mapped[int] = mapped_column(Integer, default=0)
    class_accuracy: Mapped[float] = mapped_column(Float, default=0.0)
    leaderboard_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
