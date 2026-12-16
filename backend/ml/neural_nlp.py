"""
Deep Learning NLP Module:
1. PyTorch Multi-Task Neural Network (NeuralIntentBloomNet) classifying both
   Student Question Intent and Bloom's Taxonomy Cognitive Level.
2. Zero-Shot / Embedding-based Topic Detection.
3. Multi-Turn Context Resolver for follow-up questions.
4. Sentence-level Semantic Evidence Locator.
"""

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any, Optional
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

from backend.app_config import settings
from backend.core.logger import logger
from backend.ml.embedding_engine import EmbeddingEngine


INTENT_LABELS = [
    "definition",
    "explanation",
    "comparison",
    "example_request",
    "numerical_problem",
    "summary",
    "exam_prep",
    "follow_up",
]

BLOOM_LABELS = [
    "Remember",
    "Understand",
    "Apply",
    "Analyze",
    "Evaluate",
]

# Curated multi-task academic utterances: (text, intent, bloom_level)
TRAINING_CORPUS: list[tuple[str, str, str]] = [
    ("What is backpropagation in neural networks?", "definition", "Remember"),
    ("Define gradient descent", "definition", "Remember"),
    ("What does overfitting mean?", "definition", "Remember"),
    ("What is a convolutional neural network?", "definition", "Remember"),
    ("Define precision and recall", "definition", "Remember"),
    ("What is self-attention in transformers?", "definition", "Remember"),
    ("State the formula for scaled dot product attention", "definition", "Remember"),
    ("What is K-Means clustering?", "definition", "Remember"),
    ("Define F1 score", "definition", "Remember"),
    ("What is retrieval augmented generation?", "definition", "Remember"),
    ("How does backpropagation update neural network weights?", "explanation", "Understand"),
    ("Explain why we use ReLU activation instead of sigmoid", "explanation", "Understand"),
    ("Why does dropout prevent overfitting?", "explanation", "Understand"),
    ("How does multi-head attention work in transformers?", "explanation", "Understand"),
    ("Explain the bias variance tradeoff intuitively", "explanation", "Understand"),
    ("Why do we divide by sqrt(dk) in attention?", "explanation", "Understand"),
    ("How does FAISS retrieve similar embeddings quickly?", "explanation", "Understand"),
    ("Explain how random forests reduce variance", "explanation", "Understand"),
    ("Why is cross validation important?", "explanation", "Understand"),
    ("How does batch normalization stabilize training?", "explanation", "Understand"),
    ("Compare CNN vs Transformer architectures", "comparison", "Analyze"),
    ("What is the difference between bagging and boosting?", "comparison", "Analyze"),
    ("Compare precision vs recall with tradeoffs", "comparison", "Analyze"),
    ("Difference between L1 and L2 regularization", "comparison", "Analyze"),
    ("Compare supervised and unsupervised learning", "comparison", "Analyze"),
    ("Linear regression vs logistic regression differences", "comparison", "Analyze"),
    ("Compare dense retrieval with TF-IDF lexical search", "comparison", "Analyze"),
    ("Contrast gradient descent and AdamW optimizer", "comparison", "Analyze"),
    ("Which is better for imbalanced data: accuracy or F1 score?", "comparison", "Evaluate"),
    ("Evaluate pros and cons of RAG vs fine-tuning", "comparison", "Evaluate"),
    ("Give me a real-world example of overfitting", "example_request", "Understand"),
    ("Show an example of gradient descent step by step", "example_request", "Apply"),
    ("Give an intuitive analogy for attention mechanism", "example_request", "Understand"),
    ("Example of precision and recall on spam detection", "example_request", "Apply"),
    ("Provide a practical example of decision tree splitting", "example_request", "Apply"),
    ("Illustrate how RAG retrieves chunks with an example", "example_request", "Understand"),
    ("Give a simple example of K-Means clustering", "example_request", "Understand"),
    ("Show an example of cosine similarity calculation", "example_request", "Apply"),
    ("Calculate precision and recall if TP=40 FP=10 FN=20", "numerical_problem", "Apply"),
    ("Compute the F1 score when precision is 0.8 and recall is 0.5", "numerical_problem", "Apply"),
    ("Solve one step of gradient descent with learning rate 0.1", "numerical_problem", "Apply"),
    ("How do you calculate entropy for a binary split?", "numerical_problem", "Apply"),
    ("Compute dot product attention weights for two vectors", "numerical_problem", "Apply"),
    ("Calculate MSE for predictions [2, 4] and targets [3, 5]", "numerical_problem", "Apply"),
    ("How many parameters are in a dense layer of 128 to 64 units?", "numerical_problem", "Apply"),
    ("Summarize the transformer architecture notes", "summary", "Understand"),
    ("Give me a quick recap of supervised learning", "summary", "Remember"),
    ("Summarize key points of neural network regularization", "summary", "Understand"),
    ("TLDR of retrieval augmented generation", "summary", "Remember"),
    ("Provide bullet point revision notes on model evaluation", "summary", "Remember"),
    ("Summarize CNN layers in 5 points", "summary", "Understand"),
    ("What are the most important exam questions from neural networks?", "exam_prep", "Evaluate"),
    ("Quiz me on backpropagation and gradient descent", "exam_prep", "Apply"),
    ("How is bias variance tradeoff asked in viva or exams?", "exam_prep", "Evaluate"),
    ("Test my understanding of transformers", "exam_prep", "Evaluate"),
    ("Give me revision questions for machine learning", "exam_prep", "Apply"),
    ("What key formulas should I memorize for the exam?", "exam_prep", "Remember"),
    ("Explain that more simply", "follow_up", "Understand"),
    ("Can you elaborate on the second point?", "follow_up", "Understand"),
    ("Why does that happen?", "follow_up", "Analyze"),
    ("Give an example for this", "follow_up", "Apply"),
    ("How is it different from the previous concept?", "follow_up", "Analyze"),
    ("Tell me more about it", "follow_up", "Understand"),
]


