"""
Study Studio ML Utilities:
1. Cheat Sheet, Formula & Glossary Extractor from indexed study chunks.
2. 7-Day Adaptive Study Roadmap Scheduler using topic mastery & SM-2 flashcards.
3. AI Draft & Groundedness Evaluator (checks student essay/notes against indexed corpus).
"""

import re
from typing import Any, Optional
import numpy as np

from backend.ml.document_processor import ReadabilityAnalyzer
from backend.ml.embedding_engine import EmbeddingEngine, HybridVectorStore


class StudyToolsEngine:
    """Extract cheat sheets, build 7-day study roadmaps, and coach student drafts."""

    FORMULA_PATTERN = re.compile(
        r"([A-Za-z][A-Za-z0-9_\(\),\s\^/]{1,36}\s*=\s*[^.\n]{3,80})"
    )
    GLOSSARY_PATTERN = re.compile(
        r"^([A-Z][A-Za-z0-9\-\s]{2,42}?)\s+(?:is|are|refers to|computes|measures|predicts|balances)\s+(.{25,210}?)[.?!]$"
    )

    def __init__(self, vector_store: HybridVectorStore) -> None:
        self.vector_store = vector_store
        self.embedder = EmbeddingEngine()

    def extract_study_kit(self, source_filter: Optional[str] = None) -> dict[str, Any]:
        """Extract formulas, glossary definitions, and high-yield bullet notes."""
        chunks = [
            c
            for c in self.vector_store.chunks
            if not source_filter or source_filter == "All" or c["source"] == source_filter
        ]
        formulas: list[dict[str, str]] = []
        glossary: list[dict[str, str]] = []
        highlights: list[str] = []
        seen_formulas: set[str] = set()
        seen_terms: set[str] = set()

        for ch in chunks:
            text = ch["text"]
            for m in self.FORMULA_PATTERN.findall(text):
                eq = re.sub(r"\s+", " ", m).strip(" ,.;")
                if 5 <= len(eq) <= 95 and eq.lower() not in seen_formulas:
                    seen_formulas.add(eq.lower())
                    formulas.append(
                        {"formula": eq, "source": ch["source"], "page": str(ch["page"])}
                    )

            sents = re.split(r"(?<=[.!?])\s+", text.replace("\n", " "))
            for s in sents:
                s_clean = s.strip()
                gm = self.GLOSSARY_PATTERN.match(s_clean)
                if gm:
                    term = re.sub(r"\s+", " ", gm.group(1)).strip()
                    if term.lower() not in seen_terms and len(term.split()) <= 5:
                        seen_terms.add(term.lower())
                        glossary.append(
                            {
                                "term": term,
                                "definition": s_clean,
                                "source": ch["source"],
                                "page": str(ch["page"]),
                            }
                        )
                elif 55 <= len(s_clean) <= 185 and len(highlights) < 12:
                    highlights.append(f"{s_clean} ({ch['source']}, p.{ch['page']})")

        # Build clean downloadable Markdown cheat sheet
        md_lines = [f"# AI Study Cheat Sheet ({source_filter or 'All Materials'})", ""]
        if formulas:
            md_lines.append("## Key Equations & Formulas")
            for f in formulas[:12]:
                md_lines.append(f"- `{f['formula']}` *({f['source']}, p.{f['page']})*")
            md_lines.append("")
        if glossary:
            md_lines.append("## Core Concept Glossary")
            for g in glossary[:18]:
                md_lines.append(f"- **{g['term']}**: {g['definition']}")
            md_lines.append("")
        if highlights:
            md_lines.append("## High-Yield Revision Bullets")
            for h in highlights[:10]:
                md_lines.append(f"- {h}")

        return {
            "formulas": formulas[:12],
            "glossary": glossary[:20],
            "highlights": highlights[:10],
            "markdown": "\n".join(md_lines),
        }

    @staticmethod
    def generate_7_day_plan(ml_report: dict[str, Any], due_flashcards: int) -> list[dict[str, Any]]:
        """Generate an adaptive 7-day study roadmap prioritizing weak & developing topics."""
        topics = ml_report.get("topic_breakdown", [])
        ordered = sorted(topics, key=lambda t: t.get("accuracy", 65.0))
        if not ordered:
            ordered = [
                {"topic": "Neural Networks & Deep Learning", "accuracy": 60.0, "status": "Developing"},
                {"topic": "Transformers & NLP", "accuracy": 65.0, "status": "Developing"},
                {"topic": "Supervised Machine Learning", "accuracy": 70.0, "status": "Developing"},
            ]

        day_templates = [
            ("Diagnostic & Core Concepts", "Beginner ELI5 Tutor + Concept Graph inspection", 35),
            ("Deep Dive & Formula Sheet", "Study Studio Cheat Sheet + Deep Technical Q&A", 40),
            ("Active Recall & Flashcards", f"Review {max(5, due_flashcards)} SM-2 Flashcards + Socratic mode", 30),
            ("Guided Practice Quiz", "10-question Medium MCQ Quiz + weak concept notes", 35),
            ("Subjective Writing Drill", "2 Open-ended answers in DL Subjective Grader", 30),
            ("Multiplayer Quiz Arena", "Compete in a timed Quiz Arena match with peers/bots", 25),
            ("Mock Exam & Readiness Check", "Hard Quiz + Review ML Exam Readiness Lab", 45),
        ]

        plan: list[dict[str, Any]] = []
        for day_idx, (phase, activity, mins) in enumerate(day_templates, start=1):
            focus = ordered[(day_idx - 1) % len(ordered)]
            plan.append(
                {
                    "day": f"Day {day_idx}",
                    "phase": phase,
                    "focus_topic": focus["topic"],
                    "priority": "High" if focus.get("accuracy", 70) < 75 else "Maintain",
                    "activity": activity,
                    "estimated_minutes": mins,
                }
            )
        return plan

    def evaluate_study_draft(self, draft_text: str, topic_hint: str = "") -> dict[str, Any]:
        """
        Evaluate a student's written note/essay against indexed RAG knowledge:
        returns readability metrics, semantic alignment %, matched sources, and missing concepts.
        """
        cleaned = draft_text.strip()
        if len(cleaned.split()) < 8:
            raise ValueError("Please write at least 8 words for meaningful NLP draft analysis.")

        flesch, diff_label, keywords, _ = ReadabilityAnalyzer.analyze(cleaned)
        query = f"{topic_hint} {cleaned[:300]}".strip()
        hits = self.vector_store.hybrid_search(query, top_k=3)

        alignment = 0.0
        missing_terms: list[str] = []
        matched_sources: list[dict[str, Any]] = []

        if hits:
            ref_texts = [h["text"] for h in hits]
            vecs = self.embedder.encode([cleaned] + ref_texts)
            sims = vecs[1:] @ vecs[0]
            alignment = round(float(np.max(sims)) * 100.0, 1)

            # Find important reference terms absent from student's draft
            ref_combined = " ".join(ref_texts)
            _, _, ref_keywords, _ = ReadabilityAnalyzer.analyze(ref_combined)
            low_draft = cleaned.lower()
            missing_terms = [kw for kw in ref_keywords if kw.lower() not in low_draft][:6]
            matched_sources = [
                {"source": h["source"], "page": h["page"], "score": h["score"]}
                for h in hits
            ]

        if alignment >= 68:
            verdict = "Strong factual alignment with your study material."
        elif alignment >= 45:
            verdict = "Moderate alignment — incorporate the suggested reference concepts for full exam credit."
        else:
            verdict = "Low alignment with uploaded notes — double-check definitions and core terminology."

        return {
            "word_count": len(cleaned.split()),
            "readability_score": flesch,
            "writing_level": diff_label,
            "semantic_alignment": alignment,
            "verdict": verdict,
            "detected_keywords": keywords[:8],
            "suggested_missing_concepts": missing_terms,
            "matched_sources": matched_sources,
        }
