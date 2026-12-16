"""
ML Personalization & Exam Readiness Engine:
Analyzes student quiz attempts, chat question topics, and SM-2 flashcard ease factors
using Scikit-Learn (linear trend regression + K-Means mastery clustering) to predict
Exam Readiness and recommend targeted study plans.
"""

from collections import defaultdict
import json
from typing import Any
import numpy as np
from sklearn.cluster import KMeans
from sklearn.linear_model import LinearRegression

from backend.db.models import ChatInteraction, Flashcard, QuizAttempt


class PersonalizationMLEngine:
    """Predict exam readiness, cluster topic mastery, and recommend study actions."""

    @staticmethod
    def analyze_student(
        quiz_attempts: list[QuizAttempt],
        chats: list[ChatInteraction],
        flashcards: list[Flashcard],
    ) -> dict[str, Any]:
        """Compute ML readiness score, per-topic mastery status, weak concepts & recommendations."""
        topic_scores: dict[str, list[float]] = defaultdict(list)
        weak_concept_counts: dict[str, int] = defaultdict(int)

        # Oldest-to-newest for trend regression
        ordered_quizzes = sorted(quiz_attempts, key=lambda q: q.created_at)
        for qa in ordered_quizzes:
            topic_scores[qa.topic].append(float(qa.accuracy))
            try:
                for wc in json.loads(qa.weak_concepts_json or "[]"):
                    weak_concept_counts[wc] += 1
            except json.JSONDecodeError:
                pass

        topic_questions: dict[str, int] = defaultdict(int)
        bloom_distribution: dict[str, int] = defaultdict(int)
        for ch in chats:
            if ch.role == "user":
                topic_questions[ch.topic] += 1
                bloom_distribution[ch.bloom_level] += 1

        topic_ease: dict[str, list[float]] = defaultdict(list)
        for fc in flashcards:
            topic_ease[fc.topic].append(float(fc.ease_factor))

        all_topics = sorted(
            set(topic_scores.keys()) | set(topic_questions.keys()) | set(topic_ease.keys())
        )

        # Build feature matrix per topic: [mean_acc, attempt_count, question_freq, mean_ease]
        topic_breakdown: list[dict[str, Any]] = []
        features: list[list[float]] = []

        for topic in all_topics:
            accs = topic_scores.get(topic, [])
            mean_acc = float(np.mean(accs)) if accs else 65.0
            attempts = len(accs)
            q_freq = topic_questions.get(topic, 0)
            ease = float(np.mean(topic_ease.get(topic, [2.5])))
            features.append([mean_acc, float(attempts), float(q_freq), ease])

            if mean_acc >= 80.0 and attempts >= 1:
                status = "Mastered"
            elif mean_acc >= 60.0:
                status = "Developing"
            else:
                status = "Needs Review"

            topic_breakdown.append(
                {
                    "topic": topic,
                    "accuracy": round(mean_acc, 1),
                    "attempts": attempts,
                    "questions_asked": q_freq,
                    "status": status,
                }
            )

        # Optional K-Means mastery clustering when >= 2 distinct feature vectors exist
        if len(features) >= 3:
            try:
                x_mat = np.array(features, dtype=float)
                distinct_rows = len(np.unique(x_mat, axis=0))
                k = min(3, distinct_rows)
                if k >= 2:
                    km = KMeans(n_clusters=k, n_init=10, random_state=42)
                    labels = km.fit_predict(x_mat)
                    cluster_means = {
                        cid: float(np.mean(x_mat[labels == cid, 0]))
                        for cid in range(k)
                        if np.any(labels == cid)
                    }
                    sorted_cids = sorted(
                        cluster_means, key=lambda c: cluster_means[c], reverse=True
                    )
                    tier_names = ["Mastered", "Developing", "Needs Review"]
                    cid_to_tier = {
                        cid: tier_names[min(idx, len(tier_names) - 1)]
                        for idx, cid in enumerate(sorted_cids)
                    }
                    for idx, item in enumerate(topic_breakdown):
                        if item["attempts"] > 0 and int(labels[idx]) in cid_to_tier:
                            item["ml_cluster"] = cid_to_tier[int(labels[idx])]
            except Exception:
                pass

        # Linear Regression trend slope over quiz attempts
        trend_slope = 0.0
        if len(ordered_quizzes) >= 2:
            y = np.array([float(q.accuracy) for q in ordered_quizzes])
            x = np.arange(len(y)).reshape(-1, 1)
            reg = LinearRegression().fit(x, y)
            trend_slope = round(float(reg.coef_[0]), 2)

        avg_accuracy = (
            round(float(np.mean([q.accuracy for q in ordered_quizzes])), 1)
            if ordered_quizzes
            else 0.0
        )
        # Readiness combines quiz accuracy, learning momentum (slope), and active engagement
        engagement_bonus = min(15.0, len(chats) * 0.8 + len(ordered_quizzes) * 2.0)
        readiness = round(
            max(15.0, min(99.0, (avg_accuracy * 0.78 if ordered_quizzes else 45.0) + engagement_bonus + max(-5.0, min(8.0, trend_slope * 1.5)))),
            1,
        )

        weak_topics = [
            t["topic"] for t in sorted(topic_breakdown, key=lambda x: x["accuracy"]) if t["accuracy"] < 75.0
        ][:3]
        top_weak_concepts = [
            c for c, _ in sorted(weak_concept_counts.items(), key=lambda x: x[1], reverse=True)
        ][:5]

        recommendations: list[dict[str, str]] = []
        for wt in weak_topics:
            recommendations.append(
                {
                    "title": f"Revise {wt}",
                    "reason": "Quiz accuracy is below 75% — review core concepts and attempt a 5-question medium quiz.",
                    "action_type": "quiz",
                    "target_topic": wt,
                }
            )
        if not recommendations:
            recommendations.append(
                {
                    "title": "Challenge Yourself in Socratic Mode",
                    "reason": "Your current accuracy is strong! Switch the AI Tutor to Socratic or Deep Technical mode.",
                    "action_type": "chat",
                    "target_topic": all_topics[0] if all_topics else "Deep Learning & Neural Networks",
                }
            )
        if flashcards:
            recommendations.append(
                {
                    "title": "Complete SM-2 Spaced Repetition Cards",
                    "reason": f"You have {len(flashcards)} flashcards scheduled for long-term retention.",
                    "action_type": "flashcards",
                    "target_topic": "Spaced Repetition",
                }
            )

        return {
            "exam_readiness_score": readiness,
            "average_accuracy": avg_accuracy,
            "learning_trend_slope": trend_slope,
            "total_quizzes": len(ordered_quizzes),
            "total_questions_asked": sum(topic_questions.values()),
            "topic_breakdown": topic_breakdown,
            "weak_topics": weak_topics,
            "weak_concepts": top_weak_concepts,
            "bloom_distribution": dict(bloom_distribution),
            "recommendations": recommendations,
        }
