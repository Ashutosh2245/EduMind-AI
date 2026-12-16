import { useEffect, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import {
  ArrowRight,
  ExternalLink,
  Eye,
  EyeOff,
  GraduationCap,
  Loader2,
  Lock,
  Mail,
  RefreshCw,
  Sparkles,
  Target,
  User,
} from 'lucide-react';
import { api } from '../services/api';

function checkInIframe() {
  try {
    return window.self !== window.top;
  } catch {
    return true;
  }
}

export default function AuthPage({ onAuthSuccess, onContinueDemo, backendOnline }) {
  const [mode, setMode] = useState('login'); // 'login' | 'register'
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [learningGoal, setLearningGoal] = useState('Master Machine Learning, Deep Learning & Core CS');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [googleClientId, setGoogleClientId] = useState(
    import.meta.env.VITE_GOOGLE_CLIENT_ID || ''
  );
  const [googleReady, setGoogleReady] = useState(false);
  const [configChecked, setConfigChecked] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [inIframe] = useState(() => checkInIframe());

  const googleBtnRef = useRef(null);
  const tokenClientRef = useRef(null);
  const onAuthSuccessRef = useRef(onAuthSuccess);

  useEffect(() => {
    onAuthSuccessRef.current = onAuthSuccess;
  }, [onAuthSuccess]);

  const fetchAuthConfig = () => {
    api
      .getAuthConfig()
      .then((cfg) => {
        setConfigChecked(true);
        if (cfg?.google_enabled && cfg?.google_client_id) {
          setGoogleClientId(cfg.google_client_id);
        }
      })
      .catch(() => {
        setConfigChecked(true);
      });
  };

  useEffect(() => {
    let active = true;
    api
      .getAuthConfig()
      .then((cfg) => {
        if (!active) return;
        setConfigChecked(true);
        if (cfg?.google_enabled && cfg?.google_client_id) {
          setGoogleClientId(cfg.google_client_id);
        }
      })
      .catch(() => {
        if (active) setConfigChecked(true);
      });
    return () => {
      active = false;
    };
  }, [backendOnline]);

  useEffect(() => {
    if (!googleClientId) return undefined;
    let cancelled = false;

    const tryInitGoogle = () => {
      if (cancelled) return true;
      const gsi = window.google?.accounts?.id;
      const oauth2 = window.google?.accounts?.oauth2;
      if (!gsi || !googleBtnRef.current) return false;

      gsi.initialize({
        client_id: googleClientId,
        use_fedcm_for_prompt: false,
        callback: async (response) => {
          if (!response?.credential) return;
          setLoading(true);
          setErrorMsg('');
          try {
            const res = await api.loginWithGoogle({ credential: response.credential });
            onAuthSuccessRef.current(res.student);
          } catch (err) {
            setErrorMsg(err.message || 'Google Sign-In failed.');
          } finally {
            setLoading(false);
          }
        },
      });
      googleBtnRef.current.innerHTML = '';
      gsi.renderButton(googleBtnRef.current, {
        theme: 'filled_black',
        size: 'large',
        shape: 'pill',
        width: 320,
        text: 'continue_with',
      });

      if (oauth2) {
        tokenClientRef.current = oauth2.initTokenClient({
          client_id: googleClientId,
          scope: 'openid email profile',
          callback: async (tokenResponse) => {
            if (tokenResponse?.error) {
              setErrorMsg(`Google Popup error: ${tokenResponse.error}`);
              return;
            }
            if (!tokenResponse?.access_token) return;
            setLoading(true);
            setErrorMsg('');
            try {
              const res = await api.loginWithGoogle({
                access_token: tokenResponse.access_token,
              });
              onAuthSuccessRef.current(res.student);
            } catch (err) {
              setErrorMsg(err.message || 'Google Sign-In failed.');
            } finally {
              setLoading(false);
            }
          },
        });
      }

      setGoogleReady(true);
      return true;
    };

    if (tryInitGoogle()) return undefined;
    const poll = setInterval(() => {
      if (tryInitGoogle()) clearInterval(poll);
    }, 300);

    return () => {
      cancelled = true;
      clearInterval(poll);
    };
  }, [googleClientId]);

  const handleGooglePopup = () => {
    setErrorMsg('');
    if (!tokenClientRef.current) {
      setErrorMsg(
        `Google script is still loading or blocked. Ensure '${window.location.origin}' is added under Authorized JavaScript origins in Google Cloud Console.`
      );
      return;
    }
    tokenClientRef.current.requestAccessToken({ prompt: 'select_account' });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    setLoading(true);
    try {
      if (mode === 'register') {
        const res = await api.register({
          name: name.trim(),
          email: email.trim(),
          password,
          learning_goal: learningGoal.trim(),
        });
        onAuthSuccess(res.student);
      } else {
        const res = await api.login({
          email: email.trim(),
          password,
        });
        onAuthSuccess(res.student);
      }
    } catch (err) {
      setErrorMsg(err.message || 'Authentication failed.');
    } finally {
      setLoading(false);
    }
  };

  const originHint = typeof window !== 'undefined' ? window.location.origin : '';

  return (
    <div className="flex min-h-screen w-screen items-center justify-center bg-slate-950 p-4 bg-[radial-gradient(ellipse_at_top,_rgba(79,70,229,0.22),_transparent_55%)]">
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        className="w-full max-w-md rounded-3xl border border-slate-800 bg-slate-900/85 p-6 shadow-2xl backdrop-blur-xl sm:p-8"
      >
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-indigo-500 text-white shadow-lg shadow-indigo-500/30">
            <GraduationCap className="h-6 w-6" />
          </div>
          <div>
            <h1 className="font-display text-xl font-extrabold text-white">EduMind AI</h1>
            <p className="text-xs text-indigo-300">Deep Learning Virtual Teaching Assistant</p>
          </div>
        </div>

        {/* Hugging Face Iframe Helper */}
        {inIframe && (
          <div className="mt-4 flex items-center justify-between gap-2 rounded-xl border border-indigo-500/30 bg-indigo-500/10 px-3 py-2 text-[11px] text-indigo-200">
            <span>Google Sign-In works best outside embedded iframes.</span>
            <a
              href={typeof window !== 'undefined' ? window.location.href : '#'}
              target="_top"
              rel="noreferrer"
              className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-indigo-500 px-2.5 py-1 font-semibold text-white hover:bg-indigo-400"
            >
              Open Direct <ExternalLink className="h-3 w-3" />
            </a>
          </div>
        )}

        {/* Real Google Identity Services Sign-In */}
        <div className="mt-5">
          {googleClientId ? (
            <div className="flex flex-col items-center gap-2">
              <div ref={googleBtnRef} className="min-h-[42px] flex items-center justify-center" />
              <button
                type="button"
                onClick={handleGooglePopup}
                disabled={loading || !googleReady}
                className="inline-flex w-full max-w-[320px] items-center justify-center gap-2 rounded-full border border-slate-700 bg-slate-950/90 px-4 py-2 text-xs font-semibold text-slate-200 transition hover:border-indigo-400/60 hover:text-white disabled:opacity-50"
              >
                Continue with Google (Popup)
              </button>
              {!googleReady && (
                <p className="text-[11px] text-slate-400">Loading Google Sign-In...</p>
              )}
            </div>
          ) : (
            <div className="flex items-center justify-between gap-2 rounded-xl border border-slate-800 bg-slate-950/75 px-3.5 py-2.5 text-[11px] text-slate-400">
              <span>
                <span className="font-semibold text-slate-200">Google Sign-In:</span>{' '}
                {configChecked
                  ? 'Set GOOGLE_CLIENT_ID in Render env vars, or wait if Render is waking up.'
                  : 'Checking Google Sign-In config...'}
              </span>
              <button
                type="button"
                onClick={fetchAuthConfig}
                title="Refresh Google auth config"
                className="shrink-0 rounded-lg border border-slate-700 bg-slate-900 p-1.5 text-slate-300 hover:text-white"
              >
                <RefreshCw className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          {googleClientId && (
            <p className="mt-2 text-center text-[10px] text-slate-500">
              Origin: <code className="font-mono text-slate-400">{originHint}</code>
            </p>
          )}

          <div className="my-4 flex items-center gap-3 text-[11px] text-slate-500">
            <div className="h-px flex-1 bg-slate-800" />
            <span>or use email &amp; password</span>
            <div className="h-px flex-1 bg-slate-800" />
          </div>
        </div>

        {/* Mode Switcher */}
        <div className="grid grid-cols-2 rounded-xl border border-slate-800 bg-slate-950 p-1">
          {[
            { id: 'login', label: 'Sign In' },
            { id: 'register', label: 'Create Account' },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => {
                setMode(tab.id);
                setErrorMsg('');
              }}
              className={`rounded-lg py-2 text-xs font-semibold transition ${
                mode === tab.id ? 'bg-indigo-500 text-white shadow-sm' : 'text-slate-400 hover:text-white'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {backendOnline === false && (
          <div className="mt-4 rounded-xl border border-amber-500/30 bg-amber-500/10 px-3.5 py-2.5 text-[11px] text-amber-200">
            Backend server is currently unreachable or waking up. Sign-in requires the FastAPI backend to be running.
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-4 space-y-3.5">
          {mode === 'register' && (
            <div>
              <label className="text-[11px] font-medium text-slate-400">Full Name</label>
              <div className="mt-1 flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 focus-within:border-indigo-500">
                <User className="h-4 w-4 text-slate-500" />
                <input
                  type="text"
                  required
                  minLength={2}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Ashutosh Kumar"
                  className="w-full bg-transparent text-xs text-white placeholder-slate-500 focus:outline-none"
                />
              </div>
            </div>
          )}

          <div>
            <label className="text-[11px] font-medium text-slate-400">Email Address</label>
            <div className="mt-1 flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 focus-within:border-indigo-500">
              <Mail className="h-4 w-4 text-slate-500" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="student@college.edu"
                className="w-full bg-transparent text-xs text-white placeholder-slate-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="text-[11px] font-medium text-slate-400">Password</label>
            <div className="mt-1 flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 focus-within:border-indigo-500">
              <Lock className="h-4 w-4 text-slate-500" />
              <input
                type={showPassword ? 'text' : 'password'}
                required
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={mode === 'register' ? 'At least 6 characters' : 'Enter your password'}
                className="w-full bg-transparent text-xs text-white placeholder-slate-500 focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                className="text-slate-500 hover:text-slate-300"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          {mode === 'register' && (
            <div>
              <label className="text-[11px] font-medium text-slate-400">Learning Goal</label>
              <div className="mt-1 flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 focus-within:border-indigo-500">
                <Target className="h-4 w-4 text-slate-500" />
                <input
                  type="text"
                  value={learningGoal}
                  onChange={(e) => setLearningGoal(e.target.value)}
                  placeholder="Crack GATE / Master Deep Learning"
                  className="w-full bg-transparent text-xs text-white placeholder-slate-500 focus:outline-none"
                />
              </div>
            </div>
          )}

          {errorMsg && (
            <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
              {errorMsg}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-500 py-2.5 text-xs font-bold text-white shadow-lg shadow-indigo-500/25 transition hover:bg-indigo-400 disabled:opacity-50"
          >
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <ArrowRight className="h-4 w-4" />}
            {mode === 'register' ? 'Create Student Account' : 'Sign In to EduMind'}
          </button>
        </form>

        <div className="mt-5 border-t border-slate-800 pt-4 text-center">
          <button
            type="button"
            onClick={onContinueDemo}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 hover:text-emerald-300 transition"
          >
            <Sparkles className="h-3.5 w-3.5 text-emerald-400" />
            Continue as Guest / Demo Student
          </button>
        </div>
      </motion.div>
    </div>
  );
}
