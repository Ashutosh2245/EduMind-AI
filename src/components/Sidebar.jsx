import {
  BarChart3,
  BookMarked,
  BookOpenCheck,
  BrainCircuit,
  Cpu,
  Flame,
  GraduationCap,
  Layers,
  LogOut,
  MessageSquareCode,
  Network,
  Sparkles,
  Swords,
} from 'lucide-react';

const NAV_ITEMS = [
  { id: 'tutor', label: 'AI Tutor & Voice', icon: MessageSquareCode, badge: 'RAG + DL' },
  { id: 'arena', label: 'Quiz Arena', icon: Swords, badge: 'LIVE PvP' },
  { id: 'studio', label: 'Study Studio', icon: BookMarked, badge: 'Kit + Plan' },
  { id: 'documents', label: 'Knowledge Base', icon: BookOpenCheck, badge: 'NLP' },
  { id: 'graph', label: 'Concept Graph', icon: Network, badge: 'PageRank' },
  { id: 'quiz', label: 'Smart Quiz & Grader', icon: BrainCircuit, badge: 'Semantic' },
  { id: 'flashcards', label: 'SM-2 Flashcards', icon: Layers, badge: 'Memory' },
  { id: 'analytics', label: 'ML Readiness Lab', icon: BarChart3, badge: 'K-Means' },
];

export default function Sidebar({
  activeTab,
  setActiveTab,
  health,
  analytics,
  currentUser,
  onLogout,
}) {
  const student = currentUser || analytics?.student;
  const xp = analytics?.student?.xp_points ?? student?.xp_points ?? 0;
  const level = Math.floor(xp / 150) + 1;
  const readiness = analytics?.exam_readiness_score ?? 0;
  const intentAcc = health?.nlp_model_metrics?.intent_accuracy
    ? `${Math.round(health.nlp_model_metrics.intent_accuracy * 100)}%`
    : '—';

  return (
    <aside className="flex h-full w-full flex-col justify-between border-r border-slate-800/80 bg-slate-900/75 p-4 backdrop-blur-xl lg:w-72">
      <div>
        {/* Brand */}
        <div className="flex items-center gap-3 rounded-2xl border border-indigo-500/20 bg-gradient-to-br from-indigo-500/15 via-slate-900 to-emerald-500/10 p-3.5">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-500 text-white shadow-lg shadow-indigo-500/30">
            <GraduationCap className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <h1 className="truncate font-display text-base font-bold tracking-tight text-white">
              EduMind AI
            </h1>
            <p className="truncate text-[11px] font-medium text-indigo-300">
              DL Virtual Teaching Assistant
            </p>
          </div>
        </div>

        {/* Student XP & Readiness Pill */}
        <div className="mt-4 grid grid-cols-2 gap-2">
          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-2.5">
            <div className="flex items-center justify-between text-[11px] text-slate-400">
              <span>Level {level}</span>
              <Flame className="h-3.5 w-3.5 text-amber-400" />
            </div>
            <p className="mt-0.5 text-sm font-bold text-white">{xp} XP</p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-2.5">
            <div className="flex items-center justify-between text-[11px] text-slate-400">
              <span>Readiness</span>
              <Sparkles className="h-3.5 w-3.5 text-emerald-400" />
            </div>
            <p className="mt-0.5 text-sm font-bold text-emerald-300">{readiness}%</p>
          </div>
        </div>

        {/* Navigation */}
        <nav className="mt-5 space-y-1.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveTab(item.id)}
                className={`group flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-left text-sm font-medium transition-all ${
                  isActive
                    ? 'bg-indigo-500/20 text-white border border-indigo-400/30 shadow-sm shadow-indigo-500/10'
                    : 'text-slate-400 hover:bg-slate-800/60 hover:text-slate-100 border border-transparent'
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon
                    className={`h-4 w-4 transition-colors ${
                      isActive ? 'text-indigo-400' : 'text-slate-500 group-hover:text-slate-300'
                    }`}
                  />
                  <span>{item.label}</span>
                </span>
                <span
                  className={`rounded-md px-1.5 py-0.5 text-[10px] font-semibold ${
                    isActive
                      ? 'bg-indigo-500/30 text-indigo-200'
                      : 'bg-slate-800 text-slate-400'
                  }`}
                >
                  {item.badge}
                </span>
              </button>
            );
          })}
        </nav>
      </div>

      {/* Live PyTorch & FAISS Telemetry */}
      <div className="mt-6 rounded-2xl border border-slate-800/90 bg-slate-950/75 p-3.5 text-xs">
        <div className="flex items-center justify-between">
          <span className="flex items-center gap-1.5 font-semibold text-slate-200">
            <Cpu className="h-3.5 w-3.5 text-indigo-400" />
            AI Engine Telemetry
          </span>
          <span
            className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
              health
                ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/20'
                : 'bg-rose-500/15 text-rose-300 border border-rose-500/20'
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                health ? 'bg-emerald-400 animate-pulse' : 'bg-rose-400'
              }`}
            />
            {health ? 'Online' : 'Offline'}
          </span>
        </div>

        <div className="mt-2.5 space-y-1.5 text-[11px] text-slate-400">
          <div className="flex justify-between">
            <span>Device</span>
            <span className="font-mono text-slate-200 uppercase">{health?.device || '—'}</span>
          </div>
          <div className="flex justify-between">
            <span>FAISS Chunks</span>
            <span className="font-mono text-slate-200">{health?.indexed_chunks ?? 0}</span>
          </div>
          <div className="flex justify-between">
            <span>PyTorch Intent Acc</span>
            <span className="font-mono text-emerald-300">{intentAcc}</span>
          </div>
        </div>

        {/* Logged-in Student & Logout */}
        <div className="mt-3 flex items-center justify-between gap-2 border-t border-slate-800/80 pt-3">
          <div className="flex items-center gap-2 min-w-0">
            {student?.avatar_url ? (
              <img
                src={student.avatar_url}
                alt={student.name}
                className="h-7 w-7 shrink-0 rounded-full border border-indigo-400/40 object-cover"
                referrerPolicy="no-referrer"
              />
            ) : null}
            <div className="min-w-0">
              <p className="truncate text-xs font-semibold text-white">
                {student?.name || 'Demo Student'}
              </p>
              <p className="truncate text-[10px] text-slate-400">
                {student?.email || 'Guest session'}
              </p>
            </div>
          </div>
          {onLogout && (
            <button
              type="button"
              onClick={onLogout}
              title="Sign Out / Switch Account"
              className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2 py-1 text-[11px] text-slate-300 hover:border-rose-500/40 hover:text-rose-200"
            >
              <LogOut className="h-3 w-3" />
              Exit
            </button>
          )}
        </div>
      </div>
    </aside>
  );
}
