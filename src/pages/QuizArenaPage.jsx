import { useEffect, useRef, useState } from 'react';
import confetti from 'canvas-confetti';
import {
  Bot,
  Check,
  Clock,
  Crown,
  Flame,
  Loader2,
  LogIn,
  MessageSquareCode,
  Play,
  PlusCircle,
  RefreshCw,
  Share2,
  SkipForward,
  Swords,
  Trophy,
  Users,
  Zap,
} from 'lucide-react';
import { api } from '../services/api';

const OPTION_STYLES = [
  { label: 'A', border: 'border-indigo-500/35 hover:border-indigo-400', badge: 'bg-indigo-500/20 text-indigo-300' },
  { label: 'B', border: 'border-emerald-500/35 hover:border-emerald-400', badge: 'bg-emerald-500/20 text-emerald-300' },
  { label: 'C', border: 'border-amber-500/35 hover:border-amber-400', badge: 'bg-amber-500/20 text-amber-300' },
  { label: 'D', border: 'border-rose-500/35 hover:border-rose-400', badge: 'bg-rose-500/20 text-rose-300' },
];

export default function QuizArenaPage({
  documents,
  studentName,
  initialRoomCode,
  onAskTutor,
  onActivityCompleted,
}) {
  const [playerName, setPlayerName] = useState(studentName || 'Student 1');
  const [joinCode, setJoinCode] = useState(initialRoomCode || '');
  const [lobbyData, setLobbyData] = useState({ active_rooms: [], recent_matches: [] });

  // Create room form
  const [roomTitle, setRoomTitle] = useState('ML & Deep Learning Showdown');
  const [topic, setTopic] = useState('All');
  const [difficulty, setDifficulty] = useState('medium');
  const [numQuestions, setNumQuestions] = useState(5);
  const [secondsPerQ, setSecondsPerQ] = useState(25);
  const [botCount, setBotCount] = useState(2);

  // Active arena session
  const [me, setMe] = useState(null);
  const [arena, setArena] = useState(null);
  const [selectedOpt, setSelectedOpt] = useState(null);
  const [timeLeft, setTimeLeft] = useState(0);
  const [wsConnected, setWsConnected] = useState(false);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  const wsRef = useRef(null);
  const confettiFiredRef = useRef(false);
  const lastQuestionIdxRef = useRef(-1);

  const availableTopics = Array.from(
    new Set([
      'All',
      ...documents.flatMap((d) => d.topics || []),
      'Neural Networks & Deep Learning',
      'Transformers & NLP',
      'Supervised Machine Learning',
    ])
  );

  const fetchLobby = () => {
    api
      .listArenaRooms()
      .then((res) => setLobbyData(res))
      .catch(() => {});
  };

  useEffect(() => {
    let active = true;
    api
      .listArenaRooms()
      .then((res) => {
        if (active) setLobbyData(res);
      })
      .catch(() => {});
    const timer = setInterval(() => {
      if (!arena) {
        api
          .listArenaRooms()
          .then((res) => {
            if (active) setLobbyData(res);
          })
          .catch(() => {});
      }
    }, 5000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [arena]);

  // WebSocket sync for live multiplayer state
  useEffect(() => {
    if (!arena?.room_code || !me?.player_id) return undefined;

    const roomCode = arena.room_code;
    const playerId = me.player_id;
    let closedByUser = false;
    let reconnectTimer = null;

    const connect = () => {
      if (closedByUser) return;
      try {
        const ws = new WebSocket(api.getArenaWsUrl(roomCode, playerId));
        wsRef.current = ws;
        ws.onopen = () => setWsConnected(true);
        ws.onmessage = (evt) => {
          try {
            const msg = JSON.parse(evt.data);
            if (msg.type === 'state' && msg.arena) {
              setArena(msg.arena);
              const qIdx = msg.arena.current_question?.index ?? -1;
              if (qIdx !== lastQuestionIdxRef.current) {
                lastQuestionIdxRef.current = qIdx;
                setSelectedOpt(null);
              }
              if (msg.arena.status === 'question') {
                setTimeLeft(msg.arena.current_question?.remaining_sec ?? msg.arena.seconds_per_question);
              }
              if (msg.arena.status === 'finished' && !confettiFiredRef.current) {
                confettiFiredRef.current = true;
                confetti({ particleCount: 90, spread: 75, origin: { y: 0.65 } });
                onActivityCompleted?.();
              }
            }
          } catch {
            // ignore malformed frame
          }
        };
        ws.onclose = () => {
          setWsConnected(false);
          wsRef.current = null;
          if (!closedByUser) {
            reconnectTimer = setTimeout(connect, 2500);
          }
        };
      } catch {
        setWsConnected(false);
        if (!closedByUser) {
          reconnectTimer = setTimeout(connect, 2500);
        }
      }
    };

    connect();

    // Lightweight safety poll in case WebSocket is blocked on a mobile/corporate proxy
    const fallbackPoll = setInterval(() => {
      if (!closedByUser && !wsRef.current) {
        api
          .getArenaRoom(roomCode)
          .then((res) => {
            if (res.arena) setArena(res.arena);
          })
          .catch(() => {});
      }
    }, 2500);

    return () => {
      closedByUser = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      clearInterval(fallbackPoll);
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [arena?.room_code, me?.player_id, onActivityCompleted]);

  // Smooth 1-second local countdown during active question
  useEffect(() => {
    if (arena?.status !== 'question') return undefined;
    const tick = setInterval(() => {
      setTimeLeft((prev) => Math.max(0, prev - 1));
    }, 1000);
    return () => clearInterval(tick);
  }, [arena?.status, arena?.current_question?.index]);

  const applyArenaUpdate = (nextArena) => {
    setArena(nextArena);
    const qIdx = nextArena?.current_question?.index ?? -1;
    if (qIdx !== lastQuestionIdxRef.current) {
      lastQuestionIdxRef.current = qIdx;
      setSelectedOpt(null);
    }
    if (nextArena?.status === 'question') {
      setTimeLeft(nextArena.current_question?.remaining_sec ?? nextArena.seconds_per_question);
    }
    if (nextArena?.status === 'finished' && !confettiFiredRef.current) {
      confettiFiredRef.current = true;
      confetti({ particleCount: 90, spread: 75, origin: { y: 0.65 } });
      onActivityCompleted?.();
    }
  };

  const handleCreateRoom = async (e) => {
    e.preventDefault();
    setBusy(true);
    setErrorMsg('');
    confettiFiredRef.current = false;
    lastQuestionIdxRef.current = -1;
    try {
      const res = await api.createArenaRoom({
        host_name: playerName.trim() || 'Host',
        title: roomTitle.trim() || 'AI Battle',
        topic,
        difficulty,
        num_questions: numQuestions,
        seconds_per_question: secondsPerQ,
        bot_count: botCount,
      });
      setMe(res.player);
      applyArenaUpdate(res.arena);
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleJoinRoom = async (codeOverride = null) => {
    const code = (codeOverride ?? joinCode).trim().toUpperCase();
    if (!code) return;
    setBusy(true);
    setErrorMsg('');
    confettiFiredRef.current = false;
    lastQuestionIdxRef.current = -1;
    try {
      const res = await api.joinArenaRoom(code, {
        player_name: playerName.trim() || 'Student',
      });
      setMe(res.player);
      applyArenaUpdate(res.arena);
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleStart = async () => {
    if (!arena || !me) return;
    setBusy(true);
    try {
      const res = await api.startArenaMatch(arena.room_code, me.player_id);
      applyArenaUpdate(res.arena);
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleNext = async () => {
    if (!arena || !me) return;
    setBusy(true);
    try {
      const res = await api.nextArenaStep(arena.room_code, me.player_id);
      applyArenaUpdate(res.arena);
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleAnswer = async (opt) => {
    if (!arena || !me || selectedOpt || arena.status !== 'question') return;
    setSelectedOpt(opt);
    try {
      const res = await api.submitArenaAnswer(arena.room_code, me.player_id, opt);
      applyArenaUpdate(res.arena);
    } catch (err) {
      setErrorMsg(err.message);
    }
  };

  const copyInviteLink = async () => {
    if (!arena) return;
    const shareUrl = `${window.location.origin}/?arena=${arena.room_code}`;
    try {
      await navigator.clipboard.writeText(shareUrl);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };

  const leaveRoom = () => {
    setArena(null);
    setMe(null);
    setSelectedOpt(null);
    setErrorMsg('');
    fetchLobby();
  };

  const isHost = !!(arena && me && arena.host_id === me.player_id);
  const myState = arena?.players?.find((p) => p.player_id === me?.player_id);
  const isLocalHost =
    typeof window !== 'undefined' &&
    ['localhost', '127.0.0.1'].includes(window.location.hostname);

  // ==================== VIEW 1: ARENA LOBBY BROWSER ====================
  if (!arena) {
    return (
      <div className="space-y-5 overflow-y-auto pr-1">
        {/* Hero Banner + Player Identity */}
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-emerald-500/25 bg-gradient-to-r from-indigo-500/15 via-slate-900 to-emerald-500/15 p-5">
          <div className="flex items-center gap-3.5">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-500 text-slate-950 shadow-lg shadow-emerald-500/30">
              <Swords className="h-6 w-6" />
            </div>
            <div>
              <h2 className="font-display text-xl font-extrabold text-white">
                Multiplayer AI Quiz Arena
              </h2>
              <p className="text-xs text-slate-300">
                Compete live with classmates via WebSockets — speed bonuses, answer streaks &amp; class-wide weak-topic analytics.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-950/80 px-3 py-2">
            <span className="text-xs text-slate-400">Your Arena Name:</span>
            <input
              type="text"
              value={playerName}
              onChange={(e) => setPlayerName(e.target.value)}
              maxLength={32}
              placeholder="Enter display name"
              className="w-40 bg-transparent text-xs font-bold text-white focus:outline-none"
            />
          </div>
        </div>

        {isLocalHost && (
        <div className="rounded-xl border border-indigo-500/25 bg-indigo-500/10 px-4 py-2 text-[11px] text-indigo-200">
          Playing on <code className="font-mono">localhost</code>: to let students join from anywhere in the world, run{' '}
          <code className="rounded bg-slate-950 px-1.5 py-0.5 font-mono text-emerald-300">share_global.bat</code>{' '}
          (or deploy via <code className="font-mono">Dockerfile</code> / Render) and share that public <code className="font-mono">https://</code> invite link.
        </div>
      )}

      {errorMsg && (
          <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200">
            {errorMsg}
          </div>
        )}

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          {/* Host Room Card */}
          <form
            onSubmit={handleCreateRoom}
            className="space-y-4 rounded-2xl border border-slate-800 bg-slate-900/75 p-5"
          >
            <div className="flex items-center gap-2">
              <PlusCircle className="h-5 w-5 text-indigo-400" />
              <h3 className="font-display text-base font-bold text-white">Host a Live Quiz Room</h3>
            </div>

            <div>
              <label className="text-[11px] font-medium text-slate-400">Arena Room Title</label>
              <input
                type="text"
                value={roomTitle}
                onChange={(e) => setRoomTitle(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white focus:border-indigo-500 focus:outline-none"
              />
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="text-[11px] font-medium text-slate-400">Study Topic</label>
                <select
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200 focus:border-indigo-500 focus:outline-none"
                >
                  {availableTopics.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-[11px] font-medium text-slate-400">Difficulty</label>
                <select
                  value={difficulty}
                  onChange={(e) => setDifficulty(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200 focus:border-indigo-500 focus:outline-none"
                >
                  <option value="easy">Easy</option>
                  <option value="medium">Medium</option>
                  <option value="hard">Hard</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="text-[11px] font-medium text-slate-400">Questions</label>
                <select
                  value={numQuestions}
                  onChange={(e) => setNumQuestions(Number(e.target.value))}
                  className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-slate-200"
                >
                  {[3, 5, 8, 10].map((n) => (
                    <option key={n} value={n}>
                      {n} Qs
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-[11px] font-medium text-slate-400">Timer / Q</label>
                <select
                  value={secondsPerQ}
                  onChange={(e) => setSecondsPerQ(Number(e.target.value))}
                  className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-slate-200"
                >
                  {[15, 25, 35, 45].map((s) => (
                    <option key={s} value={s}>
                      {s}s
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-[11px] font-medium text-slate-400">AI Bots</label>
                <select
                  value={botCount}
                  onChange={(e) => setBotCount(Number(e.target.value))}
                  className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-slate-200"
                >
                  <option value={0}>0 (PvP Only)</option>
                  <option value={1}>1 AI Bot</option>
                  <option value={2}>2 AI Bots</option>
                  <option value={3}>3 AI Bots</option>
                </select>
              </div>
            </div>

            <button
              type="submit"
              disabled={busy}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-500 px-4 py-2.5 text-xs font-bold text-white shadow-lg shadow-indigo-500/25 hover:bg-indigo-400 disabled:opacity-50"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Zap className="h-4 w-4" />}
              Create Arena &amp; Get Room Code
            </button>
          </form>

          {/* Join Room Card + Active Rooms */}
          <div className="flex flex-col justify-between space-y-4 rounded-2xl border border-slate-800 bg-slate-900/75 p-5">
            <div>
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <LogIn className="h-5 w-5 text-emerald-400" />
                  <h3 className="font-display text-base font-bold text-white">Join With Room Code</h3>
                </div>
                <button
                  type="button"
                  onClick={fetchLobby}
                  className="inline-flex items-center gap-1 text-[11px] text-slate-400 hover:text-white"
                >
                  <RefreshCw className="h-3 w-3" />
                  Refresh
                </button>
              </div>

              <div className="mt-3 flex gap-2">
                <input
                  type="text"
                  value={joinCode}
                  onChange={(e) => setJoinCode(e.target.value.toUpperCase())}
                  placeholder="Enter 6-char code (e.g. A7K9P2)"
                  maxLength={8}
                  className="flex-1 rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 font-mono text-sm uppercase tracking-widest text-white placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
                />
                <button
                  type="button"
                  disabled={!joinCode.trim() || busy}
                  onClick={() => handleJoinRoom()}
                  className="rounded-xl bg-emerald-500 px-5 py-2.5 text-xs font-bold text-slate-950 hover:bg-emerald-400 disabled:opacity-40"
                >
                  Join
                </button>
              </div>

              <div className="mt-5">
                <h4 className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  Live Open Rooms ({lobbyData.active_rooms?.length ?? 0})
                </h4>
                <div className="mt-2 space-y-2 max-h-48 overflow-y-auto">
                  {lobbyData.active_rooms?.length ? (
                    lobbyData.active_rooms.map((r) => (
                      <div
                        key={r.room_code}
                        className="flex items-center justify-between rounded-xl border border-slate-800 bg-slate-950/75 px-3.5 py-2.5 text-xs"
                      >
                        <div>
                          <p className="font-semibold text-white">{r.title}</p>
                          <p className="text-[11px] text-slate-400">
                            Code: <span className="font-mono text-emerald-300">{r.room_code}</span> · {r.players_count} players · {r.total_questions} Qs
                          </p>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleJoinRoom(r.room_code)}
                          className="rounded-lg bg-indigo-500/20 px-3 py-1.5 font-semibold text-indigo-300 border border-indigo-500/30 hover:bg-indigo-500/30"
                        >
                          Enter
                        </button>
                      </div>
                    ))
                  ) : (
                    <p className="rounded-xl border border-dashed border-slate-800 p-4 text-center text-xs text-slate-500">
                      No active rooms right now. Host one on the left, then open a second browser tab with a friend&apos;s name to test live multiplayer!
                    </p>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Hall of Fame */}
        {lobbyData.recent_matches?.length > 0 && (
          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
            <div className="flex items-center gap-2">
              <Trophy className="h-4 w-4 text-amber-400" />
              <h3 className="font-display text-sm font-bold text-white">Arena Hall of Fame</h3>
            </div>
            <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
              {lobbyData.recent_matches.slice(0, 6).map((m) => (
                <div
                  key={m.id}
                  className="rounded-xl border border-slate-800 bg-slate-950/75 p-3 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-white truncate">{m.title}</span>
                    <span className="font-mono text-[11px] text-slate-400">{m.room_code}</span>
                  </div>
                  <p className="mt-1.5 text-amber-300 font-semibold">
                    🏆 {m.winner_name} ({m.winner_score} pts)
                  </p>
                  <p className="mt-0.5 text-[11px] text-slate-400">
                    {m.participants_count} players · Class Avg {m.class_accuracy}%
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    );
  }

  // ==================== VIEW 2: INSIDE LIVE ARENA ROOM ====================
  const q = arena.current_question;
  const reveal = arena.round_reveal;

  return (
    <div className="flex h-full flex-col gap-4 overflow-y-auto pr-1">
      {/* Top Room Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-900/80 p-3.5">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-indigo-500/20 px-3 py-1.5 border border-indigo-500/30">
            <span className="text-[10px] uppercase tracking-wider text-indigo-300 block">Room Code</span>
            <span className="font-mono text-base font-extrabold tracking-widest text-white">
              {arena.room_code}
            </span>
          </div>
          <div>
            <h2 className="font-display text-sm font-bold text-white">{arena.title}</h2>
            <p className="text-[11px] text-slate-400">
              {arena.topic} · {arena.difficulty} ·{' '}
              <span className={wsConnected ? 'text-emerald-300' : 'text-amber-300'}>
                {wsConnected ? 'Live WebSocket Sync' : 'HTTP Sync'}
              </span>
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={copyInviteLink}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-indigo-500/50"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Share2 className="h-3.5 w-3.5" />}
            {copied ? 'Link Copied!' : 'Copy Invite Link'}
          </button>
          <button
            type="button"
            onClick={leaveRoom}
            className="rounded-xl border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-700"
          >
            Leave
          </button>
        </div>
      </div>

      {isLocalHost && (
        <div className="rounded-xl border border-indigo-500/25 bg-indigo-500/10 px-4 py-2 text-[11px] text-indigo-200">
          Playing on <code className="font-mono">localhost</code>: to let students join from anywhere in the world, run{' '}
          <code className="rounded bg-slate-950 px-1.5 py-0.5 font-mono text-emerald-300">share_global.bat</code>{' '}
          (or deploy via <code className="font-mono">Dockerfile</code> / Render) and share that public <code className="font-mono">https://</code> invite link.
        </div>
      )}

      {errorMsg && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-2 text-xs text-rose-200">
          {errorMsg}
        </div>
      )}

      <div className="grid flex-1 grid-cols-1 gap-4 lg:grid-cols-3">
        {/* Main Stage */}
        <div className="space-y-4 lg:col-span-2">
          {/* LOBBY STAGE */}
          {arena.status === 'lobby' && (
            <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-6 text-center space-y-5">
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-500/15 text-indigo-300 border border-indigo-500/25">
                <Users className="h-7 w-7" />
              </div>
              <div>
                <h3 className="font-display text-xl font-bold text-white">
                  Waiting in Arena Lobby ({arena.players_count} Joined)
                </h3>
                <p className="mt-1 text-xs text-slate-400">
                  Share room code <span className="font-mono font-bold text-emerald-300">{arena.room_code}</span> or open another tab &amp; enter this code so friends can join!
                </p>
              </div>

              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3">
                {arena.players.map((p) => (
                  <div
                    key={p.player_id}
                    className="flex items-center gap-2.5 rounded-xl border border-slate-800 bg-slate-950/80 p-3 text-left text-xs"
                  >
                    <span className="text-xl">{p.avatar}</span>
                    <div className="min-w-0">
                      <p className="truncate font-semibold text-white">{p.name}</p>
                      <span className="text-[10px] text-slate-400">
                        {p.is_host ? '👑 Host' : p.is_bot ? '🤖 AI Challenger' : '🎓 Student'}
                      </span>
                    </div>
                  </div>
                ))}
              </div>

              {isHost ? (
                <button
                  type="button"
                  onClick={handleStart}
                  disabled={busy}
                  className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-6 py-3 text-sm font-bold text-slate-950 shadow-lg shadow-emerald-500/25 hover:bg-emerald-400 disabled:opacity-50"
                >
                  <Play className="h-4 w-4" />
                  Start Live Quiz Battle ({arena.total_questions} Questions)
                </button>
              ) : (
                <p className="text-xs font-medium text-indigo-300 animate-pulse">
                  Waiting for the host to start the match...
                </p>
              )}
            </div>
          )}

          {/* QUESTION & REVEAL STAGE */}
          {(arena.status === 'question' || arena.status === 'reveal') && q && (
            <div className="space-y-4 rounded-2xl border border-slate-800 bg-slate-900/75 p-5">
              {/* Progress + Countdown */}
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-indigo-300">
                  Question {q.index + 1} / {q.total} · {q.topic}
                </span>
                <div className="flex items-center gap-3">
                  <span className="text-slate-400">
                    {arena.answered_count}/{arena.players_count} answered
                  </span>
                  <span
                    className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 font-mono font-bold ${
                      timeLeft <= 5 && arena.status === 'question'
                        ? 'bg-rose-500/20 text-rose-300 animate-pulse'
                        : 'bg-slate-800 text-white'
                    }`}
                  >
                    <Clock className="h-3.5 w-3.5" />
                    {arena.status === 'question' ? `${timeLeft}s` : 'Round Done'}
                  </span>
                </div>
              </div>

              {/* Timer Bar */}
              {arena.status === 'question' && (
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                  <div
                    className="h-full bg-gradient-to-r from-emerald-400 via-indigo-400 to-rose-400 transition-all duration-1000"
                    style={{ width: `${Math.min(100, (timeLeft / Math.max(1, q.time_limit)) * 100)}%` }}
                  />
                </div>
              )}

              <h3 className="font-display text-lg font-bold leading-snug text-white">
                {q.question}
              </h3>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {q.options.map((opt, idx) => {
                  const style = OPTION_STYLES[idx % OPTION_STYLES.length];
                  const isMine = selectedOpt === opt;
                  const isCorrect = reveal && reveal.correct_answer === opt;
                  const votes = reveal?.option_votes?.[opt] ?? 0;

                  let cardCls = `border bg-slate-950/80 ${style.border}`;
                  if (arena.status === 'question' && isMine) {
                    cardCls = 'border-2 border-indigo-400 bg-indigo-500/20';
                  } else if (reveal) {
                    if (isCorrect) {
                      cardCls = 'border-2 border-emerald-400 bg-emerald-500/15';
                    } else if (isMine) {
                      cardCls = 'border-2 border-rose-400 bg-rose-500/15';
                    } else {
                      cardCls = 'border border-slate-800 bg-slate-950/40 opacity-75';
                    }
                  }

                  return (
                    <button
                      key={opt}
                      type="button"
                      disabled={arena.status !== 'question' || !!selectedOpt}
                      onClick={() => handleAnswer(opt)}
                      className={`flex flex-col justify-between rounded-2xl p-4 text-left transition ${cardCls}`}
                    >
                      <div className="flex items-start gap-2.5">
                        <span className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-lg text-xs font-bold ${style.badge}`}>
                          {style.label}
                        </span>
                        <span className="text-sm font-medium text-white">{opt}</span>
                      </div>
                      {reveal && (
                        <div className="mt-2.5 flex items-center justify-between text-[11px] text-slate-300">
                          <span>{isCorrect ? '✓ Correct Answer' : isMine ? 'Your Pick' : ''}</span>
                          <span className="font-mono">{votes} vote(s)</span>
                        </div>
                      )}
                    </button>
                  );
                })}
              </div>

              {arena.status === 'question' && selectedOpt && (
                <div className="flex items-center justify-between rounded-xl border border-indigo-500/25 bg-indigo-500/10 px-4 py-2.5 text-xs text-indigo-200">
                  <span>Answer locked in! Waiting for other students...</span>
                  {isHost && (
                    <button
                      type="button"
                      onClick={handleNext}
                      className="rounded-lg bg-indigo-500 px-3 py-1 font-semibold text-white hover:bg-indigo-400"
                    >
                      Reveal Now
                    </button>
                  )}
                </div>
              )}

              {reveal && (
                <div className="space-y-3 rounded-xl border border-emerald-500/25 bg-slate-950/90 p-4 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold text-emerald-300">
                      Class Accuracy: {reveal.class_accuracy}%
                    </span>
                    {myState && (
                      <span className="font-mono font-bold text-amber-300">
                        +{myState.last_points_earned} pts this round
                      </span>
                    )}
                  </div>
                  <p className="text-slate-300 leading-relaxed">{reveal.explanation}</p>
                  {isHost && (
                    <button
                      type="button"
                      onClick={handleNext}
                      disabled={busy}
                      className="inline-flex items-center gap-2 rounded-xl bg-indigo-500 px-4 py-2 font-semibold text-white hover:bg-indigo-400"
                    >
                      <SkipForward className="h-4 w-4" />
                      {q.index + 1 >= q.total ? 'Show Final Podium' : 'Next Question'}
                    </button>
                  )}
                </div>
              )}
            </div>
          )}

          {/* FINAL PODIUM STAGE */}
          {arena.status === 'finished' && arena.final_summary && (
            <div className="space-y-5 rounded-2xl border border-amber-500/30 bg-gradient-to-b from-amber-500/10 via-slate-900 to-slate-950 p-6">
              <div className="text-center">
                <Crown className="mx-auto h-10 w-10 text-amber-400" />
                <h3 className="mt-2 font-display text-2xl font-extrabold text-white">
                  Arena Match Complete!
                </h3>
                <p className="text-xs text-slate-300">
                  Class Accuracy: <strong className="text-emerald-300">{arena.final_summary.class_accuracy}%</strong> · +30 XP saved to profile
                </p>
              </div>

              {/* Podium Top 3 */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                {arena.final_summary.podium.map((p, idx) => (
                  <div
                    key={p.player_id}
                    className={`rounded-2xl border p-4 text-center ${
                      idx === 0
                        ? 'border-amber-400/50 bg-amber-500/15'
                        : 'border-slate-800 bg-slate-950/75'
                    }`}
                  >
                    <div className="text-2xl">{idx === 0 ? '🥇' : idx === 1 ? '🥈' : '🥉'} {p.avatar}</div>
                    <p className="mt-1 font-display text-sm font-bold text-white">{p.name}</p>
                    <p className="font-mono text-lg font-extrabold text-emerald-300">{p.score} pts</p>
                    <p className="text-[11px] text-slate-400">
                      {p.correct_count}/{arena.total_questions} correct · Best streak {p.best_streak}
                    </p>
                  </div>
                ))}
              </div>

              {/* Hardest Question AI Tutor Debrief */}
              {arena.final_summary.hardest_question && (
                <div className="rounded-xl border border-slate-800 bg-slate-950/80 p-4 text-xs space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-amber-300">
                      Hardest Question ({arena.final_summary.hardest_question.accuracy}% class accuracy)
                    </span>
                    <button
                      type="button"
                      onClick={() =>
                        onAskTutor(
                          `Explain why the answer to "${arena.final_summary.hardest_question.question}" is "${arena.final_summary.hardest_question.correct_answer}" with a simple example.`
                        )
                      }
                      className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-500 px-3 py-1.5 font-semibold text-white hover:bg-indigo-400"
                    >
                      <MessageSquareCode className="h-3.5 w-3.5" />
                      Ask AI Tutor to Explain
                    </button>
                  </div>
                  <p className="text-slate-200">{arena.final_summary.hardest_question.question}</p>
                </div>
              )}

              <div className="text-center">
                <button
                  type="button"
                  onClick={leaveRoom}
                  className="rounded-xl bg-indigo-500 px-5 py-2.5 text-xs font-bold text-white hover:bg-indigo-400"
                >
                  Back to Arena Lobby
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Live Leaderboard Sidebar */}
        <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4 h-fit">
          <div className="flex items-center justify-between border-b border-slate-800 pb-3">
            <span className="flex items-center gap-2 font-display text-sm font-bold text-white">
              <Trophy className="h-4 w-4 text-amber-400" />
              Live Leaderboard
            </span>
            <span className="text-[11px] text-slate-400">{arena.players_count} players</span>
          </div>

          <div className="mt-3 space-y-2">
            {arena.players.map((p) => {
              const isSelf = p.player_id === me?.player_id;
              return (
                <div
                  key={p.player_id}
                  className={`flex items-center justify-between rounded-xl border px-3 py-2.5 text-xs ${
                    isSelf
                      ? 'border-indigo-400/50 bg-indigo-500/15'
                      : 'border-slate-800 bg-slate-950/70'
                  }`}
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <span className="font-mono text-slate-400 w-4">#{p.rank}</span>
                    <span className="text-base">{p.avatar}</span>
                    <div className="min-w-0">
                      <p className="truncate font-semibold text-white">
                        {p.name} {isSelf ? '(You)' : ''}
                      </p>
                      <div className="flex items-center gap-2 text-[10px] text-slate-400">
                        {p.is_bot && (
                          <span className="inline-flex items-center gap-0.5 text-indigo-300">
                            <Bot className="h-2.5 w-2.5" /> AI
                          </span>
                        )}
                        {p.streak >= 2 && (
                          <span className="inline-flex items-center gap-0.5 text-amber-300 font-semibold">
                            <Flame className="h-2.5 w-2.5" /> {p.streak}x
                          </span>
                        )}
                        {arena.status === 'question' && (
                          <span className={p.answered_current ? 'text-emerald-300' : 'text-slate-500'}>
                            {p.answered_current ? '✓ Locked' : 'Thinking...'}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                  <span className="font-mono font-bold text-emerald-300">{p.score}</span>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
