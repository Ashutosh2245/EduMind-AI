"""
Adaptive Educational Answer Generator:
Supports 4 pedagogical teaching modes ('beginner', 'exam_ready', 'deep_technical', 'socratic'),
optional Groq LLM synthesis, and 100% local Sentence-Embedding Extractive-Abstractive synthesis.
"""

import re
from typing import Any, Optional
import numpy as np

from backend.app_config import settings
from backend.core.logger import logger
from backend.ml.embedding_engine import EmbeddingEngine
from backend.ml.neural_nlp import NLPClassificationResult


TEACHING_MODE_DESCRIPTIONS = {
    "exam_ready": "Structured definition, core mechanism, key bullet points & exam takeaways",
    "beginner": "Simple intuitive explanation with analogies and jargon-free clarity",
    "deep_technical": "Algorithmic, mathematical, and architectural depth",
    "socratic": "Guided tutor mode: hints + reflective questions to build active recall",
}


class AdaptiveAnswerGenerator:
    """Synthesize grounded, pedagogical answers from retrieved RAG chunks."""

    def __init__(self) -> None:
        self.embedder = EmbeddingEngine()
        self._groq_client = None
        if settings.GROQ_API_KEY:
            try:
                from groq import Groq

                self._groq_client = Groq(api_key=settings.GROQ_API_KEY)
            except Exception as exc:
                logger.warning("Groq client init failed (%s); using local synthesizer.", exc)

    def _synthesize_with_groq(
        self,
        query: str,
        chunks: list[dict[str, Any]],
        nlp_info: NLPClassificationResult,
        teaching_mode: str,
        history: list[dict[str, str]],
    ) -> Optional[str]:
        if self._groq_client is None:
            return None
        context_block = "\n\n".join(
            f"[Source: {c['source']}, p.{c['page']}, score={c['score']}]\n{c['text']}"
            for c in chunks[:4]
        )
        mode_guide = TEACHING_MODE_DESCRIPTIONS.get(teaching_mode, TEACHING_MODE_DESCRIPTIONS["exam_ready"])
        system_prompt = (
            "You are an expert AI Virtual Teaching Assistant. Answer strictly grounded in the provided "
            "study context, citing sources inline like (Source: filename, p.X). "
            f"Detected Student Intent: {nlp_info.intent} | Bloom Level: {nlp_info.bloom_level} | "
            f"Topic: {nlp_info.topic}. Teaching Mode: {teaching_mode} ({mode_guide}). "
            "Use clean markdown headings and bullet points."
        )
        messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
        for turn in history[-4:]:
            messages.append({"role": turn["role"], "content": turn["content"]})
        messages.append(
            {
                "role": "user",
                "content": f"Study Material Context:\n{context_block}\n\nStudent Question: {query}",
            }
        )
        try:
            resp = self._groq_client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=messages,
                temperature=0.25,
                max_tokens=750,
            )
            return resp.choices[0].message.content
        except Exception as exc:
            logger.warning("Groq inference failed (%s); falling back to local RAG synthesizer.", exc)
            return None

    def _select_salient_sentences(
        self, query: str, chunks: list[dict[str, Any]], max_sentences: int = 6
    ) -> list[tuple[str, str, int, float]]:
        """Rank sentences across top chunks by semantic query similarity minus redundancy."""
        candidates: list[tuple[str, str, int]] = []
        seen: set[str] = set()
        for ch in chunks:
            raw_sents = re.split(r"(?<=[.!?])\s+", ch["text"].replace("\n", " "))
            for s in raw_sents:
                s_clean = s.strip()
                norm = s_clean.lower()
                if len(s_clean) > 25 and norm not in seen:
                    seen.add(norm)
                    candidates.append((s_clean, ch["source"], ch["page"]))

        if not candidates:
            return []

        q_vec = self.embedder.encode([query])[0]
        s_vecs = self.embedder.encode([c[0] for c in candidates])
        sims = s_vecs @ q_vec

        selected: list[tuple[str, str, int, float]] = []
        selected_vecs: list[np.ndarray] = []
        order = np.argsort(sims)[::-1]

        for idx in order:
            sent, src, pg = candidates[int(idx)]
            score = float(sims[int(idx)])
            if selected_vecs:
                max_dup = float(np.max(np.array(selected_vecs) @ s_vecs[int(idx)]))
                if max_dup > 0.86:
                    continue
            selected.append((sent, src, pg, round(score, 3)))
            selected_vecs.append(s_vecs[int(idx)])
            if len(selected) >= max_sentences:
                break
        return selected

    def _local_pedagogical_synthesis(
        self,
        query: str,
        chunks: list[dict[str, Any]],
        nlp_info: NLPClassificationResult,
        teaching_mode: str,
    ) -> str:
        """Construct structured pedagogical responses locally from semantic sentence extraction."""
        salient = self._select_salient_sentences(nlp_info.resolved_query, chunks, max_sentences=6)
        if not salient:
            return (
                "I couldn't find strong matching evidence in your currently indexed study materials. "
                "Try uploading relevant PDF, DOCX, PPTX, or TXT notes in the **Knowledge Base** tab."
            )

        lead_sent, lead_src, lead_pg, _ = salient[0]
        supporting = salient[1:4]
        extra = salient[4:]
        primary_citation = f"`{lead_src} (p.{lead_pg})`"

        if teaching_mode == "beginner":
            lines = [
                f"### Simple Breakdown: {nlp_info.topic}",
                f"**In simple words:** {lead_sent} *(from {primary_citation})*",
                "",
                "#### Step-by-Step Intuition",
            ]
            for idx, (s, src, pg, _) in enumerate(supporting, start=1):
                lines.append(f"{idx}. {s} *(Source: {src}, p.{pg})*")
            if extra:
                lines.append("")
                lines.append(f"**Why it matters:** {extra[0][0]}")
            lines.append("")
            lines.append(
                f"*Tip for you:* Try asking for a **real-world example** or switch to **Socratic Mode** to test yourself!"
            )
            return "\n".join(lines)

        if teaching_mode == "deep_technical":
            lines = [
                f"### Technical Analysis — {nlp_info.topic}",
                f"**Core Principle ({nlp_info.bloom_level} Level):** {lead_sent} *[{lead_src}, p.{lead_pg}]*",
                "",
                "#### Algorithmic & Theoretical Details",
            ]
            for s, src, pg, sim in supporting + extra:
                lines.append(f"- {s} *(Confidence: {sim:.2f} | {src}, p.{pg})*")
            lines.extend(
                [
                    "",
                    "#### Analytical Focus",
                    f"- **Detected Intent:** `{nlp_info.intent}` | **Cognitive Target:** `{nlp_info.bloom_level}`",
                    "- Pay attention to mathematical assumptions, optimization dynamics, and generalization tradeoffs.",
                ]
            )
            return "\n".join(lines)

        if teaching_mode == "socratic":
            hint = supporting[0][0] if supporting else lead_sent
            lines = [
                f"### Socratic Tutor — Let's Reason Through *{nlp_info.topic}*",
                f"Instead of giving away everything at once, let's build your understanding step by step *(Bloom level: **{nlp_info.bloom_level}**)*:",
                "",
                f"**Clue 1 (from {primary_citation}):** {lead_sent}",
                f"**Clue 2:** {hint}",
                "",
                "#### Check-in Question for You",
                f"Based on these clues, how would you explain the core mechanism behind **{query.strip('?')}** in your own words, or what happens if a key parameter/component is removed?",
                "",
                "*Reply with your attempt — I can also generate a targeted practice quiz on this topic!*",
            ]
            return "\n".join(lines)

        # Default: exam_ready
        lines = [
            f"### {nlp_info.topic} — Exam-Ready Explanation",
            f"**Core Definition / Concept:** {lead_sent} *(Source: {primary_citation})*",
            "",
            "#### Key Mechanisms & Details",
        ]
        for s, src, pg, _ in supporting:
            lines.append(f"- {s} *({src}, p.{pg})*")
        if extra:
            lines.append("")
            lines.append("#### Additional Context & Exam Takeaways")
            for s, src, pg, _ in extra:
                lines.append(f"- {s} *({src}, p.{pg})*")
        else:
            lines.extend(
                [
                    "",
                    "#### Quick Exam Takeaways",
                    f"- Focus area: **{nlp_info.topic}** (`{nlp_info.intent}` question, `{nlp_info.bloom_level}` cognitive level).",
                    "- Always support definitions with a brief mechanism or concrete formula/example in exams.",
                ]
            )
        return "\n".join(lines)

    def generate(
        self,
        query: str,
        chunks: list[dict[str, Any]],
        nlp_info: NLPClassificationResult,
        teaching_mode: str = "exam_ready",
        history: Optional[list[dict[str, str]]] = None,
    ) -> tuple[str, float, str]:
        """Return (markdown_answer, grounded_confidence, generator_backend)."""
        if not chunks:
            return (
                "No relevant passages exceeded the semantic retrieval threshold in your uploaded notes. "
                "Please upload a PDF/DOCX/PPTX/TXT document on the topic or rephrase your question.",
                0.0,
                "RAG Guardrail",
            )

        top_score = float(chunks[0].get("score", 0.0))
        llm_answer = self._synthesize_with_groq(
            query=query,
            chunks=chunks,
            nlp_info=nlp_info,
            teaching_mode=teaching_mode,
            history=history or [],
        )
        if llm_answer:
            return llm_answer, round(min(0.99, top_score + 0.15), 3), f"Groq LLM + Hybrid RAG ({settings.GROQ_MODEL})"

        local_answer = self._local_pedagogical_synthesis(
            query=query,
            chunks=chunks,
            nlp_info=nlp_info,
            teaching_mode=teaching_mode,
        )
        return local_answer, round(min(0.98, top_score + 0.1), 3), "Local Semantic RAG Synthesizer"