class NeuralIntentBloomNet(nn.Module):
    """
    Multi-Task PyTorch Neural Classifier over dense sentence embeddings.
    Predicts both student question intent and Bloom's cognitive taxonomy level.
    """

    def __init__(self, input_dim: int, num_intents: int, num_bloom: int) -> None:
        super().__init__()
        self.trunk = nn.Sequential(
            nn.Linear(input_dim, 160),
            nn.LayerNorm(160),
            nn.GELU(),
            nn.Dropout(0.1),
            nn.Linear(160, 80),
            nn.LayerNorm(80),
            nn.GELU(),
        )
        self.intent_head = nn.Linear(80, num_intents)
        self.bloom_head = nn.Linear(80, num_bloom)

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        hidden = self.trunk(x)
        return self.intent_head(hidden), self.bloom_head(hidden)


@dataclass
class NLPClassificationResult:
    """Structured predictions from the PyTorch NLP classifier & topic detector."""

    intent: str
    intent_confidence: float
    bloom_level: str
    bloom_confidence: float
    topic: str
    topic_confidence: float
    resolved_query: str
    model_info: dict[str, Any]


class NeuralNLPEngine:
    """Trains/loads NeuralIntentBloomNet and provides semantic topic & evidence analysis."""

    _instance: Optional["NeuralNLPEngine"] = None

    def __new__(cls) -> "NeuralNLPEngine":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if self._initialized:
            return
        self.embedder = EmbeddingEngine()
        self.device = torch.device(settings.device)
        self.weights_path: Path = settings.MODEL_ARTIFACTS_DIR / "neural_intent_bloom.pt"
        self.model = NeuralIntentBloomNet(
            input_dim=self.embedder.dimension,
            num_intents=len(INTENT_LABELS),
            num_bloom=len(BLOOM_LABELS),
        ).to(self.device)
        self.train_metrics: dict[str, Any] = {}
        self._load_or_train()
        self._initialized = True

    def _load_or_train(self) -> None:
        if self.weights_path.exists():
            try:
                ckpt = torch.load(self.weights_path, map_location=self.device, weights_only=False)
                if ckpt.get("input_dim") == self.embedder.dimension:
                    self.model.load_state_dict(ckpt["state_dict"])
                    self.model.eval()
                    self.train_metrics = ckpt.get("metrics", {})
                    logger.info(
                        "Loaded NeuralIntentBloomNet checkpoint (intent_acc=%.2f%%).",
                        self.train_metrics.get("intent_accuracy", 0.0) * 100,
                    )
                    return
            except Exception as exc:
                logger.warning("Failed loading PyTorch intent checkpoint (%s); retraining.", exc)

        self.train_model()

    def train_model(self, epochs: int = 90) -> dict[str, Any]:
        """Train the dual-head PyTorch classifier on the embedded academic dataset."""
        torch.manual_seed(42)
        texts = [t for t, _, _ in TRAINING_CORPUS]
        y_intent = torch.tensor([INTENT_LABELS.index(i) for _, i, _ in TRAINING_CORPUS], dtype=torch.long)
        y_bloom = torch.tensor([BLOOM_LABELS.index(b) for _, _, b in TRAINING_CORPUS], dtype=torch.long)

        x_np = self.embedder.encode(texts)
        x_tensor = torch.from_numpy(x_np).float()

        dataset = TensorDataset(x_tensor, y_intent, y_bloom)
        loader = DataLoader(dataset, batch_size=16, shuffle=True)

        self.model = NeuralIntentBloomNet(
            input_dim=self.embedder.dimension,
            num_intents=len(INTENT_LABELS),
            num_bloom=len(BLOOM_LABELS),
        ).to(self.device)

        optimizer = torch.optim.AdamW(self.model.parameters(), lr=8e-3, weight_decay=5e-3)
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)
        criterion = nn.CrossEntropyLoss()

        self.model.train()
        final_loss = 0.0
        for _ in range(epochs):
            epoch_loss = 0.0
            for bx, bi, bb in loader:
                bx, bi, bb = bx.to(self.device), bi.to(self.device), bb.to(self.device)
                optimizer.zero_grad()
                logits_i, logits_b = self.model(bx)
                loss = criterion(logits_i, bi) + 0.9 * criterion(logits_b, bb)
                loss.backward()
                optimizer.step()
                epoch_loss += float(loss.item())
            scheduler.step()
            final_loss = epoch_loss / max(1, len(loader))

        self.model.eval()
        with torch.no_grad():
            logits_i, logits_b = self.model(x_tensor.to(self.device))
            intent_acc = float((logits_i.argmax(dim=1).cpu() == y_intent).float().mean().item())
            bloom_acc = float((logits_b.argmax(dim=1).cpu() == y_bloom).float().mean().item())

        self.train_metrics = {
            "architecture": "PyTorch Multi-Task MLP (LayerNorm + GELU + Dual Heads)",
            "input_dim": self.embedder.dimension,
            "samples": len(TRAINING_CORPUS),
            "epochs": epochs,
            "final_loss": round(final_loss, 4),
            "intent_accuracy": round(intent_acc, 4),
            "bloom_accuracy": round(bloom_acc, 4),
            "encoder_backend": self.embedder.backend_mode,
        }
        torch.save(
            {
                "input_dim": self.embedder.dimension,
                "state_dict": self.model.state_dict(),
                "metrics": self.train_metrics,
            },
            self.weights_path,
        )
        logger.info(
            "Trained NeuralIntentBloomNet (intent_acc=%.1f%%, bloom_acc=%.1f%%).",
            intent_acc * 100,
            bloom_acc * 100,
        )
        return self.train_metrics

    @staticmethod
    def resolve_follow_up(query: str, history: list[dict[str, str]]) -> str:
        """Rewrite ambiguous follow-up queries using the previous conversation turn."""
        if not history:
            return query
        follow_up_markers = (
            "it", "that", "this", "they", "them", "more", "elaborate", "simpler", "again", "example"
        )
        tokens = re.findall(r"\b\w+\b", query.lower())
        is_short_followup = len(tokens) <= 8 and any(m in tokens for m in follow_up_markers)
        if not is_short_followup:
            return query

        last_user = next((m["content"] for m in reversed(history) if m.get("role") == "user"), "")
        if not last_user:
            return query
        return f"{query} (Context from previous question: {last_user})"

    def detect_topic(self, query: str, available_topics: list[str]) -> tuple[str, float]:
        """Semantic cosine similarity topic detection across syllabus + indexed document topics."""
        candidates = list(
            dict.fromkeys(
                available_topics
                + [
                    "Neural Networks & Backpropagation",
                    "Transformers & Self-Attention",
                    "Retrieval-Augmented Generation (RAG) & FAISS",
                    "Supervised Machine Learning & Evaluation",
                    "Unsupervised Learning & Clustering",
                    "Convolutional Neural Networks (CNNs)",
                ]
            )
        )
        q_vec = self.embedder.encode([query])[0]
        t_vecs = self.embedder.encode(candidates)
        sims = t_vecs @ q_vec
        best_idx = int(np.argmax(sims))
        return candidates[best_idx], round(float(max(0.0, sims[best_idx])), 4)

    def classify(
        self,
        query: str,
        history: Optional[list[dict[str, str]]] = None,
        available_topics: Optional[list[str]] = None,
    ) -> NLPClassificationResult:
        """Run multi-task PyTorch inference + context resolution + semantic topic detection."""
        resolved = self.resolve_follow_up(query, history or [])
        vec = self.embedder.encode([query])
        tensor_x = torch.from_numpy(vec).float().to(self.device)

        self.model.eval()
        with torch.no_grad():
            logits_i, logits_b = self.model(tensor_x)
            probs_i = torch.softmax(logits_i, dim=1)[0].cpu().numpy()
            probs_b = torch.softmax(logits_b, dim=1)[0].cpu().numpy()

        i_idx = int(np.argmax(probs_i))
        b_idx = int(np.argmax(probs_b))
        topic, topic_conf = self.detect_topic(resolved, available_topics or [])

        return NLPClassificationResult(
            intent=INTENT_LABELS[i_idx],
            intent_confidence=round(float(probs_i[i_idx]), 4),
            bloom_level=BLOOM_LABELS[b_idx],
            bloom_confidence=round(float(probs_b[b_idx]), 4),
            topic=topic,
            topic_confidence=topic_conf,
            resolved_query=resolved,
            model_info=self.train_metrics,
        )

    def highlight_best_evidence(self, query: str, chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """
        Compute sentence-level semantic similarity inside retrieved chunks so the UI
        can highlight exact evidence spans with confidence scores.
        """
        if not chunks:
            return []
        q_vec = self.embedder.encode([query])[0]
        enriched: list[dict[str, Any]] = []
        for ch in chunks:
            sentences = [
                s.strip()
                for s in re.split(r"(?<=[.!?])\s+", ch["text"].replace("\n", " "))
                if len(s.strip()) > 20
            ]
            best_sentence = ch["text"][:220]
            evidence_score = ch.get("score", 0.0)
            if sentences:
                s_vecs = self.embedder.encode(sentences)
                sims = s_vecs @ q_vec
                best_i = int(np.argmax(sims))
                best_sentence = sentences[best_i]
                evidence_score = round(float(max(0.0, sims[best_i])), 4)
            enriched.append(
                {
                    **ch,
                    "best_evidence": best_sentence,
                    "evidence_score": evidence_score,
                }
            )
        return enriched
