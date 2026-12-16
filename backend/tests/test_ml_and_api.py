"""Comprehensive unit & integration tests for the ML/DL engines and FastAPI routes."""

from pathlib import Path
import tempfile
from fastapi.testclient import TestClient

from backend.app_config import settings
from backend.ml.document_processor import BUILTIN_STUDY_NOTES, DocumentProcessor, ReadabilityAnalyzer
from backend.ml.embedding_engine import HybridVectorStore
from backend.ml.neural_nlp import BLOOM_LABELS, INTENT_LABELS, NeuralNLPEngine
from backend.ml.quiz_and_grader import QuizAndGraderEngine
from backend.ml.concept_graph import ConceptGraphEngine

# Keep tests self-contained & fast without waiting on remote HuggingFace downloads in sandbox
settings.ENABLE_REMOTE_HF_MODELS = False


def test_readability_and_chunking():
    processor = DocumentProcessor(chunk_size=60, chunk_overlap=10)
    spec = BUILTIN_STUDY_NOTES["ML_and_Deep_Learning_Core_Notes.txt"]
    analysis = processor.process_builtin_note("ML_and_Deep_Learning_Core_Notes.txt", spec)
    assert analysis.page_count == 3
    assert len(analysis.chunks) >= 3
    assert 0.0 <= analysis.readability_score <= 100.0
    assert len(analysis.keywords) > 0
    assert len(analysis.summary) > 20

    flesch, diff, _, _ = ReadabilityAnalyzer.analyze("Cats sit on mats. Dogs run fast.")
    assert flesch >= 60.0
    assert diff == "Introductory"


def test_hybrid_vector_store_and_mmr():
    with tempfile.TemporaryDirectory() as tmp:
        store = HybridVectorStore(index_dir=Path(tmp))
        processor = DocumentProcessor(chunk_size=100, chunk_overlap=20)
        analysis = processor.process_builtin_note(
            "ML_and_Deep_Learning_Core_Notes.txt",
            BUILTIN_STUDY_NOTES["ML_and_Deep_Learning_Core_Notes.txt"],
        )
        added = store.add_chunks(analysis.chunks, replace_source=analysis.filename)
        assert added == len(analysis.chunks)

        hits = store.hybrid_search("How does backpropagation update neural network weights?", top_k=3)
        assert len(hits) >= 1
        assert hits[0]["source"] == "ML_and_Deep_Learning_Core_Notes.txt"
        assert "score" in hits[0] and "dense_score" in hits[0]

        removed = store.remove_source(analysis.filename)
        assert removed == added
        assert len(store.chunks) == 0


def test_pytorch_intent_and_bloom_classifier():
    nlp = NeuralNLPEngine()
    metrics = nlp.train_model()
    assert metrics["intent_accuracy"] >= 0.80
    assert metrics["bloom_accuracy"] >= 0.80

    res = nlp.classify("Compare precision vs recall with tradeoffs")
    assert res.intent in INTENT_LABELS
    assert res.bloom_level in BLOOM_LABELS
    assert res.intent_confidence > 0.0
    assert res.topic != ""


def test_quiz_subjective_grader_and_concept_graph():
    with tempfile.TemporaryDirectory() as tmp:
        store = HybridVectorStore(index_dir=Path(tmp))
        processor = DocumentProcessor()
        for fname, spec in BUILTIN_STUDY_NOTES.items():
            analysis = processor.process_builtin_note(fname, spec)
            store.add_chunks(analysis.chunks, replace_source=fname)

        quiz_engine = QuizAndGraderEngine(store)
        mcqs = quiz_engine.generate_mcq_quiz(topic="All", num_questions=4, difficulty="medium")
        assert len(mcqs) >= 2
        assert len(mcqs[0]["options"]) == 4
        assert mcqs[0]["correct_answer"] in mcqs[0]["options"]

        subj = quiz_engine.generate_subjective_quiz(topic="All", num_questions=2)
        assert len(subj) >= 1

        strong = quiz_engine.grade_subjective_answer(
            student_answer=subj[0]["reference_answer"],
            reference_answer=subj[0]["reference_answer"],
            rubric_concepts=subj[0]["rubric_concepts"],
        )
        weak = quiz_engine.grade_subjective_answer(
            student_answer="hello world",
            reference_answer=subj[0]["reference_answer"],
            rubric_concepts=subj[0]["rubric_concepts"],
        )
        assert strong["score"] > weak["score"]
        assert strong["score"] >= 75.0

        graph = ConceptGraphEngine(store).build_graph(max_nodes=12)
        assert len(graph["nodes"]) >= 3
        assert len(graph["edges"]) >= 1


