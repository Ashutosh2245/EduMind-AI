"""FastAPI main application entrypoint with lifespan initialization and full ML/DL API routes."""

from contextlib import asynccontextmanager
import json
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from backend.app_config import settings
from backend.core.auth import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_google_access_token,
    verify_google_id_token,
    verify_password,
)
from backend.core.exceptions import AudioProcessingError, DocumentProcessingError
from backend.core.logger import logger
from backend.db import crud
from backend.db.database import SessionLocal, get_db, init_db
from backend.db.models import Student
from backend.ml.personalization_ml import PersonalizationMLEngine
from backend.ml.speech_service import SpeechService
from backend.api.schemas import (
    ArenaActionRequest,
    ArenaAnswerRequest,
    ArenaCreateRequest,
    ArenaJoinRequest,
    AuthConfigResponse,
    AuthResponse,
    ChatRequest,
    ChatResponse,
    DraftEvaluateRequest,
    FlashcardGenerateRequest,
    FlashcardReviewRequest,
    GoogleLoginRequest,
    HealthResponse,
    LoginRequest,
    MCQSubmitRequest,
    QuizGenerateRequest,
    RegisterRequest,
    StudentPublic,
    StudentUpdateRequest,
    SubjectiveGradeRequest,
    TTSRequest,
)
from backend.api.service_registry import AIServiceContainer


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite schema, ML/DL models, and built-in starter study corpus."""
    init_db()
    services = AIServiceContainer.get()
    db = SessionLocal()
    try:
        services.seed_starter_materials_if_empty(db)
    finally:
        db.close()
    logger.info("%s v%s ready on %s.", settings.APP_NAME, settings.APP_VERSION, settings.device)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Deep Learning & RAG powered Virtual Teaching Assistant API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _serialize_student(s: Student) -> StudentPublic:
    return StudentPublic(
        id=s.id,
        name=s.name,
        email=s.email,
        learning_goal=s.learning_goal,
        preferred_mode=s.preferred_mode,
        xp_points=s.xp_points,
        streak_days=s.streak_days,
        role=s.role,
        auth_provider=s.auth_provider or "local",
        avatar_url=s.avatar_url or "",
    )


def get_active_student(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Student:
    """Resolve authenticated Bearer JWT student, or fallback to demo profile when unauthenticated."""
    if authorization:
        if not authorization.lower().startswith("bearer "):
            raise HTTPException(status_code=401, detail="Invalid authorization header format.")
        token = authorization.split(" ", 1)[1].strip()
        payload = decode_access_token(token)
        if not payload or not payload.get("sub"):
            raise HTTPException(status_code=401, detail="Session expired or invalid token. Please log in again.")
        student = crud.get_student_by_id(db, int(payload["sub"]))
        if not student:
            raise HTTPException(status_code=401, detail="Account no longer exists.")
        return student
    return crud.get_or_create_student(db)


def require_authenticated_student(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Student:
    """Require a valid Bearer JWT token for strict account endpoints."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Authentication required.")
    return get_active_student(authorization=authorization, db=db)


@app.post("/api/auth/register", response_model=AuthResponse)
def register_student(payload: RegisterRequest, db: Session = Depends(get_db)):
    services = AIServiceContainer.get()
    normalized_email = payload.email.strip().lower()
    if "@" not in normalized_email or "." not in normalized_email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    if crud.get_student_by_email(db, normalized_email):
        raise HTTPException(status_code=409, detail="An account with this email already exists. Please sign in.")

    student = crud.create_registered_student(
        db=db,
        name=payload.name,
        email=normalized_email,
        password_hash=hash_password(payload.password),
        learning_goal=payload.learning_goal,
    )
    starter_cards = services.quiz_engine.generate_flashcards(limit=6)
    if starter_cards:
        crud.create_flashcards_bulk(db, student.id, starter_cards)

    token = create_access_token(student.id, student.email)
    logger.info("Registered new student account: %s (%s)", student.name, student.email)
    return AuthResponse(access_token=token, student=_serialize_student(student))


