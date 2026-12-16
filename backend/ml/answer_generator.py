"""
Adaptive Educational Answer Generator:
Supports 4 pedagogical teaching modes ('beginner', 'exam_ready', 'deep_technical', 'socratic'),
2 explanation languages ('english', 'hinglish'), curated real-life analogies,
optional Groq LLM synthesis, and 100% local Sentence-Embedding RAG synthesis.
"""

import re
from typing import Any, Optional
import numpy as np

from backend.app_config import settings
from backend.core.logger import logger
from backend.ml.embedding_engine import EmbeddingEngine
from backend.ml.neural_nlp import NLPClassificationResult


TEACHING_MODE_DESCRIPTIONS = {
    "exam_ready": "Structured definition, core mechanism, key bullet points, real-life example & exam takeaways",
    "beginner": "Simple intuitive explanation with real-life analogies and jargon-free clarity",
    "deep_technical": "Algorithmic, mathematical, and architectural depth with intuition",
    "socratic": "Guided tutor mode: hints + reflective questions to build active recall",
}

REAL_LIFE_ANALOGIES: list[tuple[tuple[str, ...], str, str]] = [
    (
        ("backpropagation", "chain rule", "gradient"),
        "Imagine shooting basketballs blindfolded: a coach tells you how far left/right you missed (loss), and you adjust your shoulder, elbow, and wrist angles backward one joint at a time (chain rule) until you sink the shot.",
        "Socho aap cricket bowling practice kar rahe ho aur ball wide chali gayi (loss). Coach batata hai ki galti kitni hui, aur aap peeche se wrist, elbow aur run-up step-by-step adjust karte ho (chain rule) taaki agli ball exact stump par pade!",
    ),
    (
        ("overfitting", "regularization", "dropout"),
        "Overfitting is like memorizing every word of last year's question paper without understanding the concepts — you score 100% on mock tests from that exact paper, but struggle when new exam questions appear.",
        "Overfitting bilkul aisa hai jaise kisi student ne sirf pichle saal ke 10 questions ratta maar liye bina concept samjhe. Ghar ke test mein 100/100 aayenge, par final exam mein thoda sa twisted question aate hi atak jayega! Dropout aur Regularization ratta rok kar asli concept sikhate hain.",
    ),
    (
        ("attention", "transformer", "self-attention", "query", "key", "value"),
        "Self-Attention is like reading a mystery novel and using a highlighter to connect pronouns like 'she' back to the exact character name introduced two pages earlier, ignoring filler words.",
        "Self-Attention bilkul exam revision mein highlighter chalane jaisa hai: jab aap padhte ho 'Usne usko pen diya', toh aapka dimaag turant highlight karta hai ki 'Usne' ka matlab Rahul hai aur 'pen' main keyword hai — baaki filler words par kam focus jaata hai.",
    ),
    (
        ("rag", "retrieval", "faiss", "vector", "embedding"),
        "RAG is like taking an open-book exam: instead of guessing a formula from memory, you look up the exact textbook page via the index first and write your answer grounded in that page.",
        "RAG bilkul **Open-Book Exam** jaisa hai! Hawa mein tukka maarne (hallucination) ke bajaye, pehle aap apni notebook ke index (FAISS) se exact page nikaalte ho aur phir usi verified content ko padh kar bilkul sahi answer likhte ho.",
    ),
    (
        ("cnn", "convolutional", "pooling"),
        "A CNN recognizes a face the way a sketch artist works: first spotting simple edges and curves, then combining them into eyes and noses, and finally recognizing the full person regardless of position.",
        "CNN kisi photo ko pehchanne mein sketch artist jaisa kaam karta hai: pehli layer sirf lines aur edges dekhti hai, agli layers unhe jod kar aankh-naak banati hain, aur pooling extra size kam karke main features safe rakhti hai chahe face thoda left ya right ho.",
    ),
    (
        ("decision tree", "random forest", "boosting", "xgboost", "bagging"),
        "A Decision Tree is like playing '20 Questions' (yes/no splits). A Random Forest asks 100 independent friends and takes a majority vote, while Boosting has each tutor focus specifically on the mistakes the previous tutor made.",
        "Decision Tree bilkul **Akinator / 20 Questions game** jaisa hai (Yes/No sawal pooch kar answer tak pahunchna). Random Forest mein 100 doston se alag-alag vote lekar majority decision lete hain, aur Boosting mein har naya dost pichle dost ki galtiyon ko sudharne par focus karta hai!",
    ),
    (
        ("precision", "recall", "f1", "accuracy"),
        "In a spam filter, Precision means 'when I mark an email as spam, how often am I right?' while Recall means 'out of all real spam emails, how many did I catch?'",
        "Maan lo hospital mein cancer test ho raha hai: **Recall** matlab jitne asli patients hain unmein se kitno ko humne pakda (koi bimaar chhootna nahi chahiye!), aur **Precision** matlab jinhe humne positive bola unmein se sach mein kitne positive hain (faltu tension kam).",
    ),
    (
        ("k-means", "clustering", "unsupervised"),
        "K-Means clustering is like organizing college freshers into k hobby clubs without labels: you pick k hangout spots, everyone joins the closest spot, and each spot shifts to the center of its group.",
        "K-Means bilkul college fresher party mein groups banane jaisa hai: aap 3 tables laga dete ho, har student apni pasand ke sabse close table par chala jaata hai, aur phir har table apne group ke beech (centroid) mein shift ho jaata hai!",
    ),
    (
        ("regression", "linear", "logistic", "mse"),
        "Linear Regression predicts a continuous number like house price from square footage, whereas Logistic Regression predicts a probability (0 to 1) like whether a student will pass or fail.",
        "Linear Regression se aap exact number predict karte ho — jaise ghar ka size dekh kar rent kitna hoga (`₹15,000`). Logistic Regression probability batata hai (`0` se `1` ke beech) — jaise padhai ke ghante dekh kar exam pass hone ke kitne % chances hain!",
    ),
]