def test_fastapi_end_to_end():
    from backend.api.main import app

    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        hdata = health.json()
        assert hdata["status"] == "healthy"
        assert hdata["indexed_chunks"] > 0

        docs = client.get("/api/documents")
        assert docs.status_code == 200
        assert len(docs.json()["documents"]) >= 2

        chat = client.post(
            "/api/chat",
            json={
                "question": "Explain how backpropagation works in neural networks",
                "teaching_mode": "beginner",
            },
        )
        assert chat.status_code == 200
        cdata = chat.json()
        assert "Backpropagation" in cdata["answer"] or len(cdata["answer"]) > 40
        assert len(cdata["sources"]) >= 1
        assert cdata["intent"] in INTENT_LABELS

        graph = client.get("/api/graph")
        assert graph.status_code == 200
        assert len(graph.json()["nodes"]) >= 2

        quiz = client.post(
            "/api/quiz/generate",
            json={"topic": "All", "difficulty": "medium", "question_type": "mcq", "num_questions": 3},
        )
        assert quiz.status_code == 200
        assert len(quiz.json()["questions"]) >= 1

        analytics = client.get("/api/analytics")
        assert analytics.status_code == 200
        assert "exam_readiness_score" in analytics.json()


def test_multiplayer_quiz_arena_and_study_studio():
    from backend.api.main import app

    with TestClient(app) as client:
        # 1. Study Studio: Cheat Sheet, 7-Day Plan, and Draft Evaluator
        sheet = client.get("/api/study-studio/cheat-sheet")
        assert sheet.status_code == 200
        sdata = sheet.json()
        assert len(sdata["glossary"]) >= 1
        assert "AI Study Cheat Sheet" in sdata["markdown"]

        plan = client.get("/api/study-studio/plan")
        assert plan.status_code == 200
        assert len(plan.json()["plan"]) == 7

        draft = client.post(
            "/api/study-studio/evaluate-draft",
            json={
                "topic_hint": "Backpropagation",
                "draft_text": (
                    "Backpropagation applies the chain rule backward from the loss function "
                    "to compute weight gradients, and Gradient Descent updates parameters to reduce loss."
                ),
            },
        )
        assert draft.status_code == 200
        assert draft.json()["semantic_alignment"] > 20.0

        # 2. Multiplayer Quiz Arena: Host + 2nd Student + 1 Bot complete a 2-question match
        create_res = client.post(
            "/api/arena/rooms",
            json={
                "host_name": "Ashutosh",
                "title": "Team Battle",
                "topic": "All",
                "difficulty": "medium",
                "num_questions": 2,
                "seconds_per_question": 20,
                "bot_count": 1,
            },
        )
        assert create_res.status_code == 200
        cdata = create_res.json()
        room_code = cdata["room_code"]
        host_id = cdata["player"]["player_id"]
        assert cdata["arena"]["players_count"] == 2

        join_res = client.post(
            f"/api/arena/rooms/{room_code}/join",
            json={"player_name": "Riya"},
        )
        assert join_res.status_code == 200
        riya_id = join_res.json()["player"]["player_id"]
        assert join_res.json()["arena"]["players_count"] == 3

        # Start match
        start_res = client.post(
            f"/api/arena/rooms/{room_code}/start",
            json={"player_id": host_id},
        )
        assert start_res.status_code == 200
        assert start_res.json()["arena"]["status"] == "question"

        # Round 1: Both humans answer -> auto-reveals round!
        q1_opts = start_res.json()["arena"]["current_question"]["options"]
        client.post(
            f"/api/arena/rooms/{room_code}/answer",
            json={"player_id": host_id, "selected_answer": q1_opts[0]},
        )
        r1_end = client.post(
            f"/api/arena/rooms/{room_code}/answer",
            json={"player_id": riya_id, "selected_answer": q1_opts[1]},
        )
        assert r1_end.status_code == 200
        assert r1_end.json()["arena"]["status"] == "reveal"
        assert r1_end.json()["arena"]["round_reveal"] is not None

        # Advance to Question 2
        q2_res = client.post(
            f"/api/arena/rooms/{room_code}/next",
            json={"player_id": host_id},
        )
        assert q2_res.status_code == 200
        assert q2_res.json()["arena"]["status"] == "question"
        q2_opts = q2_res.json()["arena"]["current_question"]["options"]

        client.post(
            f"/api/arena/rooms/{room_code}/answer",
            json={"player_id": host_id, "selected_answer": q2_opts[0]},
        )
        r2_end = client.post(
            f"/api/arena/rooms/{room_code}/answer",
            json={"player_id": riya_id, "selected_answer": q2_opts[0]},
        )
        assert r2_end.json()["arena"]["status"] == "reveal"

        # Finish match -> Podium & Hall of Fame persisted
        fin = client.post(
            f"/api/arena/rooms/{room_code}/next",
            json={"player_id": host_id},
        )
        assert fin.status_code == 200
        assert fin.json()["arena"]["status"] == "finished"
        assert len(fin.json()["arena"]["final_summary"]["podium"]) == 3

        rooms_after = client.get("/api/arena/rooms")
        assert rooms_after.status_code == 200
        assert len(rooms_after.json()["recent_matches"]) >= 1

        # 3. Single-origin SPA serving & API 404 isolation
        spa_root = client.get("/")
        assert spa_root.status_code in (200, 404)
        if spa_root.status_code == 200:
            assert "EduMind AI" in spa_root.text
        missing_api = client.get("/api/does-not-exist")
        assert missing_api.status_code == 404


