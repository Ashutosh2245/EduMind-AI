import { useEffect, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import {
  ArrowRight,
  Eye,
  EyeOff,
  GraduationCap,
  Loader2,
  Lock,
  Mail,
  Sparkles,
  Target,
  User,
} from 'lucide-react';
import { api } from '../services/api';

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
  const [errorMsg, setErrorMsg] = useState('');

  const googleBtnRef = useRef(null);
  const onAuthSuccessRef = useRef(onAuthSuccess);

  useEffect(() => {
    onAuthSuccessRef.current = onAuthSuccess;
  }, [onAuthSuccess]);

  useEffect(() => {
    let active = true;
    api
      .getAuthConfig()
      .then((cfg) => {
        if (active && cfg?.google_enabled && cfg?.google_client_id) {
          setGoogleClientId(cfg.google_client_id);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!googleClientId) return undefined;
    let cancelled = false;

    const tryInitGoogle = () => {
      if (cancelled) return true;
      const gsi = window.google?.accounts?.id;
      if (!gsi || !googleBtnRef.current) return false;

      gsi.initialize({
        client_id: googleClientId,
        callback: async (response) => {
          if (!response?.credential) return;
          setLoading(true);
          setErrorMsg('');
          try {
            const res = await api.loginWithGoogle(response.credential);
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
        width: 340,
        text: 'continue_with',
      });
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

        {/* Real Google Identity Services Sign-In */}
        <div className="mt-5">
          {googleClientId ? (
            <div className="flex flex-col items-center">
              <div ref={googleBtnRef} className="min-h-[42px] flex items-center justify-center" />
              {!googleReady && (
                <p className="mt-1 text-[11px] text-slate-400">Loading Google Sign-In...</p>
              )}
            </div>
          ) : (
            <div className="rounded-xl border border-slate-800 bg-slate-950/75 px-3.5 py-2.5 text-[11px] text-slate-400">
              <span className="font-semibold text-slate-200">Google Sign-In:</span> Backend mein{' '}
              <code className="font-mono text-indigo-300">GOOGLE_CLIENT_ID</code> set karte hi yahan official Google button active ho jayega.
            </div>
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
