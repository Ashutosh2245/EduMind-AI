"""Multi-format study material ingestion, chunking, readability, and starter corpus."""

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any
import pymupdf  # PyMuPDF
from docx import Document as DocxDocument
from pptx import Presentation
from sklearn.feature_extraction.text import TfidfVectorizer
import numpy as np

from backend.core.exceptions import DocumentProcessingError
from backend.core.logger import logger


@dataclass
class TextChunk:
    """A single semantically chunked passage with source provenance."""

    chunk_id: str
    text: str
    source: str
    page: int
    topic: str
    word_count: int


@dataclass
class DocumentAnalysis:
    """Extracted document content paired with NLP readability & topic analytics."""

    filename: str
    file_type: str
    page_count: int
    word_count: int
    readability_score: float
    difficulty_label: str
    topics: list[str]
    keywords: list[str]
    summary: str
    chunks: list[TextChunk]


BUILTIN_STUDY_NOTES: dict[str, dict[str, Any]] = {
    "ML_and_Deep_Learning_Core_Notes.txt": {
        "topic": "Deep Learning & Neural Networks",
        "pages": [
            (
                1,
                "Artificial Neural Networks and Backpropagation\n"
                "A neural network is a computational model inspired by biological neurons, "
                "composed of interconnected layers of weights and biases. Each neuron computes "
                "a weighted sum z = Wx + b followed by a non-linear activation function such as "
                "ReLU, GELU, Sigmoid, or Tanh. Non-linear activations allow multi-layer perceptrons "
                "to approximate complex non-linear decision boundaries.\n"
                "Backpropagation is the core optimization algorithm used to train neural networks. "
                "It applies the chain rule of calculus backward from the loss function to compute "
                "gradients of the loss with respect to every weight parameter. Gradient Descent, "
                "SGD with Momentum, and AdamW then update weights in the opposite direction of "
                "the gradient to minimize training loss.\n"
                "Regularization techniques such as Dropout, L2 Weight Decay, Batch Normalization, "
                "and Early Stopping prevent overfitting, which occurs when a model memorizes "
                "training noise instead of generalizing to unseen test data.",
            ),
            (
                2,
                "Convolutional Neural Networks and Transformers\n"
                "Convolutional Neural Networks (CNNs) extract spatial hierarchies from images using "
                "learnable convolution filters, pooling layers, and translation-invariant feature maps. "
                "Transformers replaced sequential RNNs by introducing Self-Attention, which computes "
                "Query, Key, and Value projections to model pairwise token relationships across an "
                "entire sequence in parallel.\n"
                "Scaled Dot-Product Attention computes Attention(Q, K, V) = softmax(QK^T / sqrt(d_k))V. "
                "Multi-Head Attention allows the model to attend to syntactic and semantic patterns "
                "simultaneously across different representation subspaces.\n"
                "Pretrained Transformer encoders like BERT and Sentence-BERT generate dense contextual "
                "embeddings ideal for semantic search, intent classification, and text similarity.",
            ),
            (
                3,
                "Retrieval-Augmented Generation (RAG) and Vector Databases\n"
                "Retrieval-Augmented Generation (RAG) grounds language model responses in external "
                "verified knowledge bases rather than relying solely on parametric memory. First, "
                "documents are split into overlapping chunks and encoded into dense vectors using "
                "Sentence Transformers. Vector stores like FAISS perform fast approximate or exact "
                "inner-product similarity search to retrieve top-k relevant passages.\n"
                "Hybrid Retrieval combines dense semantic embeddings with sparse lexical TF-IDF or "
                "BM25 scoring via Reciprocal Rank Fusion (RRF), improving recall on exact technical "
                "terms, acronyms, and formulas while preserving conceptual matching.",
            ),
        ],
    },
    "Supervised_ML_and_Evaluation.txt": {
        "topic": "Supervised Machine Learning",
        "pages": [
            (
                1,
                "Linear Regression, Logistic Regression, and Decision Trees\n"
                "Supervised learning trains models on labeled input-output pairs. Linear Regression "
                "predicts continuous targets by minimizing Mean Squared Error (MSE), while Logistic "
                "Regression predicts class probabilities using the sigmoid function and binary "
                "cross-entropy loss.\n"
                "Decision Trees recursively partition feature space using impurity metrics like Gini "
                "Impurity or Information Gain (Entropy). Ensemble methods like Random Forests use "
                "bagging across decorrelated trees to reduce variance, whereas Gradient Boosting "
                "and XGBoost sequentially fit trees to residual errors to reduce bias.",
            ),
            (
                2,
                "Model Evaluation, Bias-Variance Tradeoff, and Clustering\n"
                "Classification performance is measured using Accuracy, Precision, Recall, F1-Score, "
                "and ROC-AUC. Precision measures how many predicted positives are truly positive, "
                "while Recall measures how many actual positives were successfully captured. F1-Score "
                "is the harmonic mean of Precision and Recall, critical for imbalanced datasets.\n"
                "The Bias-Variance Tradeoff balances underfitting (high bias from overly simple models) "
                "against overfitting (high variance from overly complex models). Cross-validation "
                "estimates generalization error reliably. Unsupervised methods such as K-Means "
                "Clustering group unlabeled points around k centroids by minimizing inertia.",
            ),
        ],
    },
}