class AdaptiveAnswerGenerator:
    """Synthesize grounded, pedagogical answers in English or Hinglish with real-life examples."""

    def __init__(self) -> None:
        self.embedder = EmbeddingEngine()
        self._groq_client = None
        if settings.GROQ_API_KEY:
            try:
                from groq import Groq

                self._groq_client = Groq(api_key=settings.GROQ_API_KEY)
            except Exception as exc:
                logger.warning("Groq client init failed (%s); using local synthesizer.", exc)

    @staticmethod
    def _pick_real_life_analogy(query: str, topic: str, language: str) -> str:
        """Select the closest domain real-life analogy in English or Hinglish."""
        combined = f"{query} {topic}".lower()
        best_en = (
            "Think of this concept like learning to cook a recipe: first you follow the exact notes/ingredients, "
            "taste the output, and adjust step-by-step until the result is consistent on new dishes too."
        )
        best_hi = (
            "Isko aise samjho jaise bike chalana seekhna: pehle aap rules aur balance samajhte ho, "
            "thodi galtiyan hoti hain, aur practice ke baad nayi road par bhi bina dekhe smoothly chala lete ho."
        )
        for keywords, en_text, hi_text in REAL_LIFE_ANALOGIES:
            if any(kw in combined for kw in keywords):
                best_en, best_hi = en_text, hi_text
                break
        return best_hi if language == "hinglish" else best_en

    def _synthesize_with_groq(
        self,
        query: str,
        chunks: list[dict[str, Any]],
        nlp_info: NLPClassificationResult,
        teaching_mode: str,
        language: str,
        history: list[dict[str, str]],
    ) -> Optional[str]:
        if self._groq_client is None:
            return None
        context_block = "\n\n".join(
            f"[Source: {c['source']}, p.{c['page']}, score={c['score']}]\n{c['text']}"
            for c in chunks[:4]
        )
        mode_guide = TEACHING_MODE_DESCRIPTIONS.get(teaching_mode, TEACHING_MODE_DESCRIPTIONS["exam_ready"])
        lang_instruction = (
            "Respond in natural, friendly HINGLISH (conversational Hindi written in Roman English script mixed with standard technical English terms, e.g. 'Backpropagation ek aisa algorithm hai jo...'). "
            "Always include a dedicated '### Real-Life Example (Asli Zindagi Se)' section with a relatable everyday analogy."
            if language == "hinglish"
            else "Respond in clear academic English and always include a '#### Real-Life Example' section with a concrete everyday analogy."
        )
        system_prompt = (
            "You are an expert AI Virtual Teaching Assistant. Answer strictly grounded in the provided "
            "study context, citing sources inline like (Source: filename, p.X). "
            f"Detected Student Intent: {nlp_info.intent} | Bloom Level: {nlp_info.bloom_level} | "
            f"Topic: {nlp_info.topic}. Teaching Mode: {teaching_mode} ({mode_guide}). "
            f"{lang_instruction} Use clean markdown headings and bullet points."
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
                max_tokens=850,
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
        language: str,
    ) -> str:
        """Construct structured pedagogical responses locally in English or Hinglish with real-life examples."""
        salient = self._select_salient_sentences(nlp_info.resolved_query, chunks, max_sentences=6)
        if not salient:
            if language == "hinglish":
                return (
                    "Aapke uploaded study notes mein is topic se match karta hua clear content nahi mila. "
                    "**Knowledge Base** tab mein apni PDF/DOCX/PPTX notes upload karein ya sawal thoda clear likhein."
                )
            return (
                "I couldn't find strong matching evidence in your currently indexed study materials. "
                "Try uploading relevant PDF, DOCX, PPTX, or TXT notes in the **Knowledge Base** tab."
            )

        lead_sent, lead_src, lead_pg, _ = salient[0]
        supporting = salient[1:4]
        extra = salient[4:]
        primary_citation = f"`{lead_src} (p.{lead_pg})`"
        analogy = self._pick_real_life_analogy(query, nlp_info.topic, language)

        if language == "hinglish":
            if teaching_mode == "socratic":
                hint = supporting[0][0] if supporting else lead_sent
                return "\n".join(
                    [
                        f"### Socratic Tutor (Hinglish) — Chalo *{nlp_info.topic}* Khud Samjhein",
                        f"Seedha answer ratne ke bajaye, chalo step-by-step dimaag lagate hain *(Bloom level: **{nlp_info.bloom_level}**)*:",
                        "",
                        f"- **Hint 1 ({primary_citation}):** {lead_sent}",
                        f"- **Hint 2:** {hint}",
                        "",
                        "#### Real-Life Example (Asli Zindagi Se)",
                        analogy,
                        "",
                        "#### Ab Aapki Baari (Check-in Question)",
                        f"In clues aur example ke basis par batao: **{query.strip('?')}** ka main logic apne shabdon mein kaise kaam karta hai?",
                        "",
                        "*Apna jawab likh kar bhejo — ya Quiz Arena / Smart Quiz mein practice karo!*",
                    ]
                )

            if teaching_mode == "deep_technical":
                lines = [
                    f"### Technical Breakdown (Hinglish) — {nlp_info.topic}",
                    f"**Asli Core Concept ({nlp_info.bloom_level} Level):** {lead_sent} *[{lead_src}, p.{lead_pg}]*",
                    "",
                    "#### Technical Points (Notes Se Grounded)",
                ]
                for s, src, pg, sim in supporting + extra:
                    lines.append(f"- {s} *(Match: {sim:.2f} | {src}, p.{pg})*")
                lines.extend(
                    [
                        "",
                        "#### Real-Life Example (Intuition Samajhne Ke Liye)",
                        analogy,
                        "",
                        "#### Exam & Viva Focus",
                        f"- **Intent:** `{nlp_info.intent}` | **Bloom Level:** `{nlp_info.bloom_level}`",
                        "- Viva mein definition ke saath formula, tradeoff, aur upar wala real-life example zaroor mention karein.",
                    ]
                )
                return "\n".join(lines)

            # beginner or exam_ready in Hinglish
            title = (
                f"### Aasaan Hinglish Samjhaav: {nlp_info.topic}"
                if teaching_mode == "beginner"
                else f"### {nlp_info.topic} — Exam-Ready Hinglish Notes"
            )
            lines = [
                title,
                f"**Seedhi Bhasha Mein:** {lead_sent} *(Source: {primary_citation})*",
                "",
                "#### Real-Life Example (Asli Zindagi Se)",
                analogy,
                "",
                "#### Step-by-Step Kaise Kaam Karta Hai",
            ]
            for idx, (s, src, pg, _) in enumerate(supporting, start=1):
                lines.append(f"{idx}. {s} *({src}, p.{pg})*")
            if extra:
                lines.append("")
                lines.append("#### Yaad Rakhne Wale Exam Points")
                for s, src, pg, _ in extra:
                    lines.append(f"- {s} *({src}, p.{pg})*")
            else:
                lines.extend(
                    [
                        "",
                        "#### Quick Exam Tip",
                        f"- Yeh `{nlp_info.intent}` type ka question hai (`{nlp_info.bloom_level}` level). Answer mein pehle definition, phir 3 bullet points, aur aakhir mein real-life example likhna best rehta hai!",
                    ]
                )
            return "\n".join(lines)

        # ENGLISH MODES
        if teaching_mode == "beginner":
            lines = [
                f"### Simple Breakdown: {nlp_info.topic}",
                f"**In simple words:** {lead_sent} *(from {primary_citation})*",
                "",
                "#### Real-Life Example",
                analogy,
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
                "*Tip:* Try switching to **Hinglish** or **Socratic Mode** anytime to reinforce your understanding!"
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
                    "#### Intuition & Real-Life Analogy",
                    analogy,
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
                "#### Real-Life Analogy Clue",
                analogy,
                "",
                "#### Check-in Question for You",
                f"Based on these clues, how would you explain the core mechanism behind **{query.strip('?')}** in your own words, or what happens if a key parameter/component is removed?",
                "",
                "*Reply with your attempt — I can also generate a targeted practice quiz on this topic!*",
            ]
            return "\n".join(lines)

        # Default: exam_ready (English)
        lines = [
            f"### {nlp_info.topic} — Exam-Ready Explanation",
            f"**Core Definition / Concept:** {lead_sent} *(Source: {primary_citation})*",
            "",
            "#### Key Mechanisms & Details",
        ]
        for s, src, pg, _ in supporting:
            lines.append(f"- {s} *({src}, p.{pg})*")
        lines.extend(["", "#### Real-Life Example", analogy])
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
                    "- Always support definitions with a brief mechanism and real-life example in exams.",
                ]
            )
        return "\n".join(lines)

    def generate(
        self,
        query: str,
        chunks: list[dict[str, Any]],
        nlp_info: NLPClassificationResult,
        teaching_mode: str = "exam_ready",
        language: str = "english",
        history: Optional[list[dict[str, str]]] = None,
    ) -> tuple[str, float, str]:
        """Return (markdown_answer, grounded_confidence, generator_backend)."""
        if not chunks:
            msg = (
                "Aapki uploaded notes mein is question se related clear passage nahi mila. "
                "Please **Knowledge Base** tab mein topic ki PDF/DOCX/TXT upload karein."
                if language == "hinglish"
                else "No relevant passages exceeded the semantic retrieval threshold in your uploaded notes. "
                "Please upload a PDF/DOCX/PPTX/TXT document on the topic or rephrase your question."
            )
            return msg, 0.0, "RAG Guardrail"

        top_score = float(chunks[0].get("score", 0.0))
        llm_answer = self._synthesize_with_groq(
            query=query,
            chunks=chunks,
            nlp_info=nlp_info,
            teaching_mode=teaching_mode,
            language=language,
            history=history or [],
        )
        if llm_answer:
            return llm_answer, round(min(0.99, top_score + 0.15), 3), f"Groq LLM + Hybrid RAG ({settings.GROQ_MODEL})"

        local_answer = self._local_pedagogical_synthesis(
            query=query,
            chunks=chunks,
            nlp_info=nlp_info,
            teaching_mode=teaching_mode,
            language=language,
        )
        return local_answer, round(min(0.98, top_score + 0.1), 3), f"Local Semantic RAG ({language.title()})"