@app.post("/api/auth/login", response_model=AuthResponse)
def login_student(payload: LoginRequest, db: Session = Depends(get_db)):
    student = crud.get_student_by_email(db, payload.email)
    if not student or not student.password_hash or not verify_password(payload.password, student.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_access_token(student.id, student.email)
    return AuthResponse(access_token=token, student=_serialize_student(student))


@app.get("/api/auth/config", response_model=AuthConfigResponse)
def get_auth_config():
    return AuthConfigResponse(
        google_enabled=bool(settings.GOOGLE_CLIENT_ID),
        google_client_id=settings.GOOGLE_CLIENT_ID,
    )


@app.post("/api/auth/google", response_model=AuthResponse)
def login_with_google(payload: GoogleLoginRequest, db: Session = Depends(get_db)):
    services = AIServiceContainer.get()
    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(
            status_code=503,
            detail="Google Sign-In is not configured yet. Set GOOGLE_CLIENT_ID on the backend.",
        )
    if not payload.credential and not payload.access_token:
        raise HTTPException(status_code=400, detail="Missing Google credential or access token.")
    try:
        if payload.credential:
            claims = verify_google_id_token(payload.credential, settings.GOOGLE_CLIENT_ID)
        else:
            claims = verify_google_access_token(payload.access_token or "", settings.GOOGLE_CLIENT_ID)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    student, created = crud.upsert_google_student(
        db=db,
        email=claims["email"],
        name=claims.get("name", ""),
        avatar_url=claims.get("picture", ""),
    )
    if created:
        starter_cards = services.quiz_engine.generate_flashcards(limit=6)
        if starter_cards:
            crud.create_flashcards_bulk(db, student.id, starter_cards)

    token = create_access_token(student.id, student.email)
    logger.info("Authenticated Google user: %s (%s)", student.name, student.email)
    return AuthResponse(access_token=token, student=_serialize_student(student))


@app.get("/api/auth/me", response_model=StudentPublic)
def get_current_user_profile(student: Student = Depends(require_authenticated_student)):
    return _serialize_student(student)


@app.get("/api/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)):
    services = AIServiceContainer.get()
    docs = crud.list_documents(db)
    return HealthResponse(
        status="healthy",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        device=settings.device,
        indexed_chunks=len(services.vector_store.chunks),
        documents_count=len(docs),
        embedding_backend=services.vector_store.embedder.backend_mode,
        nlp_model_metrics=services.nlp_engine.train_metrics,
    )


@app.post("/api/chat", response_model=ChatResponse)
def chat_with_tutor(
    payload: ChatRequest,
    student: Student = Depends(get_active_student),
    db: Session = Depends(get_db),
):
    services = AIServiceContainer.get()

    recent_db_msgs = crud.get_recent_chats(db, student.id, session_id=payload.session_id, limit=8)
    history = [{"role": m.role, "content": m.content} for m in recent_db_msgs]

    docs = crud.list_documents(db)
    available_topics: list[str] = []
    for d in docs:
        try:
            available_topics.extend(json.loads(d.topics_json or "[]"))
        except json.JSONDecodeError:
            pass

    nlp_result = services.nlp_engine.classify(
        query=payload.question,
        history=history,
        available_topics=available_topics,
    )

    retrieved = services.vector_store.hybrid_search(
        query=nlp_result.resolved_query,
        top_k=payload.top_k,
        source_filter=payload.source_filter if payload.source_filter and payload.source_filter != "All" else None,
    )
    filtered = [c for c in retrieved if c["score"] >= settings.SIMILARITY_THRESHOLD]
    if not filtered and retrieved:
        filtered = retrieved[:2]

    enriched_sources = services.nlp_engine.highlight_best_evidence(payload.question, filtered)
    answer_text, grounded_conf, backend_used = services.answer_generator.generate(
        query=payload.question,
        chunks=enriched_sources,
        nlp_info=nlp_result,
        teaching_mode=payload.teaching_mode,
        language=payload.language,
        history=history,
    )

    crud.log_chat_interaction(
        db=db,
        student_id=student.id,
        session_id=payload.session_id,
        role="user",
        content=payload.question,
        intent=nlp_result.intent,
        bloom_level=nlp_result.bloom_level,
        topic=nlp_result.topic,
        confidence=nlp_result.intent_confidence,
        teaching_mode=payload.teaching_mode,
    )
    crud.log_chat_interaction(
        db=db,
        student_id=student.id,
        session_id=payload.session_id,
        role="assistant",
        content=answer_text,
        intent=nlp_result.intent,
        bloom_level=nlp_result.bloom_level,
        topic=nlp_result.topic,
        confidence=grounded_conf,
        teaching_mode=payload.teaching_mode,
        sources=enriched_sources,
    )

    xp_awarded = 10
    crud.update_student_profile(db, student, add_xp=xp_awarded)

    return ChatResponse(
        answer=answer_text,
        intent=nlp_result.intent,
        intent_confidence=nlp_result.intent_confidence,
        bloom_level=nlp_result.bloom_level,
        bloom_confidence=nlp_result.bloom_confidence,
        topic=nlp_result.topic,
        topic_confidence=nlp_result.topic_confidence,
        resolved_query=nlp_result.resolved_query,
        grounded_confidence=grounded_conf,
        generator_backend=backend_used,
        teaching_mode=payload.teaching_mode,
        language=payload.language,
        sources=enriched_sources,
        xp_awarded=xp_awarded,
    )


@app.get("/api/chat/history")
def get_chat_history(
    session_id: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    student: Student = Depends(get_active_student),
    db: Session = Depends(get_db),
):
    rows = crud.get_recent_chats(db, student.id, session_id=session_id, limit=limit)
    return {
        "messages": [
            {
                "id": r.id,
                "role": r.role,
                "content": r.content,
                "intent": r.intent,
                "bloom_level": r.bloom_level,
                "topic": r.topic,
                "confidence": r.confidence,
                "teaching_mode": r.teaching_mode,
                "sources": json.loads(r.sources_json or "[]"),
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@app.get("/api/documents")
def list_indexed_documents(db: Session = Depends(get_db)):
    docs = crud.list_documents(db)
    return {
        "documents": [
            {
                "id": d.id,
                "filename": d.filename,
                "file_type": d.file_type,
                "page_count": d.page_count,
                "chunk_count": d.chunk_count,
                "word_count": d.word_count,
                "readability_score": d.readability_score,
                "difficulty_label": d.difficulty_label,
                "topics": json.loads(d.topics_json or "[]"),
                "keywords": json.loads(d.keywords_json or "[]"),
                "summary": d.summary,
                "uploaded_at": d.uploaded_at.isoformat(),
            }
            for d in docs
        ]
    }


@app.post("/api/documents/upload")
async def upload_study_document(
    file: UploadFile = File(...),
    student: Student = Depends(get_active_student),
    db: Session = Depends(get_db),
):
    services = AIServiceContainer.get()
    if not file.filename:
        raise HTTPException(status_code=400, detail="Uploaded file must have a valid filename.")

    safe_name = Path(file.filename).name
    dest = settings.UPLOAD_DIR / safe_name
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    dest.write_bytes(content)

    try:
        analysis = services.doc_processor.process_file(dest)
    except DocumentProcessingError as exc:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    indexed_count = services.vector_store.add_chunks(analysis.chunks, replace_source=analysis.filename)
    record = crud.upsert_document_record(
        db=db,
        filename=analysis.filename,
        file_type=analysis.file_type,
        page_count=analysis.page_count,
        chunk_count=indexed_count,
        word_count=analysis.word_count,
        readability_score=analysis.readability_score,
        difficulty_label=analysis.difficulty_label,
        topics=analysis.topics,
        keywords=analysis.keywords,
        summary=analysis.summary,
    )

    generated_cards = services.quiz_engine.generate_flashcards(topic=analysis.topics[0], limit=5)
    added_cards = crud.create_flashcards_bulk(db, student.id, generated_cards)
    crud.update_student_profile(db, student, add_xp=25)

    return {
        "message": f"Indexed '{analysis.filename}' ({indexed_count} semantic chunks).",
        "flashcards_created": len(added_cards),
        "xp_awarded": 25,
        "document": {
            "id": record.id,
            "filename": record.filename,
            "file_type": record.file_type,
            "page_count": record.page_count,
            "chunk_count": record.chunk_count,
            "word_count": record.word_count,
            "readability_score": record.readability_score,
            "difficulty_label": record.difficulty_label,
            "topics": analysis.topics,
            "keywords": analysis.keywords,
            "summary": analysis.summary,
        },
    }


@app.delete("/api/documents/{filename}")
def delete_study_document(filename: str, db: Session = Depends(get_db)):
    services = AIServiceContainer.get()
    removed_chunks = services.vector_store.remove_source(filename)
    deleted_db = crud.delete_document_record(db, filename)
    disk_file = settings.UPLOAD_DIR / Path(filename).name
    disk_file.unlink(missing_ok=True)
    if not deleted_db and removed_chunks == 0:
        raise HTTPException(status_code=404, detail=f"Document '{filename}' not found.")
    return {"message": f"Removed '{filename}' and {removed_chunks} vector chunks."}


@app.get("/api/graph")
def get_concept_graph(
    source: Optional[str] = Query(default=None),
    max_nodes: int = Query(default=16, ge=4, le=30),
):
    services = AIServiceContainer.get()
    return services.concept_graph.build_graph(source_filter=source, max_nodes=max_nodes)


@app.post("/api/quiz/generate")
def generate_quiz(payload: QuizGenerateRequest):
    services = AIServiceContainer.get()
    if payload.question_type == "subjective":
        questions = services.quiz_engine.generate_subjective_quiz(
            topic=payload.topic,
            num_questions=min(payload.num_questions, 5),
        )
    else:
        questions = services.quiz_engine.generate_mcq_quiz(
            topic=payload.topic,
            num_questions=payload.num_questions,
            difficulty=payload.difficulty,
        )
    return {"questions": questions, "question_type": payload.question_type, "topic": payload.topic}


@app.post("/api/quiz/submit-mcq")
def submit_mcq_quiz(
    payload: MCQSubmitRequest,
    student: Student = Depends(get_active_student),
    db: Session = Depends(get_db),
):
    if not payload.answers:
        raise HTTPException(status_code=400, detail="No quiz answers submitted.")

    correct = 0
    weak_concepts: list[str] = []
    breakdown = []
    for item in payload.answers:
        is_ok = item.selected_answer.strip().lower() == item.correct_answer.strip().lower()
        if is_ok:
            correct += 1
        else:
            weak_concepts.append(item.correct_answer)
        breakdown.append(
            {
                "question": item.question,
                "selected_answer": item.selected_answer,
                "correct_answer": item.correct_answer,
                "is_correct": is_ok,
                "explanation": item.explanation,
            }
        )

    attempt = crud.save_quiz_attempt(
        db=db,
        student_id=student.id,
        topic=payload.topic,
        difficulty=payload.difficulty,
        question_type="mcq",
        score=float(correct),
        max_score=float(len(payload.answers)),
        weak_concepts=weak_concepts,
        time_spent_sec=payload.time_spent_sec,
    )
    xp = 15 + correct * 10
    crud.update_student_profile(db, student, add_xp=xp)

    return {
        "score": correct,
        "max_score": len(payload.answers),
        "accuracy": attempt.accuracy,
        "weak_concepts": weak_concepts,
        "xp_awarded": xp,
        "breakdown": breakdown,
    }


@app.post("/api/quiz/grade-subjective")
def grade_subjective_quiz(
    payload: SubjectiveGradeRequest,
    student: Student = Depends(get_active_student),
    db: Session = Depends(get_db),
):
    services = AIServiceContainer.get()
    if not payload.items:
        raise HTTPException(status_code=400, detail="No subjective answers provided.")

    results = []
    total_pct = 0.0
    weak_concepts: list[str] = []

    for item in payload.items:
        grade = services.quiz_engine.grade_subjective_answer(
            student_answer=item.student_answer,
            reference_answer=item.reference_answer,
            rubric_concepts=item.rubric_concepts,
        )
        total_pct += grade["score"]
        weak_concepts.extend(grade["missing_concepts"][:2])
        results.append(
            {
                "question": item.question,
                "reference_answer": item.reference_answer,
                **grade,
            }
        )

    avg_pct = round(total_pct / len(payload.items), 1)
    crud.save_quiz_attempt(
        db=db,
        student_id=student.id,
        topic=payload.topic,
        difficulty="subjective",
        question_type="subjective",
        score=avg_pct,
        max_score=100.0,
        weak_concepts=list(dict.fromkeys(weak_concepts)),
        time_spent_sec=payload.time_spent_sec,
    )
    xp = 20 + int(avg_pct // 4)
    crud.update_student_profile(db, student, add_xp=xp)

    return {
        "average_score": avg_pct,
        "xp_awarded": xp,
        "results": results,
    }


@app.get("/api/flashcards")
def get_flashcards(
    due_only: bool = Query(default=False),
    student: Student = Depends(get_active_student),
    db: Session = Depends(get_db),
):
    cards = crud.list_flashcards(db, student.id, due_only=due_only)
    return {
        "flashcards": [
            {
                "id": c.id,
                "topic": c.topic,
                "front": c.front,
                "back": c.back,
                "source_doc": c.source_doc,
                "ease_factor": c.ease_factor,
                "interval_days": c.interval_days,
                "repetitions": c.repetitions,
                "next_review_at": c.next_review_at.isoformat(),
            }
            for c in cards
        ]
    }


@app.post("/api/flashcards/generate")
def generate_flashcards_endpoint(
    payload: FlashcardGenerateRequest,
    student: Student = Depends(get_active_student),
    db: Session = Depends(get_db),
):
    services = AIServiceContainer.get()
    cards = services.quiz_engine.generate_flashcards(topic=payload.topic, limit=payload.limit)
    created = crud.create_flashcards_bulk(db, student.id, cards)
    return {"created_count": len(created), "total_cards": len(crud.list_flashcards(db, student.id))}


@app.post("/api/flashcards/{card_id}/review")
def review_flashcard(
    card_id: int,
    payload: FlashcardReviewRequest,
    student: Student = Depends(get_active_student),
    db: Session = Depends(get_db),
):
    updated = crud.review_flashcard_sm2(db, card_id=card_id, quality=payload.quality)
    if not updated:
        raise HTTPException(status_code=404, detail="Flashcard not found.")
    xp = 5 if payload.quality >= 3 else 2
    crud.update_student_profile(db, student, add_xp=xp)
    return {
        "id": updated.id,
        "ease_factor": updated.ease_factor,
        "interval_days": updated.interval_days,
        "repetitions": updated.repetitions,
        "next_review_at": updated.next_review_at.isoformat(),
        "xp_awarded": xp,
    }


@app.get("/api/analytics")
def get_student_analytics(
    student: Student = Depends(get_active_student),
    db: Session = Depends(get_db),
):
    quizzes = crud.get_quiz_history(db, student.id, limit=50)
    chats = crud.get_recent_chats(db, student.id, limit=100)
    cards = crud.list_flashcards(db, student.id)
    due_cards = crud.list_flashcards(db, student.id, due_only=True)

    ml_report = PersonalizationMLEngine.analyze_student(quizzes, chats, cards)
    return {
        "student": {
            "id": student.id,
            "name": student.name,
            "email": student.email,
            "learning_goal": student.learning_goal,
            "preferred_mode": student.preferred_mode,
            "xp_points": student.xp_points,
            "streak_days": student.streak_days,
        },
        "flashcard_stats": {
            "total": len(cards),
            "due_now": len(due_cards),
        },
        "quiz_history": [
            {
                "id": q.id,
                "topic": q.topic,
                "difficulty": q.difficulty,
                "question_type": q.question_type,
                "score": q.score,
                "max_score": q.max_score,
                "accuracy": q.accuracy,
                "created_at": q.created_at.isoformat(),
            }
            for q in quizzes[:15]
        ],
        **ml_report,
    }


@app.put("/api/student")
def update_student(
    payload: StudentUpdateRequest,
    student: Student = Depends(get_active_student),
    db: Session = Depends(get_db),
):
    updated = crud.update_student_profile(
        db,
        student,
        name=payload.name,
        learning_goal=payload.learning_goal,
        preferred_mode=payload.preferred_mode,
    )
    return {
        "id": updated.id,
        "name": updated.name,
        "email": updated.email,
        "learning_goal": updated.learning_goal,
        "preferred_mode": updated.preferred_mode,
        "xp_points": updated.xp_points,
        "streak_days": updated.streak_days,
    }


@app.post("/api/speech/stt")
async def speech_to_text(audio: UploadFile = File(...)):
    data = await audio.read()
    try:
        return SpeechService.transcribe_bytes(data, filename=audio.filename or "recording.wav")
    except AudioProcessingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/speech/tts")
def text_to_speech(payload: TTSRequest):
    try:
        mp3_bytes = SpeechService.synthesize_speech(payload.text, lang=payload.lang, tld=payload.tld)
        return Response(content=mp3_bytes, media_type="audio/mpeg")
    except AudioProcessingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ==================== MULTIPLAYER QUIZ ARENA ====================


@app.get("/api/arena/rooms")
def list_arena_rooms(db: Session = Depends(get_db)):
    services = AIServiceContainer.get()
    history = crud.list_arena_matches(db, limit=10)
    return {
        "active_rooms": services.arena_manager.list_public_rooms(),
        "recent_matches": [
            {
                "id": m.id,
                "room_code": m.room_code,
                "title": m.title,
                "topic": m.topic,
                "difficulty": m.difficulty,
                "participants_count": m.participants_count,
                "winner_name": m.winner_name,
                "winner_score": m.winner_score,
                "class_accuracy": m.class_accuracy,
                "created_at": m.created_at.isoformat(),
            }
            for m in history
        ],
    }


@app.post("/api/arena/rooms")
def create_arena_room(payload: ArenaCreateRequest):
    services = AIServiceContainer.get()
    try:
        room, host_player = services.arena_manager.create_room(
            quiz_engine=services.quiz_engine,
            host_name=payload.host_name,
            title=payload.title,
            topic=payload.topic,
            difficulty=payload.difficulty,
            num_questions=payload.num_questions,
            seconds_per_question=payload.seconds_per_question,
            bot_count=payload.bot_count,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "room_code": room.room_code,
        "player": {
            "player_id": host_player.player_id,
            "name": host_player.name,
            "avatar": host_player.avatar,
            "is_host": host_player.is_host,
        },
        "arena": room.snapshot(),
    }


@app.post("/api/arena/rooms/{room_code}/join")
async def join_arena_room(room_code: str, payload: ArenaJoinRequest):
    services = AIServiceContainer.get()
    try:
        room, player = services.arena_manager.join_room(
            room_code=room_code,
            player_name=payload.player_name,
            player_id=payload.player_id,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    await services.arena_manager.broadcast_state(room)
    return {
        "room_code": room.room_code,
        "player": {
            "player_id": player.player_id,
            "name": player.name,
            "avatar": player.avatar,
            "is_host": player.is_host,
        },
        "arena": room.snapshot(),
    }


@app.get("/api/arena/rooms/{room_code}")
def get_arena_room_state(room_code: str):
    services = AIServiceContainer.get()
    room = services.arena_manager.get_room(room_code)
    if not room:
        raise HTTPException(status_code=404, detail=f"Arena room '{room_code}' not found.")
    return {"arena": room.snapshot()}


@app.post("/api/arena/rooms/{room_code}/start")
async def start_arena_match(room_code: str, payload: ArenaActionRequest):
    services = AIServiceContainer.get()
    try:
        room = await services.arena_manager.start_match(room_code, payload.player_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return {"arena": room.snapshot()}


@app.post("/api/arena/rooms/{room_code}/next")
async def next_arena_step(room_code: str, payload: ArenaActionRequest):
    services = AIServiceContainer.get()
    try:
        room = await services.arena_manager.next_step(room_code, payload.player_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return {"arena": room.snapshot()}


@app.post("/api/arena/rooms/{room_code}/answer")
async def submit_arena_answer(room_code: str, payload: ArenaAnswerRequest):
    services = AIServiceContainer.get()
    try:
        room = await services.arena_manager.submit_answer(
            room_code=room_code,
            player_id=payload.player_id,
            selected_answer=payload.selected_answer,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"arena": room.snapshot()}


@app.websocket("/ws/arena/{room_code}/{player_id}")
async def arena_websocket(websocket: WebSocket, room_code: str, player_id: str):
    services = AIServiceContainer.get()
    manager = services.arena_manager
    await manager.connect_ws(room_code, player_id, websocket)
    try:
        while True:
            msg = await websocket.receive_json()
            action = msg.get("action")
            if action == "start":
                await manager.start_match(room_code, player_id)
            elif action == "next":
                await manager.next_step(room_code, player_id)
            elif action == "answer":
                await manager.submit_answer(room_code, player_id, msg.get("selected_answer", ""))
            elif action == "ping":
                room = manager.get_room(room_code)
                if room:
                    await websocket.send_json({"type": "state", "arena": room.snapshot()})
    except WebSocketDisconnect:
        manager.disconnect_ws(room_code, player_id, websocket)
        room = manager.get_room(room_code)
        if room:
            await manager.broadcast_state(room)
    except Exception:
        manager.disconnect_ws(room_code, player_id, websocket)


# ==================== STUDY STUDIO (CHEAT SHEET, PLANNER, DRAFT COACH) ====================


@app.get("/api/study-studio/cheat-sheet")
def get_study_cheat_sheet(source: Optional[str] = Query(default=None)):
    services = AIServiceContainer.get()
    return services.study_tools.extract_study_kit(source_filter=source)


@app.get("/api/study-studio/plan")
def get_adaptive_study_plan(
    student: Student = Depends(get_active_student),
    db: Session = Depends(get_db),
):
    services = AIServiceContainer.get()
    quizzes = crud.get_quiz_history(db, student.id, limit=50)
    chats = crud.get_recent_chats(db, student.id, limit=100)
    cards = crud.list_flashcards(db, student.id)
    due_cards = crud.list_flashcards(db, student.id, due_only=True)
    ml_report = PersonalizationMLEngine.analyze_student(quizzes, chats, cards)
    return {
        "plan": services.study_tools.generate_7_day_plan(ml_report, len(due_cards)),
        "exam_readiness_score": ml_report["exam_readiness_score"],
    }


@app.post("/api/study-studio/evaluate-draft")
def evaluate_student_draft(payload: DraftEvaluateRequest):
    services = AIServiceContainer.get()
    try:
        return services.study_tools.evaluate_study_draft(
            draft_text=payload.draft_text,
            topic_hint=payload.topic_hint,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ==================== SINGLE-ORIGIN FRONTEND SERVING (FOR GLOBAL DEPLOY / TUNNEL) ====================

FRONTEND_DIST_DIR = Path(__file__).resolve().parents[2] / "dist"
if (FRONTEND_DIST_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST_DIR / "assets")), name="frontend-assets")


@app.get("/{full_path:path}", include_in_schema=False)
def serve_spa_frontend(full_path: str):
    """Serve the built React SPA when dist/ exists so one public URL runs UI + API + WebSockets."""
    if full_path.startswith("api") or full_path.startswith("ws"):
        raise HTTPException(status_code=404, detail="Not found")
    index_file = FRONTEND_DIST_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(
            status_code=404,
            detail="Frontend dist/ not built yet. Run 'npm run build' or access Vite dev server on port 5173.",
        )
    candidate = (FRONTEND_DIST_DIR / full_path).resolve()
    if full_path and candidate.is_file() and str(candidate).startswith(str(FRONTEND_DIST_DIR.resolve())):
        return FileResponse(str(candidate))
    return FileResponse(str(index_file))
