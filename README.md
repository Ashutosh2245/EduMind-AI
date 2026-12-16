# EduMind AI — Deep Learning Virtual Teaching Assistant

A full-stack **React + Vite + Tailwind CSS** and **FastAPI + PyTorch + FAISS** AI Virtual Teaching Assistant featuring a **Real-Time Multiplayer Quiz Arena**, semantic RAG tutoring, concept knowledge graphs, adaptive study planning, and ML-driven learning analytics.

## Key ML & Deep Learning Features

- **Multiplayer Quiz Arena (`backend/ml/quiz_arena.py`, `src/pages/QuizArenaPage.jsx`)**: Real-time WebSocket quiz rooms (`/ws/arena/{room_code}/{player_id}`) with 6-character room codes, shareable `?arena=CODE` invite links, speed + streak scoring, optional AI Challenger Bots, round-by-round vote distributions, Top-3 podium, hardest-question AI debrief, and SQLite Hall of Fame.
- **PyTorch Multi-Task Neural NLP (`backend/ml/neural_nlp.py`)**: Dual-head `NeuralIntentBloomNet` (`LayerNorm + GELU`) trained over sentence embeddings to classify **Question Intent** and **Bloom's Taxonomy Cognitive Level**.
- **Hybrid Semantic + Lexical RAG (`backend/ml/embedding_engine.py`)**: Combines `SentenceTransformer("all-MiniLM-L6-v2")` + **FAISS (`IndexFlatIP`)** with **TF-IDF lexical scoring**, **Maximal Marginal Relevance (MMR)** reranking, and sentence-level **Evidence Span Highlighting**.
- **4 Adaptive Teaching Modes (`backend/ml/answer_generator.py`)**: `Exam-Ready`, `Beginner ELI5`, `Deep Technical`, and `Socratic Tutor`.
- **AI Study Studio (`backend/ml/study_tools.py`, `src/pages/StudyStudioPage.jsx`)**: Extracts equations & A–Z glossaries into downloadable Markdown cheat sheets, builds a **7-Day Adaptive Study Roadmap**, and checks student drafts for semantic groundedness and readability.
- **Interactive Concept Knowledge Graph (`backend/ml/concept_graph.py`)**: NetworkX **PageRank centrality**, modularity clustering, and semantic edge weights rendered as an interactive SVG graph.
- **Smart Quiz & Deep Learning Subjective Grader (`backend/ml/quiz_and_grader.py`)**: Generates MCQs with embedding-similarity distractor mining and grades free-text answers via **semantic cosine similarity + rubric concept coverage**.
- **SM-2 Spaced Repetition & ML Readiness Lab (`backend/db/crud.py`, `backend/ml/personalization_ml.py`)**: Auto-generates flashcards, schedules SuperMemo SM-2 reviews, and runs **Scikit-Learn K-Means mastery clustering + OLS trend regression**.
- **Voice Interaction (`backend/ml/speech_service.py`)**: Live browser dictation, **OpenAI Whisper** audio transcription, and **gTTS** speech playback.

---

## Play & Share Anywhere in the World (Global Access)

FastAPI automatically serves the built React app (`dist/`) alongside `/api/*` and WebSockets `/ws/arena/*` on **one single origin**, so friends anywhere in the world can join via one `https://` link.

### Option A: Instant Free Public Link From Your Laptop (No Cloud Setup)
Double-click `share_global.bat` (or run it in terminal). It builds `dist/`, starts FastAPI on port `8000`, and opens a public HTTPS tunnel.
- Recommended tunnel (no interstitial prompt): install once with `winget install --id Cloudflare.cloudflared`, then run `share_global.bat` to get an instant `https://*.trycloudflare.com` URL.
- Share the generated `https://...` URL (or the **Copy Invite Link** from Quiz Arena) with students anywhere in the world!

### Option B: Permanent 24/7 Cloud Hosting (Docker / Render / Cloud Run)
1. Push this repo to GitHub.
2. Deploy directly using the included `Dockerfile` & `render.yaml` on **Render** (Blueprint deploy), **Railway**, or **Google Cloud Run**.
3. Every student worldwide can open your permanent `https://<your-app>.onrender.com` URL and join Quiz Arena rooms together!

---

## Running Locally (Development)

### 1. Start the FastAPI ML/DL Backend
```powershell
python -m uvicorn backend.api.main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Start the React + Vite Frontend (in a second terminal)
```powershell
npm run dev
```
Open: `http://localhost:5173`

### 3. Verify Tests & Production Build
```powershell
python -m pytest backend/tests -v
npm run lint
npm run build
```
