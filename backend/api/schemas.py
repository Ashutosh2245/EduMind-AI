"""Pydantic v2 request and response schemas for the AI Virtual Teaching Assistant API."""

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


TeachingMode = Literal["exam_ready", "beginner", "deep_technical", "socratic"]
ExplanationLanguage = Literal["english", "hinglish"]


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    session_id: str = Field(default="default-session", max_length=100)
    teaching_mode: TeachingMode = "exam_ready"
    language: ExplanationLanguage = "english"
    source_filter: Optional[str] = None
    top_k: int = Field(default=4, ge=1, le=10)


class SourceEvidence(BaseModel):
    source: str
    page: int
    topic: str
    score: float
    dense_score: float
    lexical_score: float
    best_evidence: str
    evidence_score: float
    text: str


class ChatResponse(BaseModel):
    answer: str
    intent: str
    intent_confidence: float
    bloom_level: str
    bloom_confidence: float
    topic: str
    topic_confidence: float
    resolved_query: str
    grounded_confidence: float
    generator_backend: str
    teaching_mode: str
    language: str = "english"
    sources: list[SourceEvidence]
    xp_awarded: int


class QuizGenerateRequest(BaseModel):
    topic: str = "All"
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    question_type: Literal["mcq", "subjective"] = "mcq"
    num_questions: int = Field(default=5, ge=1, le=10)


class MCQSubmissionItem(BaseModel):
    question: str
    topic: str
    selected_answer: str
    correct_answer: str
    explanation: str = ""


class MCQSubmitRequest(BaseModel):
    topic: str = "All"
    difficulty: str = "medium"
    time_spent_sec: int = 60
    answers: list[MCQSubmissionItem]


class SubjectiveGradeItem(BaseModel):
    question: str
    topic: str
    student_answer: str
    reference_answer: str
    rubric_concepts: list[str] = Field(default_factory=list)


class SubjectiveGradeRequest(BaseModel):
    topic: str = "All"
    time_spent_sec: int = 90
    items: list[SubjectiveGradeItem]


class FlashcardGenerateRequest(BaseModel):
    topic: Optional[str] = None
    limit: int = Field(default=8, ge=1, le=20)


class FlashcardReviewRequest(BaseModel):
    quality: int = Field(..., ge=0, le=5)


class StudentUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    learning_goal: Optional[str] = Field(default=None, max_length=255)
    preferred_mode: Optional[TeachingMode] = None


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    lang: str = "en"
    tld: str = "com"


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    device: str
    indexed_chunks: int
    documents_count: int
    embedding_backend: str
    nlp_model_metrics: dict[str, Any]


class ArenaCreateRequest(BaseModel):
    host_name: str = Field(default="Ashutosh", min_length=1, max_length=40)
    title: str = Field(default="AI & ML Live Battle", min_length=1, max_length=100)
    topic: str = "All"
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    num_questions: int = Field(default=5, ge=2, le=12)
    seconds_per_question: int = Field(default=25, ge=10, le=60)
    bot_count: int = Field(default=2, ge=0, le=3)


class ArenaJoinRequest(BaseModel):
    player_name: str = Field(..., min_length=1, max_length=40)
    player_id: Optional[str] = None


class ArenaActionRequest(BaseModel):
    player_id: str


class ArenaAnswerRequest(BaseModel):
    player_id: str
    selected_answer: str


class DraftEvaluateRequest(BaseModel):
    draft_text: str = Field(..., min_length=10, max_length=6000)
    topic_hint: str = ""


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=180)
    password: str = Field(..., min_length=6, max_length=128)
    learning_goal: str = Field(default="Master Machine Learning, Deep Learning & Core CS", max_length=255)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=180)
    password: str = Field(..., min_length=1, max_length=128)


class StudentPublic(BaseModel):
    id: int
    name: str
    email: str
    learning_goal: str
    preferred_mode: str
    xp_points: int
    streak_days: int
    role: str = "student"
    auth_provider: str = "local"
    avatar_url: str = ""


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    student: StudentPublic


class GoogleLoginRequest(BaseModel):
    credential: Optional[str] = Field(default=None, min_length=10)
    access_token: Optional[str] = Field(default=None, min_length=10)


class AuthConfigResponse(BaseModel):
    google_enabled: bool
    google_client_id: Optional[str] = None