class TextCleaner:
    """Clean raw extracted text from PDFs, slides, and documents."""

    @staticmethod
    def clean(text: str) -> str:
        if not text:
            return ""
        # Rejoin hyphenated words split across line breaks
        text = re.sub(r"(\w+)-\s*\n\s*(\w+)", r"\1\2", text)
        # Normalize whitespace while preserving paragraph breaks
        text = re.sub(r"\r\n?", "\n", text)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        # Remove control characters except newlines
        text = "".join(ch for ch in text if ch == "\n" or ord(ch) >= 32)
        return text.strip()


class ReadabilityAnalyzer:
    """Compute Flesch Reading Ease, grade level, and TF-IDF keywords."""

    STOP_WORDS = {
        "the", "and", "for", "that", "with", "this", "from", "are", "was", "were",
        "have", "has", "had", "into", "such", "using", "used", "when", "where",
        "which", "their", "they", "them", "these", "those", "also", "more", "most",
        "than", "then", "each", "other", "between", "through", "while", "about",
        "over", "under", "some", "many", "only", "can", "will", "would", "could",
        "should", "been", "being", "does", "did", "not", "but", "what", "how", "why",
    }

    @staticmethod
    def _count_syllables(word: str) -> int:
        word = re.sub(r"[^a-z]", "", word.lower())
        if not word:
            return 0
        if len(word) <= 3:
            return 1
        vowels = "aeiouy"
        count = 0
        prev_vowel = False
        for ch in word:
            is_v = ch in vowels
            if is_v and not prev_vowel:
                count += 1
            prev_vowel = is_v
        if word.endswith("e") and count > 1:
            count -= 1
        return max(1, count)

    @classmethod
    def analyze(cls, text: str) -> tuple[float, str, list[str], str]:
        """Return (flesch_ease, difficulty_label, top_keywords, extractive_summary)."""
        cleaned = TextCleaner.clean(text)
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned) if len(s.strip()) > 20]
        words = re.findall(r"[A-Za-z0-9\-]+", cleaned)
        num_sentences = max(1, len(sentences))
        num_words = max(1, len(words))
        total_syllables = max(num_words, sum(cls._count_syllables(w) for w in words))

        asl = num_words / num_sentences
        asw = total_syllables / num_words
        flesch = round(max(0.0, min(100.0, 206.835 - 1.015 * asl - 84.6 * asw)), 1)

        if flesch >= 65:
            difficulty = "Introductory"
        elif flesch >= 42:
            difficulty = "Intermediate"
        else:
            difficulty = "Advanced / Technical"

        # TF-IDF keyword extraction across sentences/paragraphs
        keywords: list[str] = []
        paragraphs = [p.strip() for p in cleaned.split("\n") if len(p.strip()) > 30]
        if paragraphs:
            try:
                vec = TfidfVectorizer(
                    stop_words="english",
                    ngram_range=(1, 2),
                    max_features=40,
                    token_pattern=r"(?u)\b[A-Za-z][A-Za-z\-]{2,}\b",
                )
                mat = vec.fit_transform(paragraphs)
                scores = np.asarray(mat.mean(axis=0)).ravel()
                terms = vec.get_feature_names_out()
                ranked = sorted(zip(terms, scores), key=lambda x: x[1], reverse=True)
                seen_lower: set[str] = set()
                for term, _ in ranked:
                    low = term.lower()
                    if low not in cls.STOP_WORDS and low not in seen_lower:
                        keywords.append(term.title() if " " in term else term)
                        seen_lower.add(low)
                    if len(keywords) >= 10:
                        break
            except ValueError:
                keywords = []

        # Extractive summary via TF-IDF sentence centrality
        summary = ""
        if sentences:
            if len(sentences) <= 3:
                summary = " ".join(sentences)
            else:
                try:
                    vec = TfidfVectorizer(stop_words="english")
                    smat = vec.fit_transform(sentences)
                    centroid = np.asarray(smat.mean(axis=0))
                    sim = (smat @ centroid.T).ravel()
                    top_idx = sorted(np.argsort(sim)[-3:].tolist())
                    summary = " ".join(sentences[i] for i in top_idx)
                except ValueError:
                    summary = " ".join(sentences[:3])

        return flesch, difficulty, keywords, summary


