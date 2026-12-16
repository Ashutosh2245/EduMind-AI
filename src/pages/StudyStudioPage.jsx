import { useEffect, useState } from 'react';
import {
  BookMarked,
  CalendarCheck2,
  CheckCircle2,
  Copy,
  Download,
  FileSearch,
  Loader2,
  Sparkles,
} from 'lucide-react';
import { api } from '../services/api';

export default function StudyStudioPage({ documents, onNavigateAction }) {
  const [subTab, setSubTab] = useState('cheatsheet');
  const [source, setSource] = useState('All');
  const [cheatSheet, setCheatSheet] = useState(null);
  const [planData, setPlanData] = useState(null);
  const [completedDays, setCompletedDays] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem('edumind_completed_days') || '{}');
    } catch {
      return {};
    }
  });
  const [copied, setCopied] = useState(false);

  // Draft evaluator state
  const [draftText, setDraftText] = useState('');
  const [topicHint, setTopicHint] = useState('');
  const [draftReport, setDraftReport] = useState(null);
  const [evaluating, setEvaluating] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  useEffect(() => {
    let active = true;
    api
      .getCheatSheet(source)
      .then((res) => {
        if (active) setCheatSheet(res);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [source]);

  useEffect(() => {
    let active = true;
    api
      .getStudyPlan()
      .then((res) => {
        if (active) setPlanData(res);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const toggleDay = (day) => {
    const next = { ...completedDays, [day]: !completedDays[day] };
    setCompletedDays(next);
    localStorage.setItem('edumind_completed_days', JSON.stringify(next));
  };

  const downloadMarkdown = () => {
    if (!cheatSheet?.markdown) return;
    const blob = new Blob([cheatSheet.markdown], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `Study_CheatSheet_${source.replace(/[^a-z0-9]/gi, '_')}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const copyMarkdown = async () => {
    if (!cheatSheet?.markdown) return;
    try {
      await navigator.clipboard.writeText(cheatSheet.markdown);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  };

  const handleEvaluateDraft = async (e) => {
    e.preventDefault();
    setEvaluating(true);
    setErrorMsg('');
    try {
      const res = await api.evaluateDraft({
        draft_text: draftText,
        topic_hint: topicHint,
      });
      setDraftReport(res);
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setEvaluating(false);
    }
  };

  return (
    <div className="space-y-5 overflow-y-auto pr-1">
      {/* Studio Header & Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-500/15 text-indigo-300 border border-indigo-500/20">
            <BookMarked className="h-5 w-5" />
          </div>
          <div>
            <h2 className="font-display text-base font-bold text-white">
              AI Study Studio — Cheat Sheets, 7-Day Planner &amp; Draft Coach
            </h2>
            <p className="text-xs text-slate-400">
              Extract equations &amp; glossaries, follow an adaptive schedule, or verify your notes against uploaded materials.
            </p>
          </div>
        </div>

        <div className="flex rounded-xl border border-slate-800 bg-slate-950 p-1">
          {[
            { id: 'cheatsheet', label: 'Cheat Sheet' },
            { id: 'planner', label: '7-Day Roadmap' },
            { id: 'coach', label: 'AI Draft Coach' },
          ].map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setSubTab(t.id)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                subTab === t.id ? 'bg-indigo-500 text-white' : 'text-slate-400 hover:text-white'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {/* TAB 1: CHEAT SHEET EXTRACTOR */}
      {subTab === 'cheatsheet' && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <select
              value={source}
              onChange={(e) => setSource(e.target.value)}
              className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200 focus:border-indigo-500 focus:outline-none"
            >
              <option value="All">All Study Materials ({documents.length})</option>
              {documents.map((d) => (
                <option key={d.filename} value={d.filename}>
                  {d.filename}
                </option>
              ))}
            </select>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={copyMarkdown}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
              >
                <Copy className="h-3.5 w-3.5" />
                {copied ? 'Copied!' : 'Copy Markdown'}
              </button>
              <button
                type="button"
                onClick={downloadMarkdown}
                className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-500 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-400"
              >
                <Download className="h-3.5 w-3.5" />
                Export Cheat Sheet (.md)
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {/* Formulas */}
            <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
              <h3 className="font-display text-sm font-bold text-indigo-300">
                Extracted Equations &amp; Formulas ({cheatSheet?.formulas?.length ?? 0})
              </h3>
              <div className="mt-3 space-y-2">
                {cheatSheet?.formulas?.length ? (
                  cheatSheet.formulas.map((f, i) => (
                    <div
                      key={i}
                      className="rounded-xl border border-slate-800 bg-slate-950/80 p-3 text-xs"
                    >
                      <code className="font-mono text-emerald-300">{f.formula}</code>
                      <p className="mt-1 text-[10px] text-slate-400">
                        {f.source} (p.{f.page})
                      </p>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-slate-400">No explicit equations detected in this selection.</p>
                )}
              </div>
            </div>

            {/* Glossary */}
            <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
              <h3 className="font-display text-sm font-bold text-emerald-300">
                Core Concept Glossary ({cheatSheet?.glossary?.length ?? 0})
              </h3>
              <div className="mt-3 space-y-2 max-h-96 overflow-y-auto pr-1">
                {(cheatSheet?.glossary || []).map((g, i) => (
                  <div
                    key={i}
                    className="rounded-xl border border-slate-800 bg-slate-950/75 p-3 text-xs"
                  >
                    <span className="font-bold text-white">{g.term}</span>
                    <p className="mt-1 text-slate-300 leading-relaxed">{g.definition}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: 7-DAY ADAPTIVE STUDY ROADMAP */}
      {subTab === 'planner' && (
        <div className="space-y-3">
          {(planData?.plan || []).map((item) => {
            const done = !!completedDays[item.day];
            return (
              <div
                key={item.day}
                className={`flex flex-wrap items-center justify-between gap-4 rounded-2xl border p-4 transition ${
                  done
                    ? 'border-emerald-500/30 bg-emerald-500/5 opacity-80'
                    : 'border-slate-800 bg-slate-900/75'
                }`}
              >
                <div className="flex items-start gap-3">
                  <button
                    type="button"
                    onClick={() => toggleDay(item.day)}
                    className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-lg border ${
                      done
                        ? 'border-emerald-400 bg-emerald-500 text-slate-950'
                        : 'border-slate-600 bg-slate-950 text-transparent hover:border-indigo-400'
                    }`}
                  >
                    <CheckCircle2 className="h-4 w-4" />
                  </button>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold text-indigo-300">{item.day}</span>
                      <span className="text-sm font-bold text-white">{item.phase}</span>
                      <span
                        className={`rounded-md px-2 py-0.5 text-[10px] font-semibold ${
                          item.priority === 'High'
                            ? 'bg-amber-500/15 text-amber-300 border border-amber-500/25'
                            : 'bg-slate-800 text-slate-300'
                        }`}
                      >
                        {item.priority} Priority
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-300">
                      Focus: <strong className="text-emerald-300">{item.focus_topic}</strong> · {item.activity}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-3">
                  <span className="inline-flex items-center gap-1 text-xs text-slate-400">
                    <CalendarCheck2 className="h-3.5 w-3.5" />
                    ~{item.estimated_minutes} min
                  </span>
                  <button
                    type="button"
                    onClick={() => onNavigateAction('chat', item.focus_topic)}
                    className="rounded-xl bg-indigo-500/20 px-3 py-1.5 text-xs font-semibold text-indigo-300 border border-indigo-500/30 hover:bg-indigo-500/30"
                  >
                    Study Now
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* TAB 3: AI ESSAY / DRAFT COACH */}
      {subTab === 'coach' && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          <form
            onSubmit={handleEvaluateDraft}
            className="space-y-3 rounded-2xl border border-slate-800 bg-slate-900/75 p-4"
          >
            <div className="flex items-center gap-2">
              <FileSearch className="h-4 w-4 text-indigo-400" />
              <h3 className="font-display text-sm font-bold text-white">
                Paste Your Revision Summary or Exam Answer
              </h3>
            </div>
            <input
              type="text"
              value={topicHint}
              onChange={(e) => setTopicHint(e.target.value)}
              placeholder="Optional topic hint (e.g. Backpropagation, Transformers, RAG)"
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white focus:border-indigo-500 focus:outline-none"
            />
            <textarea
              rows={8}
              value={draftText}
              onChange={(e) => setDraftText(e.target.value)}
              placeholder="Write your own notes or exam answer here. Our Sentence-Transformer + Readability NLP engine will check factual alignment against your study materials and highlight missing key terms..."
              className="w-full rounded-xl border border-slate-700 bg-slate-950 p-3 text-xs text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
            />
            {errorMsg && <p className="text-xs text-rose-300">{errorMsg}</p>}
            <button
              type="submit"
              disabled={evaluating || draftText.trim().length < 15}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-500 px-4 py-2.5 text-xs font-bold text-white hover:bg-indigo-400 disabled:opacity-40"
            >
              {evaluating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              Analyze Semantic Alignment &amp; Readability
            </button>
          </form>

          <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
            {draftReport ? (
              <div className="space-y-4 text-xs">
                <div className="grid grid-cols-3 gap-2.5">
                  <div className="rounded-xl border border-slate-800 bg-slate-950/75 p-3">
                    <span className="text-slate-400">RAG Alignment</span>
                    <p className="mt-1 font-mono text-xl font-extrabold text-emerald-300">
                      {draftReport.semantic_alignment}%
                    </p>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-slate-950/75 p-3">
                    <span className="text-slate-400">Readability</span>
                    <p className="mt-1 font-mono text-xl font-extrabold text-indigo-300">
                      {draftReport.readability_score}
                    </p>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-slate-950/75 p-3">
                    <span className="text-slate-400">Word Count</span>
                    <p className="mt-1 font-mono text-xl font-extrabold text-white">
                      {draftReport.word_count}
                    </p>
                  </div>
                </div>

                <p className="rounded-xl border border-indigo-500/25 bg-indigo-500/10 p-3 text-indigo-100">
                  {draftReport.verdict} (Writing Level: <strong>{draftReport.writing_level}</strong>)
                </p>

                {draftReport.suggested_missing_concepts?.length > 0 && (
                  <div>
                    <h4 className="font-semibold text-amber-300 mb-1.5">
                      Suggested Terms From Your Study Notes to Include:
                    </h4>
                    <div className="flex flex-wrap gap-1.5">
                      {draftReport.suggested_missing_concepts.map((term) => (
                        <span
                          key={term}
                          className="rounded-md bg-amber-500/15 px-2 py-0.5 text-amber-200 border border-amber-500/20"
                        >
                          + {term}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {draftReport.matched_sources?.length > 0 && (
                  <div>
                    <h4 className="font-semibold text-slate-300 mb-1.5">Closest Reference Sources:</h4>
                    <div className="space-y-1">
                      {draftReport.matched_sources.map((s, i) => (
                        <div key={i} className="flex justify-between rounded-lg bg-slate-950/70 px-3 py-1.5">
                          <span className="text-slate-200">{s.source} (p.{s.page})</span>
                          <span className="font-mono text-emerald-300">score {s.score}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div className="flex h-full items-center justify-center py-12 text-center text-xs text-slate-400">
                Submit a draft on the left to inspect semantic alignment, readability, and missing reference concepts.
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
