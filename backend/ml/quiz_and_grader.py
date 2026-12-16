"""
ML-Powered Assessment & Flashcard Engine:
1. Dynamic MCQ generator with Embedding-Similarity Hard Distractor Mining.
2. Short-Answer / Subjective question generator.
3. Deep Learning Semantic Subjective Answer Grader (cosine similarity + concept coverage).
4. Auto-Flashcard extractor for SM-2 spaced repetition.
"""

import random
import re
from typing import Any, Optional
import numpy as np

from backend.ml.embedding_engine import EmbeddingEngine, HybridVectorStore


class QuizAndGraderEngine:
    """Generate adaptive quizzes/flashcards from indexed study materials and grade answers semantically."""

    DEFINITION_PATTERNS = [
        re.compile(r"^([A-Z][A-Za-z0-9\-\s]{2,48}?)\s+(?:is|are|refers to|computes|measures|predicts|uses|combines)\s+(.{25,220}?)[.?!]$"),
        re.compile(r"^([A-Z][A-Za-z0-9\-\s]{2,48}?)\s+(?:allow|allows|prevent|prevents|reduce|reduces|extract|extracts)\s+(.{20,200}?)[.?!]$"),
    ]

    STOP_CONCEPTS = {
        "it", "this", "that", "they", "these", "those", "each", "first", "second",
        "however", "therefore", "moreover", "supervised learning trains models",
    }

    def __init__(self, vector_store: HybridVectorStore) -> None:
        self.vector_store = vector_store
        self.embedder = EmbeddingEngine()

    def _extract_fact_pairs(self, topic: Optional[str] = None) -> list[dict[str, str]]:
        """Mine (concept, statement, source, topic) tuples from indexed chunks."""
        if topic and topic.lower() != "all":
            chunks = self.vector_store.hybrid_search(topic, top_k=8)
        else:
            chunks = self.vector_store.chunks[:12]

        facts: list[dict[str, str]] = []
        seen_terms: set[str] = set()

        for ch in chunks:
            sents = re.split(r"(?<=[.!?])\s+", ch["text"].replace("\n", " "))
            for sent in sents:
                s = sent.strip()
                if len(s) < 35 or len(s) > 260:
                    continue
                for pat in self.DEFINITION_PATTERNS:
                    m = pat.match(s)
                    if m:
                        term = re.sub(r"\s+", " ", m.group(1)).strip(" :-")
                        if term.lower() in self.STOP_CONCEPTS or len(term.split()) > 6:
                            continue
                        if term.lower() not in seen_terms:
                            seen_terms.add(term.lower())
                            facts.append(
                                {
                                    "concept": term,
                                    "statement": s,
                                    "source": ch["source"],
                                    "page": str(ch["page"]),
                                    "topic": ch.get("topic", topic or "General"),
                                }
                            )
                        break
        return facts

    @staticmethod
    def _extract_keywords(text: str, max_terms: int = 6) -> list[str]:
        """Extract key technical rubric terms from a reference answer."""
        words = re.findall(r"\b[A-Za-z][A-Za-z0-9\-]{3,}\b", text)
        stop = {
            "that", "with", "from", "this", "which", "where", "when", "into", "using",
            "used", "such", "also", "more", "than", "then", "have", "between", "their",
            "allows", "computes", "measures", "refers", "model", "models", "data",
        }
        unique: list[str] = []
        for w in words:
            lw = w.lower()
            if lw not in stop and lw not in [u.lower() for u in unique]:
                unique.append(w)
            if len(unique) >= max_terms:
                break
        return unique

    def generate_mcq_quiz(
        self,
        topic: str = "All",
        num_questions: int = 5,
        difficulty: str = "medium",
    ) -> list[dict[str, Any]]:
        """
        Generate MCQs directly from indexed documents, selecting semantically plausible
        distractors via cosine similarity in embedding space.
        """
        facts = self._extract_fact_pairs(topic if topic != "All" else None)
        if len(facts) < 2:
            facts = self._extract_fact_pairs(None)
        if not facts:
            return []

        concept_pool = list(
            dict.fromkeys(
                [f["concept"] for f in facts]
                + [
                    "Backpropagation",
                    "Self-Attention",
                    "Dropout Regularization",
                    "FAISS Vector Index",
                    "Reciprocal Rank Fusion",
                    "Random Forest",
                    "Gradient Boosting",
                    "Bias-Variance Tradeoff",
                    "K-Means Clustering",
                    "Cross-Validation",
                    "Precision and Recall",
                    "Batch Normalization",
                ]
            )
        )
        pool_vecs = self.embedder.encode(concept_pool)

        random.seed(42 + len(facts) + num_questions)
        selected_facts = facts[:num_questions] if len(facts) <= num_questions else random.sample(facts, num_questions)

        questions: list[dict[str, Any]] = []
        for q_idx, fact in enumerate(selected_facts, start=1):
            answer = fact["concept"]
            # Mask the concept inside the statement for fill-in / conceptual identification
            masked_stmt = re.sub(
                re.escape(answer),
                "________",
                fact["statement"],
                count=1,
                flags=re.IGNORECASE,
            )
            if masked_stmt == fact["statement"]:
                prompt = f"Which concept is described here: \"{fact['statement']}\""
            elif difficulty == "hard":
                prompt = f"Identify the exact mechanism/concept: {masked_stmt}"
            else:
                prompt = f"Fill in the key concept: {masked_stmt}"

            # Pick distractors with moderate semantic similarity (harder & realistic!)
            a_vec = self.embedder.encode([answer])[0]
            sims = pool_vecs @ a_vec
            ranked_pool = [
                (concept_pool[i], float(sims[i]))
                for i in np.argsort(sims)[::-1]
                if concept_pool[i].lower() != answer.lower()
            ]
            if difficulty == "hard":
                distractors = [c for c, _ in ranked_pool[:3]]
            elif difficulty == "easy":
                distractors = [c for c, _ in ranked_pool[-3:]]
            else:
                mid = [c for c, s in ranked_pool if 0.15 <= s <= 0.85]
                distractors = (mid + [c for c, _ in ranked_pool])[:3]

            options = [answer] + distractors[:3]
            random.shuffle(options)
            questions.append(
                {
                    "id": q_idx,
                    "type": "mcq",
                    "topic": fact["topic"],
                    "question": prompt,
                    "options": options,
                    "correct_answer": answer,
                    "explanation": f"{fact['statement']} (Source: {fact['source']}, p.{fact['page']})",
                    "source": fact["source"],
                }
            )
        return questions

    def generate_subjective_quiz(
        self,
        topic: str = "All",
        num_questions: int = 3,
    ) -> list[dict[str, Any]]:
        """Generate open-ended conceptual questions with reference answers & key rubric terms."""
        facts = self._extract_fact_pairs(topic if topic != "All" else None)
        if not facts:
            facts = self._extract_fact_pairs(None)
        if not facts:
            return []

        selected = facts[:num_questions]
        questions: list[dict[str, Any]] = []
        for idx, fact in enumerate(selected, start=1):
            rubric_terms = self._extract_keywords(fact["statement"], max_terms=5)
            questions.append(
                {
                    "id": idx,
                    "type": "subjective",
                    "topic": fact["topic"],
                    "question": f"Explain {fact['concept']} and its role in {fact['topic']}.",
                    "reference_answer": fact["statement"],
                    "rubric_concepts": rubric_terms,
                    "source": fact["source"],
                    "page": fact["page"],
                }
            )
        return questions

    def grade_subjective_answer(
        self,
        student_answer: str,
        reference_answer: str,
        rubric_concepts: list[str],
    ) -> dict[str, Any]:
        """
        Deep Learning Semantic Answer Evaluator:
        Combines dense cosine similarity (70%) + rubric concept recall (30%).
        """
        cleaned = student_answer.strip()
        if len(cleaned) < 6:
            return {
                "score": 0.0,
                "semantic_similarity": 0.0,
                "concept_coverage": 0.0,
                "matched_concepts": [],
                "missing_concepts": rubric_concepts,
                "feedback": "Answer is too brief. Try explaining the core mechanism in 1-3 complete sentences.",
            }

        vecs = self.embedder.encode([cleaned, reference_answer])
        semantic_sim = float(max(0.0, min(1.0, vecs[0] @ vecs[1])))

        low_ans = cleaned.lower()
        matched = [c for c in rubric_concepts if c.lower() in low_ans]
        missing = [c for c in rubric_concepts if c.lower() not in low_ans]
        coverage = len(matched) / len(rubric_concepts) if rubric_concepts else semantic_sim

        # Calibrated academic grading curve
        raw_score = 0.72 * min(1.0, semantic_sim / 0.78) + 0.28 * coverage
        score_pct = round(max(0.0, min(100.0, raw_score * 100.0)), 1)

        if score_pct >= 80:
            feedback = "Excellent conceptual accuracy! You captured the core idea clearly."
        elif score_pct >= 55:
            feedback = "Good understanding, though adding a few missing technical terms will make it exam-ready."
        else:
            feedback = "Needs review. Compare your explanation with the reference note and focus on the missing concepts."

        return {
            "score": score_pct,
            "semantic_similarity": round(semantic_sim * 100.0, 1),
            "concept_coverage": round(coverage * 100.0, 1),
            "matched_concepts": matched,
            "missing_concepts": missing,
            "feedback": feedback,
        }

    def generate_flashcards(self, topic: Optional[str] = None, limit: int = 8) -> list[dict[str, str]]:
        """Auto-generate concise front/back flashcards from uploaded study notes."""
        facts = self._extract_fact_pairs(topic)
        cards: list[dict[str, str]] = []
        for f in facts[:limit]:
            cards.append(
                {
                    "topic": f["topic"],
                    "front": f"What is {f['concept']}?",
                    "back": f["statement"],
                    "source_doc": f["source"],
                }
            )
        return cards
