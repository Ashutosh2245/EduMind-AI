"""Deep Learning Embedding Engine and Hybrid FAISS + Lexical Vector Store."""

from dataclasses import asdict
import json
import os
from pathlib import Path
from typing import Any, Optional
import numpy as np

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
try:
    import faiss
except Exception:
    faiss = None  # type: ignore[assignment]
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize

from backend.app_config import settings
from backend.core.logger import logger
from backend.ml.document_processor import TextChunk


class EmbeddingEngine:
    """
    Singleton Deep Learning encoder wrapping SentenceTransformer ('all-MiniLM-L6-v2').
    Falls back cleanly to deterministic TF-IDF + SVD dense semantic projection if remote
    HuggingFace weights are unavailable in an offline environment.
    """

    _instance: Optional["EmbeddingEngine"] = None

    def __new__(cls) -> "EmbeddingEngine":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if self._initialized:
            return
        self.device = settings.device
        self.model_name = settings.EMBEDDING_MODEL
        self.backend_mode = "uninitialized"
        self.dimension = 384
        self._st_model = None
        self._fallback_vec: Optional[TfidfVectorizer] = None
        self._fallback_svd: Optional[TruncatedSVD] = None
        self._load_model()
        self._initialized = True

    def _load_model(self) -> None:
        if settings.ENABLE_REMOTE_HF_MODELS:
            try:
                from sentence_transformers import SentenceTransformer

                logger.info(
                    "Loading SentenceTransformer '%s' on device '%s'...",
                    self.model_name,
                    self.device,
                )
                self._st_model = SentenceTransformer(self.model_name, device=self.device)
                dim = self._st_model.get_sentence_embedding_dimension()
                self.dimension = int(dim or 384)
                self.backend_mode = f"SentenceTransformer ({self.model_name} on {self.device})"
                logger.info("SentenceTransformer loaded successfully (dim=%d).", self.dimension)
                return
            except Exception as exc:
                logger.warning(
                    "Could not load SentenceTransformer '%s' (%s). Activating local TF-IDF+SVD fallback.",
                    self.model_name,
                    exc,
                )

        # Deterministic local semantic projection fallback (256-d)
        self.dimension = 256
        self._fallback_vec = TfidfVectorizer(
            ngram_range=(1, 2), max_features=4096, sublinear_tf=True
        )
        self._fallback_svd = TruncatedSVD(n_components=self.dimension, random_state=42)
        self.backend_mode = "Local Semantic SVD Projection (offline fallback)"

    def _fit_fallback_if_needed(self, texts: list[str]) -> None:
        if self._fallback_vec is None or self._fallback_svd is None:
            return
        if not hasattr(self._fallback_vec, "vocabulary_"):
            academic_seed = [
                "what is define state meaning definition concept overview",
                "how does explain why mechanism work intuition step by step",
                "compare difference contrast versus vs pros cons tradeoffs better",
                "give real world example illustrate analogy show practical",
                "calculate compute solve numerical formula value parameters",
                "summarize recap bullet points tldr revision key takeaways",
                "important exam questions quiz viva test understanding memorize",
                "elaborate simpler again previous follow up tell me more",
                "neural networks backpropagation gradient descent activation relu dropout",
                "transformer self attention query key value bert embeddings",
                "supervised machine learning regression classification precision recall f1",
                "retrieval augmented generation faiss vector similarity search clustering kmeans",
            ]
            seed_docs = list(dict.fromkeys(academic_seed + texts))
            tfidf = self._fallback_vec.fit_transform(seed_docs)
            n_comp = min(self.dimension, tfidf.shape[0] - 1, tfidf.shape[1] - 1)
            if n_comp < self.dimension:
                self._fallback_svd = TruncatedSVD(n_components=max(2, n_comp), random_state=42)
            self._fallback_svd.fit(tfidf)

    def encode(self, texts: list[str]) -> np.ndarray:
        """Encode a list of texts into L2-normalized float32 embeddings."""
        if not texts:
            return np.zeros((0, self.dimension), dtype="float32")

        if self._st_model is not None:
            vecs = self._st_model.encode(
                texts,
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            return vecs.astype("float32")

        self._fit_fallback_if_needed(texts)
        assert self._fallback_vec is not None and self._fallback_svd is not None
        tfidf = self._fallback_vec.transform(texts)
        reduced = self._fallback_svd.transform(tfidf)
        # Pad or match configured dimension
        if reduced.shape[1] < self.dimension:
            pad = np.zeros((reduced.shape[0], self.dimension - reduced.shape[1]), dtype="float32")
            reduced = np.hstack([reduced, pad])
        normed = normalize(reduced, norm="l2", axis=1)
        return normed.astype("float32")


class NumpyIndexFlatIP:
    """Drop-in inner-product index fallback if native FAISS DLL fails to load."""

    def __init__(self, d: int) -> None:
        self.d = d
        self.vectors = np.zeros((0, d), dtype="float32")

    @property
    def ntotal(self) -> int:
        return int(self.vectors.shape[0])

    def add(self, vecs: np.ndarray) -> None:
        if vecs.size == 0:
            return
        self.vectors = np.vstack([self.vectors, vecs.astype("float32")])

    def search(self, query_vecs: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
        if self.ntotal == 0:
            return np.zeros((len(query_vecs), k), dtype="float32"), np.full((len(query_vecs), k), -1, dtype="int64")
        sims = query_vecs @ self.vectors.T
        top_k = min(k, self.ntotal)
        idx = np.argsort(-sims, axis=1)[:, :top_k]
        scores = np.take_along_axis(sims, idx, axis=1)
        return scores.astype("float32"), idx.astype("int64")


class HybridVectorStore:
    """
    Persistent FAISS Inner-Product Vector Store combined with TF-IDF lexical scoring
    and Maximal Marginal Relevance (MMR) diversity reranking.
    """

    def __init__(self, index_dir: Path | None = None) -> None:
        self.index_dir = index_dir or settings.INDEX_DIR
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.index_dir / "faiss_index.bin"
        self.meta_path = self.index_dir / "chunks_metadata.json"

        self.embedder = EmbeddingEngine()
        self.dimension = self.embedder.dimension
        self.index: Any = self._new_index()
        self.chunks: list[dict[str, Any]] = []
        self._tfidf_vec: Optional[TfidfVectorizer] = None
        self._tfidf_matrix = None
        self.load()

    def _new_index(self) -> Any:
        if faiss is not None:
            return faiss.IndexFlatIP(self.dimension)
        return NumpyIndexFlatIP(self.dimension)

    def _rebuild_lexical_index(self) -> None:
        if not self.chunks:
            self._tfidf_vec = None
            self._tfidf_matrix = None
            return
        texts = [c["text"] for c in self.chunks]
        self._tfidf_vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        self._tfidf_matrix = self._tfidf_vec.fit_transform(texts)

    def _rebuild_faiss_from_chunks(self) -> None:
        self.index = self._new_index()
        if self.chunks:
            vecs = self.embedder.encode([c["text"] for c in self.chunks])
            self.index.add(vecs)
        self._rebuild_lexical_index()

    def save(self) -> None:
        """Persist FAISS index and chunk metadata to disk."""
        if faiss is not None and isinstance(self.index, faiss.Index):
            faiss.write_index(self.index, str(self.index_path))
        self.meta_path.write_text(json.dumps(self.chunks, indent=2), encoding="utf-8")

    def load(self) -> None:
        """Load persisted FAISS index and metadata if present and dimension-compatible."""
        if self.meta_path.exists():
            try:
                loaded_chunks = json.loads(self.meta_path.read_text(encoding="utf-8"))
                if faiss is not None and self.index_path.exists():
                    loaded_index = faiss.read_index(str(self.index_path))
                    if loaded_index.d == self.dimension and loaded_index.ntotal == len(loaded_chunks):
                        self.index = loaded_index
                        self.chunks = loaded_chunks
                        self._rebuild_lexical_index()
                        logger.info("Loaded FAISS index with %d chunks.", len(self.chunks))
                        return
                if loaded_chunks:
                    self.chunks = loaded_chunks
                    self._rebuild_faiss_from_chunks()
                    self.save()
                    return
            except Exception as exc:
                logger.warning("Could not load persisted index (%s); starting fresh.", exc)
        self.index = self._new_index()
        self.chunks = []

    def add_chunks(self, chunks: list[TextChunk], replace_source: Optional[str] = None) -> int:
        """Add chunks to both FAISS and TF-IDF indexes, optionally replacing prior chunks of same source."""
        if replace_source:
            self.chunks = [c for c in self.chunks if c["source"] != replace_source]
            for c in chunks:
                self.chunks.append(asdict(c))
            self._rebuild_faiss_from_chunks()
            self.save()
            return len(chunks)

        if not chunks:
            return 0
        new_dicts = [asdict(c) for c in chunks]
        vecs = self.embedder.encode([c["text"] for c in new_dicts])
        self.index.add(vecs)
        self.chunks.extend(new_dicts)
        self._rebuild_lexical_index()
        self.save()
        return len(new_dicts)

    def remove_source(self, filename: str) -> int:
        """Remove all chunks belonging to a deleted document and rebuild the index."""
        before = len(self.chunks)
        self.chunks = [c for c in self.chunks if c["source"] != filename]
        removed = before - len(self.chunks)
        if removed > 0:
            self._rebuild_faiss_from_chunks()
            self.save()
        return removed

    def hybrid_search(
        self,
        query: str,
        top_k: int = 5,
        source_filter: Optional[str] = None,
        mmr_lambda: float = 0.72,
    ) -> list[dict[str, Any]]:
        """
        Perform Hybrid Dense (FAISS) + Lexical (TF-IDF) retrieval followed by
        Maximal Marginal Relevance (MMR) diversity reranking.
        """
        if not self.chunks or self.index.ntotal == 0:
            return []

        query_vec = self.embedder.encode([query])
        fetch_k = min(len(self.chunks), max(top_k * 4, 15))
        dense_scores, dense_indices = self.index.search(query_vec, fetch_k)

        dense_map: dict[int, float] = {}
        for score, idx in zip(dense_scores[0], dense_indices[0]):
            if idx >= 0:
                dense_map[int(idx)] = float(score)

        # Lexical cosine similarity
        lexical_scores = np.zeros(len(self.chunks), dtype="float32")
        if self._tfidf_vec is not None and self._tfidf_matrix is not None:
            q_tfidf = self._tfidf_vec.transform([query])
            lexical_scores = (self._tfidf_matrix @ q_tfidf.T).toarray().ravel()

        # Combine dense semantic + lexical overlap
        candidates: list[dict[str, Any]] = []
        candidate_indices = set(dense_map.keys())
        if lexical_scores.size > 0:
            top_lex = np.argsort(lexical_scores)[-fetch_k:]
            candidate_indices.update(int(i) for i in top_lex if lexical_scores[i] > 0.05)

        for idx in candidate_indices:
            chunk = self.chunks[idx]
            if source_filter and chunk["source"] != source_filter:
                continue
            d_score = max(0.0, dense_map.get(idx, 0.0))
            l_score = float(lexical_scores[idx]) if idx < len(lexical_scores) else 0.0
            hybrid_score = 0.72 * d_score + 0.28 * l_score
            candidates.append(
                {
                    **chunk,
                    "idx": idx,
                    "dense_score": round(d_score, 4),
                    "lexical_score": round(l_score, 4),
                    "score": round(hybrid_score, 4),
                }
            )

        candidates.sort(key=lambda x: x["score"], reverse=True)
        if len(candidates) <= top_k:
            return candidates

        # Maximal Marginal Relevance (MMR) reranking to avoid redundant chunks
        cand_vecs = self.embedder.encode([c["text"] for c in candidates])
        selected: list[dict[str, Any]] = []
        selected_indices: list[int] = []
        remaining = list(range(len(candidates)))

        while remaining and len(selected) < top_k:
            best_i = remaining[0]
            best_mmr = -1e9
            for i in remaining:
                rel = candidates[i]["score"]
                if not selected_indices:
                    div = 0.0
                else:
                    sims = cand_vecs[i] @ cand_vecs[selected_indices].T
                    div = float(np.max(sims))
                mmr_score = mmr_lambda * rel - (1.0 - mmr_lambda) * div
                if mmr_score > best_mmr:
                    best_mmr = mmr_score
                    best_i = i
            selected.append(candidates[best_i])
            selected_indices.append(best_i)
            remaining.remove(best_i)

        return selected