def test_user_registration_and_jwt_login():
    import uuid
    from backend.api.main import app

    unique_email = f"student_{uuid.uuid4().hex[:8]}@edumind.ai"
    with TestClient(app) as client:
        # Unauthenticated /api/auth/me should reject
        unauth = client.get("/api/auth/me")
        assert unauth.status_code == 401

        # Register new student
        reg = client.post(
            "/api/auth/register",
            json={
                "name": "Priya Verma",
                "email": unique_email,
                "password": "securePass123",
                "learning_goal": "Master Deep Learning",
            },
        )
        assert reg.status_code == 200
        rdata = reg.json()
        assert rdata["access_token"]
        assert rdata["student"]["name"] == "Priya Verma"
        assert rdata["student"]["email"] == unique_email

        # Duplicate email rejected
        dup = client.post(
            "/api/auth/register",
            json={
                "name": "Priya 2",
                "email": unique_email,
                "password": "securePass123",
            },
        )
        assert dup.status_code == 409

        # Wrong password rejected
        bad_login = client.post(
            "/api/auth/login",
            json={"email": unique_email, "password": "wrongPassword"},
        )
        assert bad_login.status_code == 401

        # Valid login succeeds and token resolves /api/auth/me + scoped analytics
        login = client.post(
            "/api/auth/login",
            json={"email": unique_email, "password": "securePass123"},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        me = client.get("/api/auth/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["email"] == unique_email

        scoped_analytics = client.get("/api/analytics", headers=headers)
        assert scoped_analytics.status_code == 200
        assert scoped_analytics.json()["student"]["email"] == unique_email


def test_hinglish_real_life_example_and_google_auth(monkeypatch):
    import uuid
    from backend.api import main as api_main
    from backend.app_config import settings as cfg

    google_email = f"guser_{uuid.uuid4().hex[:8]}@gmail.com"
    with TestClient(api_main.app) as client:
        # 1. Hinglish explanation + Real-life example
        hi_res = client.post(
            "/api/chat",
            json={
                "question": "Explain backpropagation",
                "teaching_mode": "beginner",
                "language": "hinglish",
            },
        )
        assert hi_res.status_code == 200
        hdata = hi_res.json()
        assert hdata["language"] == "hinglish"
        assert "Real-Life Example" in hdata["answer"]
        assert "Seedhi Bhasha Mein" in hdata["answer"]

        # 2. English explanation + Real-life example
        en_res = client.post(
            "/api/chat",
            json={
                "question": "What is overfitting?",
                "teaching_mode": "exam_ready",
                "language": "english",
            },
        )
        assert en_res.status_code == 200
        assert "Real-Life Example" in en_res.json()["answer"]

        # 3. Google Auth config + ID token login flow (mocked JWKS verification)
        monkeypatch.setattr(cfg, "GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")
        monkeypatch.setattr(
            api_main,
            "verify_google_id_token",
            lambda cred, cid: {
                "email": google_email,
                "email_verified": True,
                "name": "Google Test Student",
                "picture": "https://example.com/avatar.png",
            },
        )
        cfg_res = client.get("/api/auth/config")
        assert cfg_res.status_code == 200
        assert cfg_res.json()["google_enabled"] is True

        g_login = client.post("/api/auth/google", json={"credential": "mock.google.id.token.value"})
        assert g_login.status_code == 200
        gdata = g_login.json()
        assert gdata["access_token"]
        assert gdata["student"]["email"] == google_email
        assert gdata["student"]["auth_provider"] == "google"
        assert gdata["student"]["avatar_url"] == "https://example.com/avatar.png"

        # 4. Google OAuth2 Popup access_token login flow
        monkeypatch.setattr(
            api_main,
            "verify_google_access_token",
            lambda tok, cid: {
                "email": google_email,
                "email_verified": True,
                "name": "Google Test Student",
                "picture": "https://example.com/avatar.png",
            },
        )
        g_popup = client.post("/api/auth/google", json={"access_token": "ya29.mock_access_token_value"})
        assert g_popup.status_code == 200
        assert g_popup.json()["student"]["email"] == google_email
