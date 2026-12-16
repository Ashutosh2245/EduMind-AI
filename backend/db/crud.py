"""CRUD operations for students, documents, chat history, quizzes, and SM-2 flashcards."""

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from sqlalchemy.orm import Session

from backend.db.models import (
    ArenaMatch,
    ChatInteraction,
    DocumentRecord,
    Flashcard,
    QuizAttempt,
    Student,
)


def get_student_by_email(db: Session, email: str) -> Optional[Student]:
    """Lookup student account by normalized lowercase email."""
    return db.query(Student).filter(Student.email == email.strip().lower()).first()


def get_student_by_id(db: Session, student_id: int) -> Optional[Student]:
    """Lookup student account by primary key."""
    return db.query(Student).filter(Student.id == student_id).first()


def create_registered_student(
    db: Session,
    name: str,
    email: str,
    password_hash: str,
    learning_goal: str = "Master Machine Learning, Deep Learning & Core CS",
) -> Student:
    """Create a newly registered student account with hashed password."""
    student = Student(
        name=name.strip(),
        email=email.strip().lower(),
        password_hash=password_hash,
        learning_goal=learning_goal.strip() or "Master Machine Learning, Deep Learning & Core CS",
    )
    db.add(student)
    db.commit()
    db.refresh(student)
    return student


def upsert_google_student(
    db: Session,
    email: str,
    name: str,
    avatar_url: str = "",
) -> tuple[Student, bool]:
    """Find or create a student authenticated via real Google Sign-In."""
    normalized = email.strip().lower()
    student = db.query(Student).filter(Student.email == normalized).first()
    created = False
    if student is None:
        student = Student(
            name=name.strip() or normalized.split("@")[0],
            email=normalized,
            auth_provider="google",
            avatar_url=avatar_url,
        )
        db.add(student)
        created = True
    else:
        if name and not student.name:
            student.name = name.strip()
        if avatar_url:
            student.avatar_url = avatar_url
        if student.auth_provider == "local" and not student.password_hash:
            student.auth_provider = "google"
    db.commit()
    db.refresh(student)
    return student, created


def get_or_create_student(
    db: Session,
    email: str = "student@edu.ai",
    name: str = "Demo Student",
    learning_goal: str = "Master Machine Learning, Deep Learning & Core CS",
) -> Student:
    """Return existing demo/default student by email or create one."""
    student = db.query(Student).filter(Student.email == email).first()
    if student is None:
        student = Student(name=name, email=email, learning_goal=learning_goal)
        db.add(student)
        db.commit()
        db.refresh(student)
    return student


def update_student_profile(
    db: Session,
    student: Student,
    name: Optional[str] = None,
    learning_goal: Optional[str] = None,
    preferred_mode: Optional[str] = None,
    add_xp: int = 0,
) -> Student:
    """Update student preferences or award XP."""
    if name:
        student.name = name
    if learning_goal:
        student.learning_goal = learning_goal
    if preferred_mode:
        student.preferred_mode = preferred_mode
    if add_xp:
        student.xp_points += add_xp
    db.commit()
    db.refresh(student)
    return student


def upsert_document_record(
    db: Session,
    filename: str,
    file_type: str,
    page_count: int,
    chunk_count: int,
    word_count: int,
    readability_score: float,
    difficulty_label: str,
    topics: list[str],
    keywords: list[str],
    summary: str,
) -> DocumentRecord:
    """Insert or update an ingested document metadata record."""
    doc = db.query(DocumentRecord).filter(DocumentRecord.filename == filename).first()
    if doc is None:
        doc = DocumentRecord(filename=filename, file_type=file_type)
        db.add(doc)
    doc.file_type = file_type
    doc.page_count = page_count
    doc.chunk_count = chunk_count
    doc.word_count = word_count
    doc.readability_score = readability_score
    doc.difficulty_label = difficulty_label
    doc.topics_json = json.dumps(topics)
    doc.keywords_json = json.dumps(keywords)
    doc.summary = summary
    db.commit()
    db.refresh(doc)
    return doc


def list_documents(db: Session) -> list[DocumentRecord]:
    """Return all indexed document records newest first."""
    return db.query(DocumentRecord).order_by(DocumentRecord.uploaded_at.desc()).all()


def delete_document_record(db: Session, filename: str) -> bool:
    """Delete a document record by filename."""
    doc = db.query(DocumentRecord).filter(DocumentRecord.filename == filename).first()
    if not doc:
        return False
    db.delete(doc)
    db.commit()
    return True


