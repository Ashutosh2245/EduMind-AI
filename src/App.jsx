import { useCallback, useEffect, useState } from 'react';
import { Menu, ServerCrash, X } from 'lucide-react';
import Sidebar from './components/Sidebar';
import AuthPage from './pages/AuthPage';
import TutorChatPage from './pages/TutorChatPage';
import QuizArenaPage from './pages/QuizArenaPage';
import StudyStudioPage from './pages/StudyStudioPage';
import KnowledgeBasePage from './pages/KnowledgeBasePage';
import ConceptGraphPage from './pages/ConceptGraphPage';
import SmartQuizPage from './pages/SmartQuizPage';
import FlashcardsPage from './pages/FlashcardsPage';
import AnalyticsPage from './pages/AnalyticsPage';
import { api, getAuthToken, getConfiguredApiBase } from './services/api';

function getInitialArenaCode() {
  try {
    const params = new URLSearchParams(window.location.search);
    return (params.get('arena') || '').trim().toUpperCase();
  } catch {
    return '';
  }
}

export default function App() {
  const [initialArenaCode] = useState(() => getInitialArenaCode());
  const [activeTab, setActiveTab] = useState(() => (getInitialArenaCode() ? 'arena' : 'tutor'));
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [currentUser, setCurrentUser] = useState(null);
  const [demoMode, setDemoMode] = useState(false);
  const [authChecked, setAuthChecked] = useState(() => !getAuthToken());
  const [health, setHealth] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [pendingPrompt, setPendingPrompt] = useState('');
  const [promptNonce, setPromptNonce] = useState(0);
  const [pendingQuizTopic, setPendingQuizTopic] = useState('');
  const [quizNonce, setQuizNonce] = useState(0);

  const isLocalHost =
    typeof window !== 'undefined' &&
    ['localhost', '127.0.0.1'].includes(window.location.hostname);

  const refreshWorkspace = useCallback(async () => {
    try {
      const [h, d, a] = await Promise.all([
        api.getHealth(),
        api.getDocuments(),
        api.getAnalytics(),
      ]);
      setHealth(h);
      setDocuments(d.documents || []);
      setAnalytics(a);
    } catch {
      setHealth(null);
    }
  }, []);

  useEffect(() => {
    let active = true;
    const token = getAuthToken();

    api
      .getHealth()
      .then((h) => {
        if (active) setHealth(h);
      })
      .catch(() => {
        if (active) setHealth(null);
      });

    if (token) {
      api
        .me()
        .then((user) => {
          if (!active) return;
          setCurrentUser(user);
          setAuthChecked(true);
          return refreshWorkspace();
        })
        .catch(() => {
          if (!active) return;
          api.logout();
          setCurrentUser(null);
          setAuthChecked(true);
        });
    }

    return () => {
      active = false;
    };
  }, [refreshWorkspace]);

  const handleAuthSuccess = (student) => {
    setCurrentUser(student);
    setDemoMode(false);
    setAuthChecked(true);
    refreshWorkspace();
  };

  const handleContinueDemo = () => {
    setDemoMode(true);
    refreshWorkspace();
  };

  const handleLogout = () => {
    api.logout();
    setCurrentUser(null);
    setDemoMode(false);
    setAnalytics(null);
  };

  if (!authChecked) {
    return (
      <div className="flex h-screen w-screen items-center justify-center bg-slate-950 text-xs text-slate-400">
        Verifying your student session...
      </div>
    );
  }

  if (!currentUser && !demoMode) {
    return (
      <AuthPage
        onAuthSuccess={handleAuthSuccess}
        onContinueDemo={handleContinueDemo}
        backendOnline={health !== null}
      />
    );
  }

  const handleAskInTutor = (promptText) => {
    setPendingPrompt(promptText);
    setPromptNonce((n) => n + 1);
    setActiveTab('tutor');
    setMobileMenuOpen(false);
  };

  const handleQuizConcept = (topicName) => {
    setPendingQuizTopic(topicName);
    setQuizNonce((n) => n + 1);
    setActiveTab('quiz');
    setMobileMenuOpen(false);
  };

  const handleNavigateAction = (actionType, targetTopic) => {
    if (actionType === 'quiz') {
      handleQuizConcept(targetTopic);
    } else if (actionType === 'flashcards') {
      setActiveTab('flashcards');
    } else {
      handleAskInTutor(`Help me review ${targetTopic} with key concepts and examples.`);
    }
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-slate-950 text-slate-100">
      {/* Desktop Sidebar */}
      <div className="hidden lg:block lg:h-full">
        <Sidebar
          activeTab={activeTab}
          setActiveTab={setActiveTab}
          health={health}
          analytics={analytics}
          currentUser={currentUser}
          onLogout={handleLogout}
        />
      </div>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-72 bg-slate-900">
            <Sidebar
              activeTab={activeTab}
              setActiveTab={(tab) => {
                setActiveTab(tab);
                setMobileMenuOpen(false);
              }}
              health={health}
              analytics={analytics}
              currentUser={currentUser}
              onLogout={handleLogout}
            />
          </div>
          <button
            type="button"
            aria-label="Close navigation"
            onClick={() => setMobileMenuOpen(false)}
            className="flex-1 bg-black/60 backdrop-blur-xs"
          />
        </div>
      )}

      {/* Main Content Workspace */}
      <main className="flex flex-1 flex-col overflow-hidden bg-[radial-gradient(ellipse_at_top_right,_rgba(79,70,229,0.12),_transparent_50%)]">
        {/* Mobile Header */}
        <header className="flex items-center justify-between border-b border-slate-800/80 px-4 py-3 lg:hidden">
          <span className="font-display text-sm font-bold text-white">EduMind AI Tutor</span>
          <button
            type="button"
            onClick={() => setMobileMenuOpen((v) => !v)}
            className="rounded-lg border border-slate-700 bg-slate-900 p-1.5 text-slate-200"
          >
            {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </header>

        {/* Backend Offline Notice */}
        {health === null && (
          <div className="mx-4 mt-4 flex items-center justify-between gap-3 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200">
            <span className="flex items-center gap-2">
              <ServerCrash className="h-4 w-4 shrink-0 text-amber-400" />
              {isLocalHost ? (
                <>
                  FastAPI ML backend is not reachable at port 8000. Run{' '}
                  <code className="rounded bg-slate-950 px-1.5 py-0.5 font-mono text-amber-100">
                    python -m uvicorn backend.api.main:app --reload --port 8000
                  </code>
                </>
              ) : (
                <>
                  ML backend (<code className="font-mono">{getConfiguredApiBase()}</code>) is waking up or unreachable. Deploy the FastAPI backend on Render and build <code className="font-mono">dist/</code> with <code className="font-mono">VITE_API_BASE</code>.
                </>
              )}
            </span>
            <button
              type="button"
              onClick={refreshWorkspace}
              className="shrink-0 rounded-lg bg-amber-500/20 px-2.5 py-1 font-semibold hover:bg-amber-500/30"
            >
              Retry
            </button>
          </div>
        )}

        <div className="flex-1 overflow-y-auto p-4 sm:p-6">
          {activeTab === 'tutor' && (
            <TutorChatPage
              key={`tutor-${promptNonce}`}
              documents={documents}
              initialPrompt={pendingPrompt}
              onActivityCompleted={refreshWorkspace}
            />
          )}

          {activeTab === 'arena' && (
            <QuizArenaPage
              documents={documents}
              studentName={currentUser?.name || analytics?.student?.name}
              initialRoomCode={initialArenaCode}
              onAskTutor={handleAskInTutor}
              onActivityCompleted={refreshWorkspace}
            />
          )}

          {activeTab === 'studio' && (
            <StudyStudioPage
              documents={documents}
              onNavigateAction={handleNavigateAction}
            />
          )}

          {activeTab === 'documents' && (
            <KnowledgeBasePage
              documents={documents}
              onRefresh={refreshWorkspace}
              onAskAboutDoc={handleAskInTutor}
            />
          )}

          {activeTab === 'graph' && (
            <ConceptGraphPage
              documents={documents}
              onAskConcept={handleAskInTutor}
              onQuizConcept={handleQuizConcept}
            />
          )}

          {activeTab === 'quiz' && (
            <SmartQuizPage
              key={`quiz-${quizNonce}`}
              documents={documents}
              initialTopic={pendingQuizTopic}
              onActivityCompleted={refreshWorkspace}
            />
          )}

          {activeTab === 'flashcards' && (
            <FlashcardsPage onActivityCompleted={refreshWorkspace} />
          )}

          {activeTab === 'analytics' && (
            <AnalyticsPage
              analytics={analytics}
              onRefresh={refreshWorkspace}
              onNavigateAction={handleNavigateAction}
            />
          )}
        </div>
      </main>
    </div>
  );
}