class DocumentProcessor:
    """Parse PDF, DOCX, PPTX, TXT/MD files into clean overlapping chunks."""

    SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".pptx", ".txt", ".md"}

    def __init__(self, chunk_size: int = 180, chunk_overlap: int = 35) -> None:
        if chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be strictly smaller than chunk_size")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def extract_pages(self, file_path: Path) -> list[tuple[int, str]]:
        """Extract (page_number, text) pairs from supported study materials."""
        ext = file_path.suffix.lower()
        if ext not in self.SUPPORTED_EXTENSIONS:
            raise DocumentProcessingError(
                f"Unsupported file format '{ext}'. Supported: {', '.join(sorted(self.SUPPORTED_EXTENSIONS))}"
            )

        try:
            if ext == ".pdf":
                pages: list[tuple[int, str]] = []
                with pymupdf.open(file_path) as doc:
                    for idx, page in enumerate(doc, start=1):
                        cleaned = TextCleaner.clean(page.get_text("text"))
                        if cleaned:
                            pages.append((idx, cleaned))
                return pages

            if ext == ".docx":
                doc = DocxDocument(str(file_path))
                paras = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
                joined = TextCleaner.clean("\n\n".join(paras))
                return [(1, joined)] if joined else []

            if ext == ".pptx":
                prs = Presentation(str(file_path))
                slides: list[tuple[int, str]] = []
                for idx, slide in enumerate(prs.slides, start=1):
                    texts = []
                    for shape in slide.shapes:
                        if hasattr(shape, "text") and shape.text.strip():
                            texts.append(shape.text.strip())
                    cleaned = TextCleaner.clean("\n".join(texts))
                    if cleaned:
                        slides.append((idx, cleaned))
                return slides

            # .txt or .md
            raw = file_path.read_text(encoding="utf-8", errors="ignore")
            cleaned = TextCleaner.clean(raw)
            if not cleaned:
                return []
            # Split long plain text into pseudo-pages every ~450 words for clear citations
            words = cleaned.split()
            pages = []
            page_words = 450
            for i in range(0, len(words), page_words):
                page_num = (i // page_words) + 1
                pages.append((page_num, " ".join(words[i : i + page_words])))
            return pages
        except Exception as exc:
            logger.error("Failed extracting %s: %s", file_path.name, exc)
            raise DocumentProcessingError(f"Failed to parse '{file_path.name}': {exc}") from exc

    def chunk_pages(
        self, pages: list[tuple[int, str]], filename: str, topic: str = "General"
    ) -> list[TextChunk]:
        """Split extracted pages into sentence-friendly overlapping word chunks."""
        chunks: list[TextChunk] = []
        chunk_counter = 0
        step = max(1, self.chunk_size - self.chunk_overlap)

        for page_num, text in pages:
            words = text.split()
            if not words:
                continue
            if len(words) <= self.chunk_size:
                chunk_counter += 1
                chunks.append(
                    TextChunk(
                        chunk_id=f"{filename}::p{page_num}::c{chunk_counter}",
                        text=text,
                        source=filename,
                        page=page_num,
                        topic=topic,
                        word_count=len(words),
                    )
                )
                continue

            for start in range(0, len(words), step):
                window = words[start : start + self.chunk_size]
                if len(window) < 20 and chunks:
                    # Append trailing short tail to previous chunk instead of creating noise
                    break
                chunk_counter += 1
                chunks.append(
                    TextChunk(
                        chunk_id=f"{filename}::p{page_num}::c{chunk_counter}",
                        text=" ".join(window),
                        source=filename,
                        page=page_num,
                        topic=topic,
                        word_count=len(window),
                    )
                )
                if start + self.chunk_size >= len(words):
                    break
        return chunks

    @staticmethod
    def infer_topics(text: str, filename: str) -> list[str]:
        """Infer primary academic topics from text and filename."""
        low = f"{filename} {text}".lower()
        topic_rules = {
            "Neural Networks & Deep Learning": [
                "neural network", "backpropagation", "relu", "dropout", "gradient descent", "mlp", "perceptron"
            ],
            "Transformers & NLP": [
                "transformer", "attention", "bert", "token", "embedding", "sentence-bert", "nlp", "rag"
            ],
            "Computer Vision & CNNs": [
                "convolutional", "cnn", "pooling", "image", "feature map", "computer vision"
            ],
            "Supervised Machine Learning": [
                "regression", "decision tree", "random forest", "xgboost", "svm", "classification", "precision", "recall"
            ],
            "Unsupervised Learning & Clustering": [
                "k-means", "clustering", "pca", "dimensionality", "centroid", "unsupervised"
            ],
            "Data Structures & Algorithms": [
                "binary tree", "graph", "dynamic programming", "sorting", "complexity", "linked list", "hash"
            ],
            "Databases & Systems": [
                "sql", "normalization", "transaction", "acid", "operating system", "deadlock", "paging"
            ],
        }
        matched = []
        for topic, signals in topic_rules.items():
            hits = sum(1 for sig in signals if sig in low)
            if hits >= 1:
                matched.append((topic, hits))
        matched.sort(key=lambda x: x[1], reverse=True)
        if matched:
            return [t for t, _ in matched[:3]]
        stem = Path(filename).stem.replace("_", " ").replace("-", " ").strip()
        return [stem.title() or "General Study Material"]

    def process_file(self, file_path: Path) -> DocumentAnalysis:
        """Run full extraction, readability analysis, topic tagging, and chunking."""
        pages = self.extract_pages(file_path)
        if not pages:
            raise DocumentProcessingError(f"No readable text found in '{file_path.name}'.")
        full_text = "\n\n".join(text for _, text in pages)
        word_count = len(full_text.split())
        flesch, difficulty, keywords, summary = ReadabilityAnalyzer.analyze(full_text)
        topics = self.infer_topics(full_text, file_path.name)
        chunks = self.chunk_pages(pages, file_path.name, topic=topics[0])
        return DocumentAnalysis(
            filename=file_path.name,
            file_type=file_path.suffix.lower().lstrip("."),
            page_count=len(pages),
            word_count=word_count,
            readability_score=flesch,
            difficulty_label=difficulty,
            topics=topics,
            keywords=keywords,
            summary=summary,
            chunks=chunks,
        )

    def process_builtin_note(self, filename: str, spec: dict[str, Any]) -> DocumentAnalysis:
        """Build a DocumentAnalysis object from the built-in academic starter corpus."""
        pages: list[tuple[int, str]] = spec["pages"]
        full_text = "\n\n".join(text for _, text in pages)
        flesch, difficulty, keywords, summary = ReadabilityAnalyzer.analyze(full_text)
        topics = [spec["topic"]]
        chunks = self.chunk_pages(pages, filename, topic=spec["topic"])
        return DocumentAnalysis(
            filename=filename,
            file_type="txt",
            page_count=len(pages),
            word_count=len(full_text.split()),
            readability_score=flesch,
            difficulty_label=difficulty,
            topics=topics,
            keywords=keywords,
            summary=summary,
            chunks=chunks,
        )
