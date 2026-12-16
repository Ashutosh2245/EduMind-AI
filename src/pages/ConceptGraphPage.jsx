import { useEffect, useState } from 'react';
import { BrainCircuit, Loader2, MessageSquareCode, Network, RefreshCw } from 'lucide-react';
import { api } from '../services/api';

const CLUSTER_COLORS = [
  '#818cf8', // indigo
  '#34d399', // emerald
  '#fbbf24', // amber
  '#f472b6', // pink
  '#38bdf8', // sky
];

export default function ConceptGraphPage({ documents, onAskConcept, onQuizConcept }) {
  const [source, setSource] = useState('All');
  const [graph, setGraph] = useState({ nodes: [], edges: [], summary: '' });
  const [selectedNode, setSelectedNode] = useState(null);
  const [loading, setLoading] = useState(false);

  const loadGraph = async (targetSource = source) => {
    setLoading(true);
    try {
      const data = await api.getConceptGraph(targetSource);
      setGraph(data);
      if (data.nodes?.length) {
        const top = [...data.nodes].sort((a, b) => b.centrality - a.centrality)[0];
        setSelectedNode(top);
      } else {
        setSelectedNode(null);
      }
    } catch {
      setGraph({ nodes: [], edges: [], summary: 'Failed loading concept graph.' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadGraph(source);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [source]);

  const nodeMap = Object.fromEntries((graph.nodes || []).map((n) => [n.id, n]));

  return (
    <div className="flex h-full flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-900/75 p-3.5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-300 border border-emerald-500/20">
            <Network className="h-4 w-4" />
          </div>
          <div>
            <h2 className="font-display text-sm font-bold text-white">
              NLP Knowledge Graph & PageRank Centrality
            </h2>
            <p className="text-xs text-slate-400">{graph.summary || 'Discover semantic relationships across notes'}</p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={source}
            onChange={(e) => setSource(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-200 focus:border-indigo-500 focus:outline-none"
          >
            <option value="All">All Materials</option>
            {documents.map((d) => (
              <option key={d.filename} value={d.filename}>
                {d.filename}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => loadGraph(source)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Rebuild
          </button>
        </div>
      </div>

      <div className="grid flex-1 grid-cols-1 gap-4 lg:grid-cols-3">
        {/* Interactive SVG Canvas */}
        <div className="relative flex items-center justify-center overflow-hidden rounded-2xl border border-slate-800 bg-slate-950/90 p-2 lg:col-span-2">
          {loading ? (
            <div className="flex items-center gap-2 text-xs text-indigo-300">
              <Loader2 className="h-4 w-4 animate-spin" />
              Computing semantic edges & PageRank...
            </div>
          ) : graph.nodes?.length ? (
            <svg viewBox="0 0 800 480" className="h-full w-full max-h-[540px]">
              {/* Semantic Edges */}
              {graph.edges.map((e, i) => {
                const s = nodeMap[e.source];
                const t = nodeMap[e.target];
                if (!s || !t) return null;
                const isHighlighted =
                  selectedNode &&
                  (selectedNode.id === e.source || selectedNode.id === e.target);
                return (
                  <line
                    key={i}
                    x1={s.x}
                    y1={s.y}
                    x2={t.x}
                    y2={t.y}
                    stroke={isHighlighted ? '#818cf8' : '#334155'}
                    strokeWidth={isHighlighted ? Math.max(2, e.weight * 4.5) : Math.max(1, e.weight * 2.5)}
                    strokeOpacity={isHighlighted ? 0.9 : 0.45}
                  />
                );
              })}

              {/* Concept Nodes */}
              {graph.nodes.map((node) => {
                const radius = 14 + Math.min(20, node.centrality * 160);
                const color = CLUSTER_COLORS[node.cluster % CLUSTER_COLORS.length];
                const isSelected = selectedNode?.id === node.id;
                return (
                  <g
                    key={node.id}
                    onClick={() => setSelectedNode(node)}
                    className="cursor-pointer"
                  >
                    {isSelected && (
                      <circle
                        cx={node.x}
                        cy={node.y}
                        r={radius + 6}
                        fill="none"
                        stroke="#ffffff"
                        strokeWidth={2}
                        strokeDasharray="4 3"
                      />
                    )}
                    <circle
                      cx={node.x}
                      cy={node.y}
                      r={radius}
                      fill={color}
                      fillOpacity={0.22}
                      stroke={color}
                      strokeWidth={2}
                    />
                    <text
                      x={node.x}
                      y={node.y + radius + 14}
                      textAnchor="middle"
                      fill="#e2e8f0"
                      fontSize="11"
                      fontWeight={isSelected ? '700' : '500'}
                    >
                      {node.label}
                    </text>
                  </g>
                );
              })}
            </svg>
          ) : (
            <p className="text-xs text-slate-400">Upload study documents to visualize concepts.</p>
          )}
        </div>

        {/* Selected Concept Inspector */}
        <div className="flex flex-col justify-between rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
          {selectedNode ? (
            <div>
              <span className="rounded-md bg-indigo-500/15 px-2 py-0.5 text-[11px] font-semibold text-indigo-300 border border-indigo-500/20">
                Cluster #{selectedNode.cluster + 1}
              </span>
              <h3 className="mt-2 font-display text-xl font-bold text-white">
                {selectedNode.label}
              </h3>

              <div className="mt-4 grid grid-cols-2 gap-2.5 text-xs">
                <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3">
                  <span className="text-slate-400">PageRank Hub</span>
                  <p className="mt-1 font-mono text-base font-bold text-emerald-300">
                    {(selectedNode.centrality * 100).toFixed(1)}%
                  </p>
                </div>
                <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3">
                  <span className="text-slate-400">Mentions</span>
                  <p className="mt-1 font-mono text-base font-bold text-indigo-300">
                    {selectedNode.frequency}x
                  </p>
                </div>
              </div>

              <div className="mt-4">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Strongly Linked Concepts
                </h4>
                <div className="mt-2 space-y-1.5">
                  {graph.edges
                    .filter((e) => e.source === selectedNode.id || e.target === selectedNode.id)
                    .slice(0, 5)
                    .map((e, i) => {
                      const peer = e.source === selectedNode.id ? e.target : e.source;
                      return (
                        <button
                          key={i}
                          type="button"
                          onClick={() => nodeMap[peer] && setSelectedNode(nodeMap[peer])}
                          className="flex w-full items-center justify-between rounded-xl border border-slate-800 bg-slate-950/60 px-3 py-2 text-xs text-slate-200 hover:border-indigo-500/40"
                        >
                          <span>{peer}</span>
                          <span className="font-mono text-emerald-300">sim {e.semantic}</span>
                        </button>
                      );
                    })}
                </div>
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-400">Click any concept node on the graph to inspect.</p>
          )}

          {selectedNode && (
            <div className="mt-5 space-y-2 border-t border-slate-800 pt-4">
              <button
                type="button"
                onClick={() => onAskConcept(`Explain ${selectedNode.label} clearly with an example.`)}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-500 px-3 py-2.5 text-xs font-semibold text-white hover:bg-indigo-400"
              >
                <MessageSquareCode className="h-4 w-4" />
                Ask AI Tutor About This
              </button>
              <button
                type="button"
                onClick={() => onQuizConcept(selectedNode.label)}
                className="flex w-full items-center justify-center gap-2 rounded-xl border border-slate-700 bg-slate-800 px-3 py-2.5 text-xs font-semibold text-slate-200 hover:bg-slate-700"
              >
                <BrainCircuit className="h-4 w-4 text-emerald-400" />
                Quiz Me on This Concept
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