def log_chat_interaction(
    db: Session,
    student_id: int,
    session_id: str,
    role: str,
    content: str,
    intent: str = "general",
    bloom_level: str = "Understand",
    topic: str = "General",
    confidence: float = 0.0,
    teaching_mode: str = "exam_ready",
    sources: Optional[list[dict[str, Any]]] = None,
) -> ChatInteraction:
    """Persist a chat message and its NLP metadata."""
    entry = ChatInteraction(
        student_id=student_id,
        session_id=session_id,
        role=role,
        content=content,
        intent=intent,
        bloom_level=bloom_level,
        topic=topic,
        confidence=confidence,
        teaching_mode=teaching_mode,
        sources_json=json.dumps(sources or []),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def get_recent_chats(
    db: Session, student_id: int, session_id: Optional[str] = None, limit: int = 30
) -> list[ChatInteraction]:
    """Fetch recent chat messages ordered oldest-to-newest."""
    query = db.query(ChatInteraction).filter(ChatInteraction.student_id == student_id)
    if session_id:
        query = query.filter(ChatInteraction.session_id == session_id)
    rows = query.order_by(ChatInteraction.id.desc()).limit(limit).all()
    return list(reversed(rows))


def save_quiz_attempt(
    db: Session,
    student_id: int,
    topic: str,
    difficulty: str,
    question_type: str,
    score: float,
    max_score: float,
    weak_concepts: Optional[list[str]] = None,
    time_spent_sec: int = 60,
) -> QuizAttempt:
    """Record a graded quiz attempt."""
    accuracy = round((score / max_score) * 100.0, 2) if max_score > 0 else 0.0
    attempt = QuizAttempt(
        student_id=student_id,
        topic=topic,
        difficulty=difficulty,
        question_type=question_type,
        score=score,
        max_score=max_score,
        accuracy=accuracy,
        weak_concepts_json=json.dumps(weak_concepts or []),
        time_spent_sec=time_spent_sec,
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return attempt


def get_quiz_history(db: Session, student_id: int, limit: int = 50) -> list[QuizAttempt]:
    """Fetch student quiz history newest first."""
    return (
        db.query(QuizAttempt)
        .filter(QuizAttempt.student_id == student_id)
        .order_by(QuizAttempt.created_at.desc())
        .limit(limit)
        .all()
    )


def create_flashcards_bulk(
    db: Session,
    student_id: int,
    cards: list[dict[str, str]],
) -> list[Flashcard]:
    """Persist auto-generated flashcards avoiding exact duplicate fronts."""
    existing_fronts = {
        fc.front.strip().lower()
        for fc in db.query(Flashcard).filter(Flashcard.student_id == student_id).all()
    }
    created: list[Flashcard] = []
    for item in cards:
        front_clean = item["front"].strip()
        if front_clean.lower() in existing_fronts:
            continue
        fc = Flashcard(
            student_id=student_id,
            topic=item.get("topic", "General"),
            front=front_clean,
            back=item["back"].strip(),
            source_doc=item.get("source_doc", "Study Material"),
        )
        db.add(fc)
        created.append(fc)
        existing_fronts.add(front_clean.lower())
    db.commit()
    for fc in created:
        db.refresh(fc)
    return created


def list_flashcards(db: Session, student_id: int, due_only: bool = False) -> list[Flashcard]:
    """List student flashcards, optionally filtered to those due for SM-2 review."""
    query = db.query(Flashcard).filter(Flashcard.student_id == student_id)
    if due_only:
        query = query.filter(Flashcard.next_review_at <= datetime.now(timezone.utc))
    return query.order_by(Flashcard.next_review_at.asc()).all()


def review_flashcard_sm2(db: Session, card_id: int, quality: int) -> Optional[Flashcard]:
    """
    Update a flashcard schedule using the SuperMemo SM-2 spaced repetition algorithm.
    quality: 0 (complete blackout) to 5 (perfect recall).
    """
    card = db.query(Flashcard).filter(Flashcard.id == card_id).first()
    if not card:
        return None
    q = max(0, min(5, int(quality)))
    if q < 3:
        card.repetitions = 0
        card.interval_days = 1
    else:
        if card.repetitions == 0:
            card.interval_days = 1
        elif card.repetitions == 1:
            card.interval_days = 6
        else:
            card.interval_days = max(1, round(card.interval_days * card.ease_factor))
        card.repetitions += 1

    ef = card.ease_factor + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
    card.ease_factor = round(max(1.3, ef), 3)
    card.last_quality = q
    card.next_review_at = datetime.now(timezone.utc) + timedelta(days=card.interval_days)
    db.commit()
    db.refresh(card)
    return card


def save_arena_match(
    db: Session,
    room_code: str,
    title: str,
    topic: str,
    difficulty: str,
    participants_count: int,
    winner_name: str,
    winner_score: int,
    class_accuracy: float,
    leaderboard: list[dict[str, Any]],
) -> ArenaMatch:
    """Persist a completed multiplayer Quiz Arena match."""
    match = ArenaMatch(
        room_code=room_code,
        title=title,
        topic=topic,
        difficulty=difficulty,
        participants_count=participants_count,
        winner_name=winner_name,
        winner_score=winner_score,
        class_accuracy=class_accuracy,
        leaderboard_json=json.dumps(leaderboard),
    )
    db.add(match)
    db.commit()
    db.refresh(match)
    return match


def list_arena_matches(db: Session, limit: int = 15) -> list[ArenaMatch]:
    """Return recent completed Arena matches newest first."""
    return db.query(ArenaMatch).order_by(ArenaMatch.created_at.desc()).limit(limit).all()
