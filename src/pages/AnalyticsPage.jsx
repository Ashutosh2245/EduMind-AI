import { useState } from 'react';
import {
  AlertTriangle,
  Award,
  BarChart3,
  CheckCircle2,
  Compass,
  Save,
  TrendingUp,
} from 'lucide-react';
import { api } from '../services/api';

export default function AnalyticsPage({ analytics, onRefresh, onNavigateAction }) {
  const [draftName, setDraftName] = useState(null);
  const [draftGoal, setDraftGoal] = useState(null);
  const [savedMsg, setSavedMsg] = useState('');

  const name = draftName ?? analytics?.student?.name ?? '';
  const goal = draftGoal ?? analytics?.student?.learning_goal ?? '';

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    try {
      await api.updateStudent({ name, learning_goal: goal });
      setSavedMsg('Student profile updated!');
      setDraftName(null);
      setDraftGoal(null);
      await onRefresh();
    } catch {
      setSavedMsg('Failed to update profile.');
    }
  };

  if (!analytics) {
    return (
      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-8 text-center text-xs text-slate-400">
        Loading ML Readiness Analytics...
      </div>
    );
  }

  const readiness = analytics.exam_readiness_score ?? 0;
  const slope = analytics.learning_trend_slope ?? 0;
  const bloomEntries = Object.entries(analytics.bloom_distribution || {});

  return (
    <div className="space-y-5 overflow-y-auto pr-1">
      {/* Top KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-2xl border border-indigo-500/25 bg-gradient-to-br from-indigo-500/15 to-slate-900 p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>ML Exam Readiness</span>
            <Award className="h-4 w-4 text-indigo-400" />
          </div>
          <p className="mt-2 font-display text-3xl font-extrabold text-white">{readiness}%</p>
          <div className="mt-2 h-1.5 w-full rounded-full bg-slate-800">
            <div
              className="h-1.5 rounded-full bg-indigo-400 transition-all"
              style={{ width: `${Math.min(100, readiness)}%` }}
            />
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Average Quiz Accuracy</span>
            <BarChart3 className="h-4 w-4 text-emerald-400" />
          </div>
          <p className="mt-2 font-display text-3xl font-extrabold text-emerald-300">
            {analytics.average_accuracy}%
          </p>
          <p className="mt-1 text-[11px] text-slate-400">
            Across {analytics.total_quizzes} graded assessments
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Learning Trend (OLS Slope)</span>
            <TrendingUp className="h-4 w-4 text-amber-400" />
          </div>
          <p className="mt-2 font-display text-3xl font-extrabold text-white">
            {slope >= 0 ? `+${slope}` : slope}%
          </p>
          <p className="mt-1 text-[11px] text-slate-400">Linear regression over quiz attempts</p>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Questions & Flashcards</span>
            <Compass className="h-4 w-4 text-sky-400" />
          </div>
          <p className="mt-2 font-display text-3xl font-extrabold text-white">
            {analytics.total_questions_asked}
          </p>
          <p className="mt-1 text-[11px] text-slate-400">
            {analytics.flashcard_stats?.due_now ?? 0} of {analytics.flashcard_stats?.total ?? 0} cards due
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* K-Means Topic Mastery */}
        <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
          <h3 className="font-display text-sm font-bold text-white">
            Topic Mastery & K-Means Clustering
          </h3>
          <div className="mt-3 space-y-2.5">
            {analytics.topic_breakdown?.length ? (
              analytics.topic_breakdown.map((t) => {
                const badgeCls =
                  t.status === 'Mastered'
                    ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/25'
                    : t.status === 'Developing'
                    ? 'bg-amber-500/15 text-amber-300 border-amber-500/25'
                    : 'bg-rose-500/15 text-rose-300 border-rose-500/25';
                return (
                  <div
                    key={t.topic}
                    className="rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-slate-100">{t.topic}</span>
                      <span className={`rounded-md border px-2 py-0.5 text-[10px] font-semibold ${badgeCls}`}>
                        {t.ml_cluster || t.status}
                      </span>
                    </div>
                    <div className="mt-2 flex items-center justify-between text-[11px] text-slate-400">
                      <span>Accuracy: {t.accuracy}%</span>
                      <span>{t.attempts} quizzes · {t.questions_asked} tutor questions</span>
                    </div>
                    <div className="mt-1.5 h-1.5 w-full rounded-full bg-slate-800">
                      <div
                        className="h-1.5 rounded-full bg-gradient-to-r from-indigo-500 to-emerald-400"
                        style={{ width: `${Math.min(100, t.accuracy)}%` }}
                      />
                    </div>
                  </div>
                );
              })
            ) : (
              <p className="text-xs text-slate-400">
                Ask questions or take a quiz to populate ML topic mastery clusters!
              </p>
            )}
          </div>
        </div>

        {/* Personalized Recommendations & Bloom Cognitive Distribution */}
        <div className="space-y-4">
          <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
            <h3 className="font-display text-sm font-bold text-white">
              AI Study Recommendations
            </h3>
            <div className="mt-3 space-y-2.5">
              {(analytics.recommendations || []).map((rec, i) => (
                <div
                  key={i}
                  className="flex items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-950/70 p-3 text-xs"
                >
                  <div>
                    <p className="font-semibold text-white">{rec.title}</p>
                    <p className="mt-0.5 text-slate-400">{rec.reason}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => onNavigateAction(rec.action_type, rec.target_topic)}
                    className="shrink-0 rounded-lg bg-indigo-500/20 px-3 py-1.5 font-semibold text-indigo-300 border border-indigo-500/30 hover:bg-indigo-500/30"
                  >
                    Start
                  </button>
                </div>
              ))}
            </div>

            {analytics.weak_concepts?.length > 0 && (
              <div className="mt-3 rounded-xl border border-amber-500/20 bg-amber-500/5 p-3 text-xs">
                <span className="inline-flex items-center gap-1.5 font-semibold text-amber-300">
                  <AlertTriangle className="h-3.5 w-3.5" />
                  Weak Concepts Detected:
                </span>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {analytics.weak_concepts.map((wc) => (
                    <span key={wc} className="rounded bg-amber-500/15 px-2 py-0.5 text-amber-200">
                      {wc}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
            <h3 className="font-display text-sm font-bold text-white">
              Bloom&apos;s Cognitive Engagement (PyTorch Classifier)
            </h3>
            <div className="mt-3 flex flex-wrap gap-2">
              {bloomEntries.length ? (
                bloomEntries.map(([level, count]) => (
                  <div
                    key={level}
                    className="rounded-xl border border-slate-800 bg-slate-950/70 px-3 py-2 text-xs"
                  >
                    <span className="text-slate-400">{level}: </span>
                    <span className="font-mono font-bold text-indigo-300">{count}</span>
                  </div>
                ))
              ) : (
                <p className="text-xs text-slate-400">
                  Ask questions in the AI Tutor to track your Remember → Evaluate cognitive levels.
                </p>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Quiz Accuracy Trend Chart & Recent Attempts */}
      {analytics.quiz_history?.length > 0 && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
            <h3 className="font-display text-sm font-bold text-white">
              Quiz Accuracy Progression
            </h3>
            <p className="text-[11px] text-slate-400">
              Chronological performance across your recent assessments
            </p>
            <div className="mt-3">
              {(() => {
                const pts = [...analytics.quiz_history].reverse();
                const w = 420;
                const h = 130;
                const pad = 16;
                const coords = pts.map((item, i) => {
                  const x =
                    pts.length === 1
                      ? w / 2
                      : pad + (i / (pts.length - 1)) * (w - pad * 2);
                  const y = h - pad - (Math.min(100, Math.max(0, item.accuracy)) / 100) * (h - pad * 2);
                  return { x, y, acc: item.accuracy, topic: item.topic };
                });
                const pathD = coords
                  .map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`)
                  .join(' ');
                return (
                  <svg viewBox={`0 0 ${w} ${h}`} className="h-36 w-full rounded-xl bg-slate-950/75 p-2 border border-slate-800/80">
                    <line x1={pad} y1={h - pad} x2={w - pad} y2={h - pad} stroke="#334155" strokeWidth="1" />
                    <line x1={pad} y1={pad} x2={w - pad} y2={pad} stroke="#1e293b" strokeDasharray="3 3" strokeWidth="1" />
                    {coords.length > 1 && (
                      <path d={pathD} fill="none" stroke="#818cf8" strokeWidth="2.5" strokeLinecap="round" />
                    )}
                    {coords.map((c, i) => (
                      <g key={i}>
                        <circle cx={c.x} cy={c.y} r="4.5" fill="#34d399" stroke="#0f172a" strokeWidth="1.5" />
                        <text x={c.x} y={c.y - 8} textAnchor="middle" fill="#cbd5e1" fontSize="9">
                          {Math.round(c.acc)}%
                        </text>
                      </g>
                    ))}
                  </svg>
                );
              })()}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
            <h3 className="font-display text-sm font-bold text-white">Recent Quiz History</h3>
            <div className="mt-3 max-h-40 overflow-y-auto space-y-1.5 pr-1">
              {analytics.quiz_history.slice(0, 8).map((q) => (
                <div
                  key={q.id}
                  className="flex items-center justify-between rounded-xl border border-slate-800 bg-slate-950/70 px-3 py-2 text-xs"
                >
                  <div className="min-w-0">
                    <p className="truncate font-semibold text-white">{q.topic}</p>
                    <p className="text-[10px] text-slate-400">
                      {q.question_type.toUpperCase()} · {q.difficulty}
                    </p>
                  </div>
                  <span className="font-mono font-bold text-emerald-300">{q.accuracy}%</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Student Profile Preferences */}
      <form
        onSubmit={handleSaveProfile}
        className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-display text-sm font-bold text-white">Student Profile & Learning Goal</h3>
          {savedMsg && (
            <span className="inline-flex items-center gap-1 text-xs text-emerald-300">
              <CheckCircle2 className="h-3.5 w-3.5" />
              {savedMsg}
            </span>
          )}
        </div>
        <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
          <input
            type="text"
            value={name}
            onChange={(e) => setDraftName(e.target.value)}
            placeholder="Student Name"
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white focus:border-indigo-500 focus:outline-none"
          />
          <input
            type="text"
            value={goal}
            onChange={(e) => setDraftGoal(e.target.value)}
            placeholder="Target Exam / Learning Goal"
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white focus:border-indigo-500 focus:outline-none"
          />
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-slate-800 px-4 py-2 text-xs font-semibold text-white border border-slate-700 hover:bg-slate-700"
          >
            <Save className="h-3.5 w-3.5" />
            Save Profile
          </button>
        </div>
      </form>
    </div>
  );
}
