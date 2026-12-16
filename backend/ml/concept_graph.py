"""
NLP Concept Knowledge Graph Engine:
Extracts domain concepts from indexed study chunks, computes weighted semantic +
co-occurrence edges, and runs NetworkX PageRank centrality to uncover key study hubs.
"""

from collections import Counter, defaultdict
import re
from typing import Any, Optional
import networkx as nx
import numpy as np

from backend.ml.embedding_engine import EmbeddingEngine, HybridVectorStore


class ConceptGraphEngine:
    """Build interactive NetworkX concept maps from indexed educational chunks."""

    # Captures capitalized terms, acronyms, and multi-word technical phrases
    CONCEPT_PATTERN = re.compile(
        r"\b(?:[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}|[A-Z]{2,6}|[a-z]+-[a-z]+)\b"
    )
    IGNORE_TERMS = {
        "The", "This", "That", "These", "Those", "When", "Where", "While", "First",
        "Second", "However", "Therefore", "Instead", "Each", "Some", "Many", "Such",
        "For", "With", "From", "Into", "Using", "Used", "What", "Why", "How", "Which",
    }

    def __init__(self, vector_store: HybridVectorStore) -> None:
        self.vector_store = vector_store
        self.embedder = EmbeddingEngine()

    def build_graph(
        self, source_filter: Optional[str] = None, max_nodes: int = 16
    ) -> dict[str, Any]:
        """Return nodes (with PageRank & cluster) and edges for frontend SVG visualization."""
        chunks = [
            c
            for c in self.vector_store.chunks
            if not source_filter or source_filter == "All" or c["source"] == source_filter
        ]
        if not chunks:
            return {"nodes": [], "edges": [], "summary": "No indexed material available."}

        term_freq: Counter[str] = Counter()
        chunk_terms: list[set[str]] = []

        for ch in chunks:
            found = set()
            for raw in self.CONCEPT_PATTERN.findall(ch["text"]):
                term = raw.strip()
                if term in self.IGNORE_TERMS or len(term) < 3:
                    continue
                term_freq[term] += 1
                found.add(term)
            chunk_terms.append(found)

        top_concepts = [t for t, _ in term_freq.most_common(max_nodes)]
        if len(top_concepts) < 2:
            return {"nodes": [], "edges": [], "summary": "Upload richer notes to build a concept graph."}

        # Compute co-occurrence matrix and dense semantic similarity
        cooc: dict[tuple[str, str], int] = defaultdict(int)
        top_set = set(top_concepts)
        for found in chunk_terms:
            present = sorted(found & top_set)
            for i in range(len(present)):
                for j in range(i + 1, len(present)):
                    cooc[(present[i], present[j])] += 1

        vecs = self.embedder.encode(top_concepts)
        sim_matrix = vecs @ vecs.T

        graph = nx.Graph()
        for concept in top_concepts:
            graph.add_node(concept, freq=int(term_freq[concept]))

        for i in range(len(top_concepts)):
            for j in range(i + 1, len(top_concepts)):
                u, v = top_concepts[i], top_concepts[j]
                c_score = cooc.get((min(u, v), max(u, v)), 0)
                sem_sim = float(max(0.0, sim_matrix[i, j]))
                weight = round(0.45 * min(1.0, c_score / 2.0) + 0.55 * sem_sim, 3)
                if c_score > 0 or sem_sim >= 0.38:
                    graph.add_edge(u, v, weight=weight, semantic=round(sem_sim, 3), cooc=c_score)

        # PageRank centrality + modularity communities
        try:
            pagerank = nx.pagerank(graph, weight="weight") if graph.number_of_edges() > 0 else {
                n: 1.0 / len(top_concepts) for n in top_concepts
            }
        except Exception:
            pagerank = {n: 1.0 / len(top_concepts) for n in top_concepts}

        cluster_map: dict[str, int] = {}
        try:
            communities = nx.algorithms.community.greedy_modularity_communities(graph)
            for cid, comm in enumerate(communities):
                for node in comm:
                    cluster_map[node] = cid
        except Exception:
            for idx, node in enumerate(top_concepts):
                cluster_map[node] = idx % 3

        # Deterministic circular/force-like coordinates in [80, 720] x [70, 410]
        pos = nx.spring_layout(graph, seed=42, k=1.4)
        nodes = []
        for node in graph.nodes():
            x_raw, y_raw = pos[node]
            nodes.append(
                {
                    "id": node,
                    "label": node,
                    "frequency": int(term_freq[node]),
                    "centrality": round(float(pagerank.get(node, 0.05)), 4),
                    "cluster": int(cluster_map.get(node, 0)),
                    "x": round(400.0 + float(x_raw) * 290.0, 1),
                    "y": round(240.0 + float(y_raw) * 165.0, 1),
                }
            )

        edges = [
            {
                "source": u,
                "target": v,
                "weight": data["weight"],
                "semantic": data["semantic"],
            }
            for u, v, data in sorted(
                graph.edges(data=True), key=lambda e: e[2]["weight"], reverse=True
            )[:32]
        ]

        hub = max(nodes, key=lambda n: n["centrality"])["label"] if nodes else ""
        return {
            "nodes": nodes,
            "edges": edges,
            "summary": f"Extracted {len(nodes)} core concepts & {len(edges)} semantic links. Top hub concept: {hub}.",
        }
