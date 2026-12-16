import { useEffect, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import {
  Bot,
  ChevronDown,
  ChevronUp,
  Download,
  FileAudio,
  FileText,
  Languages,
  Mic,
  MicOff,
  RotateCcw,
  Send,
  Sparkles,
  User,
  Volume2,
  Loader2,
} from 'lucide-react';
import { api } from '../services/api';
import MarkdownView from '../components/MarkdownView';

const MODES = [
  { id: 'exam_ready', label: 'Exam-Ready', desc: 'Structured points & citations' },
  { id: 'beginner', label: 'Beginner ELI5', desc: 'Simple & intuitive analogies' },
  { id: 'deep_technical', label: 'Deep Technical', desc: 'Math & algorithmic depth' },
  { id: 'socratic', label: 'Socratic Tutor', desc: 'Hints & active recall' },
];

const STARTER_PROMPTS = {
  english: [
    'What is backpropagation and how does it update weights?',
    'Explain scaled dot-product self-attention in transformers',
    'Compare bagging vs boosting in supervised machine learning',
    'How does hybrid RAG combine FAISS and TF-IDF?',
  ],
  hinglish: [
    'Backpropagation ko Hinglish mein real-life example ke saath samjhao',
    'Overfitting aur Dropout ka asli zindagi example do',
    'Self-Attention transformers mein kaise kaam karta hai?',
    'RAG aur FAISS open-book exam ki tarah kaise kaam karte hain?',
  ],
};

export default function TutorChatPage({
  documents,
  initialPrompt,
  onActivityCompleted,
}) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState(initialPrompt || '');
  const [teachingMode, setTeachingMode] = useState('exam_ready');
  const [language, setLanguage] = useState('hinglish');
  const [sourceFilter, setSourceFilter] = useState('All');
  const [loading, setLoading] = useState(false);
  const [listening, setListening] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [speakingIdx, setSpeakingIdx] = useState(null);
  const [expandedSources, setExpandedSources] = useState({});
  const [errorMsg, setErrorMsg] = useState('');

  const bottomRef = useRef(null);
  const recognitionRef = useRef(null);
  const audioInputRef = useRef(null);
  const idCounterRef = useRef(1);

  useEffect(() => {
    api
      .getChatHistory('default-session')
      .then((res) => {
        if (res.messages?.length) {
          setMessages(res.messages);
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  const sendQuestion = async (overrideText = null) => {
    const query = (overrideText ?? input).trim();
    if (!query || loading) return;

    setErrorMsg('');
    if (!overrideText) setInput('');

    idCounterRef.current += 1;
    const optimisticUser = {
      id: `u-${idCounterRef.current}`,
      role: 'user',
      content: query,
    };
    setMessages((prev) => [...prev, optimisticUser]);
    setLoading(true);

    try {
      const res = await api.chat({
        question: query,
        session_id: 'default-session',
        teaching_mode: teachingMode,
        language,
        source_filter: sourceFilter === 'All' ? null : sourceFilter,
        top_k: 4,
      });

      idCounterRef.current += 1;
      const assistantMsg = {
        id: `a-${idCounterRef.current}`,
        role: 'assistant',
        content: res.answer,
        intent: res.intent,
        intent_confidence: res.intent_confidence,
        bloom_level: res.bloom_level,
        bloom_confidence: res.bloom_confidence,
        topic: res.topic,
        grounded_confidence: res.grounded_confidence,
        generator_backend: res.generator_backend,
        teaching_mode: res.teaching_mode,
        sources: res.sources || [],
        xp_awarded: res.xp_awarded,
      };
      setMessages((prev) => [...prev, assistantMsg]);
      onActivityCompleted?.();
    } catch (err) {
      setErrorMsg(err.message || 'Could not reach the FastAPI backend.');
    } finally {
      setLoading(false);
    }
  };

  const toggleLiveMic = () => {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      setErrorMsg('Live browser speech recognition is unavailable here; try uploading a WAV audio clip.');
      return;
    }
    if (listening && recognitionRef.current) {
      recognitionRef.current.stop();
      setListening(false);
      return;
    }
    const rec = new SpeechRec();
    rec.lang = 'en-US';
    rec.interimResults = false;
    rec.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript || '';
      if (transcript) {
        setInput((prev) => (prev ? `${prev} ${transcript}` : transcript));
      }
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    recognitionRef.current = rec;
    setListening(true);
    rec.start();
  };

  const handleAudioUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setTranscribing(true);
    setErrorMsg('');
    try {
      const res = await api.transcribeAudio(file, file.name);
      if (res.transcript) {
        setInput(res.transcript);
      }
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setTranscribing(false);
      e.target.value = '';
    }
  };

  const speakAnswer = async (text, idx) => {
    setSpeakingIdx(idx);
    try {
      const blob = await api.synthesizeSpeech(text, language === 'hinglish' ? 'co.in' : 'com');
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audio.onended = () => {
        setSpeakingIdx(null);
        URL.revokeObjectURL(url);
      };
      await audio.play();
    } catch {
      if ('speechSynthesis' in window) {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(text.replace(/[#*`]/g, ''));
        utter.onend = () => setSpeakingIdx(null);
        window.speechSynthesis.speak(utter);
      } else {
        setSpeakingIdx(null);
      }
    }
  };

  const exportChatNotes = () => {
    if (!messages.length) return;
    const md = messages
      .map((m) =>
        m.role === 'user'
          ? `## Student Question\n${m.content}`
          : `### AI Tutor (${m.topic || 'General'} · ${m.bloom_level || 'Understand'})\n${m.content}`
      )
      .join('\n\n---\n\n');
    const blob = new Blob([`# EduMind AI Study Session Notes\n\n${md}`], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'AI_Tutor_Study_Notes.md';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="flex h-full flex-col gap-4">
      {/* Top Pedagogical Control Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800/80 bg-slate-900/70 p-3.5">
        <div className="flex flex-wrap items-center gap-1.5">
          {MODES.map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => setTeachingMode(m.id)}
              title={m.desc}
              className={`rounded-xl px-3 py-1.5 text-xs font-semibold transition-all ${
                teachingMode === m.id
                  ? 'bg-indigo-500 text-white shadow-md shadow-indigo-500/25'
                  : 'bg-slate-800/70 text-slate-300 hover:bg-slate-800'
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Language Switcher: English / Hinglish */}
          <div className="flex items-center rounded-xl border border-slate-700 bg-slate-950 p-0.5 text-xs">
            <Languages className="ml-2 mr-1 h-3.5 w-3.5 text-emerald-400" />
            {[
              { id: 'english', label: 'English' },
              { id: 'hinglish', label: 'Hinglish' },
            ].map((lang) => (
              <button
                key={lang.id}
                type="button"
                onClick={() => setLanguage(lang.id)}
                className={`rounded-lg px-2.5 py-1 font-semibold transition ${
                  language === lang.id
                    ? 'bg-emerald-500 text-slate-950'
                    : 'text-slate-300 hover:text-white'
                }`}
              >
                {lang.label}
              </button>
            ))}
          </div>

          <FileText className="h-4 w-4 text-slate-400" />
          <select
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-200 focus:border-indigo-500 focus:outline-none"
          >
            <option value="All">All Study Materials ({documents.length})</option>
            {documents.map((d) => (
              <option key={d.filename} value={d.filename}>
                {d.filename}
              </option>
            ))}
          </select>

          {messages.length > 0 && (
            <>
              <button
                type="button"
                onClick={exportChatNotes}
                title="Download conversation as Markdown study notes"
                className="inline-flex items-center gap-1 rounded-xl border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-200 hover:border-indigo-500/50"
              >
                <Download className="h-3.5 w-3.5 text-emerald-400" />
                Export
              </button>
              <button
                type="button"
                onClick={() => setMessages([])}
                title="Clear view for a fresh topic"
                className="inline-flex items-center gap-1 rounded-xl border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-300 hover:border-slate-500"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Clear
              </button>
            </>
          )}
        </div>
      </div>

      {/* Chat Stream */}
      <div className="flex-1 overflow-y-auto rounded-2xl border border-slate-800/80 bg-slate-900/45 p-4 space-y-4">
        {messages.length === 0 && !loading && (
          <div className="flex h-full flex-col items-center justify-center py-8 text-center">
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-500/15 border border-indigo-500/25 text-indigo-400">
              <Sparkles className="h-7 w-7" />
            </div>
            <h2 className="mt-4 font-display text-xl font-bold text-white">
              Ask Your Deep Learning Tutor Anything
            </h2>
            <p className="mt-1.5 max-w-lg text-sm text-slate-400">
              Every question runs through our <span className="text-indigo-300 font-medium">PyTorch Multi-Task Intent & Bloom Classifier</span> and{' '}
              <span className="text-emerald-300 font-medium">Hybrid FAISS + TF-IDF RAG Engine</span>.
            </p>
            <div className="mt-6 grid w-full max-w-2xl grid-cols-1 gap-2.5 sm:grid-cols-2">
              {STARTER_PROMPTS[language].map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => sendQuestion(prompt)}
                  className="rounded-xl border border-slate-800 bg-slate-950/70 p-3 text-left text-xs text-slate-300 transition hover:border-indigo-500/40 hover:bg-slate-900 hover:text-white"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, idx) => {
          const isUser = msg.role === 'user';
          const isExpanded = !!expandedSources[idx];
          return (
            <motion.div
              key={msg.id || idx}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              className={`flex gap-3 ${isUser ? 'justify-end' : 'justify-start'}`}
            >
              {!isUser && (
                <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-indigo-500/20 border border-indigo-400/30 text-indigo-300">
                  <Bot className="h-4 w-4" />
                </div>
              )}

              <div
                className={`max-w-3xl rounded-2xl px-4 py-3 ${
                  isUser
                    ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-600/20'
                    : 'border border-slate-800 bg-slate-950/85 text-slate-100'
                }`}
              >
                {!isUser && (msg.intent || msg.bloom_level) && (
                  <div className="mb-2.5 flex flex-wrap items-center gap-1.5 border-b border-slate-800/80 pb-2 text-[11px]">
                    <span className="rounded-md bg-indigo-500/15 px-2 py-0.5 font-medium text-indigo-300 border border-indigo-500/20">
                      Intent: {msg.intent}
                      {msg.intent_confidence ? ` (${Math.round(msg.intent_confidence * 100)}%)` : ''}
                    </span>
                    <span className="rounded-md bg-emerald-500/15 px-2 py-0.5 font-medium text-emerald-300 border border-emerald-500/20">
                      Bloom: {msg.bloom_level}
                    </span>
                    {msg.topic && (
                      <span className="rounded-md bg-amber-500/15 px-2 py-0.5 font-medium text-amber-300 border border-amber-500/20">
                        {msg.topic}
                      </span>
                    )}
                    {typeof msg.grounded_confidence === 'number' && msg.grounded_confidence > 0 && (
                      <span className="rounded-md bg-slate-800 px-2 py-0.5 font-mono text-slate-300">
                        RAG {Math.round(msg.grounded_confidence * 100)}%
                      </span>
                    )}
                    <button
                      type="button"
                      onClick={() => speakAnswer(msg.content, idx)}
                      className="ml-auto inline-flex items-center gap-1 rounded-md bg-slate-800/90 px-2 py-0.5 text-slate-200 hover:bg-indigo-500/25 hover:text-indigo-200"
                    >
                      <Volume2 className={`h-3 w-3 ${speakingIdx === idx ? 'animate-pulse text-emerald-400' : ''}`} />
                      {speakingIdx === idx ? 'Playing...' : 'Listen'}
                    </button>
                  </div>
                )}

                {isUser ? (
                  <p className="text-sm leading-relaxed">{msg.content}</p>
                ) : (
                  <MarkdownView content={msg.content} />
                )}

                {!isUser && msg.sources?.length > 0 && (
                  <div className="mt-3 border-t border-slate-800/80 pt-2">
                    <button
                      type="button"
                      onClick={() =>
                        setExpandedSources((prev) => ({ ...prev, [idx]: !prev[idx] }))
                      }
                      className="inline-flex items-center gap-1.5 text-xs font-medium text-indigo-300 hover:text-indigo-200"
                    >
                      {isExpanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                      {msg.sources.length} Grounded Source Passages & Evidence Spans
                    </button>

                    {isExpanded && (
                      <div className="mt-2 space-y-2">
                        {msg.sources.map((src, sIdx) => (
                          <div
                            key={sIdx}
                            className="rounded-xl border border-slate-800 bg-slate-900/90 p-2.5 text-xs"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
                              <span className="font-semibold text-slate-200">
                                {src.source} — Page {src.page}
                              </span>
                              <span className="font-mono text-emerald-300">
                                Hybrid {src.score} | Evidence {src.evidence_score}
                              </span>
                            </div>
                            <p className="mt-1.5 rounded-lg bg-emerald-500/10 border border-emerald-500/20 px-2.5 py-1.5 text-emerald-200">
                              “{src.best_evidence}”
                            </p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>

              {isUser && (
                <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-slate-800 text-slate-200">
                  <User className="h-4 w-4" />
                </div>
              )}
            </motion.div>
          );
        })}

        {loading && (
          <div className="flex items-center gap-2.5 text-xs text-indigo-300">
            <Loader2 className="h-4 w-4 animate-spin" />
            Running PyTorch Intent Classifier, Hybrid FAISS Search & Evidence Reranking...
          </div>
        )}
        {!loading && messages.length > 0 && messages[messages.length - 1]?.role === 'assistant' && (
          <div className="flex flex-wrap items-center gap-2 pt-1">
            <span className="text-[11px] text-slate-500">Quick follow-ups:</span>
            {(language === 'hinglish'
              ? [
                  'Iska ek aur real-life example do',
                  'Bilkul beginner Hinglish mein samjhao',
                  'Exam mein iske 3 main points kya likhun?',
                ]
              : [
                  'Explain that more simply with an analogy',
                  'Give a concrete example for this',
                  'What are common exam mistakes on this topic?',
                ]
            ).map((chip) => (
              <button
                key={chip}
                type="button"
                onClick={() => sendQuestion(chip)}
                className="rounded-full border border-slate-700/80 bg-slate-950/75 px-3 py-1 text-[11px] text-slate-300 hover:border-indigo-500/50 hover:text-white"
              >
                {chip}
              </button>
            ))}
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {errorMsg && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2 text-xs text-rose-200">
          {errorMsg}
        </div>
      )}

      {/* Composer */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendQuestion();
        }}
        className="flex items-center gap-2 rounded-2xl border border-slate-800 bg-slate-900/80 p-2.5"
      >
        <input
          ref={audioInputRef}
          type="file"
          accept=".wav,.mp3,.webm,.m4a"
          onChange={handleAudioUpload}
          className="hidden"
        />

        <button
          type="button"
          onClick={toggleLiveMic}
          title="Live Voice Dictation"
          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border transition ${
            listening
              ? 'border-rose-500/50 bg-rose-500/20 text-rose-300 animate-pulse'
              : 'border-slate-700 bg-slate-950 text-slate-300 hover:border-indigo-500/50 hover:text-white'
          }`}
        >
          {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
        </button>

        <button
          type="button"
          onClick={() => audioInputRef.current?.click()}
          disabled={transcribing}
          title="Transcribe Audio File via OpenAI Whisper"
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-slate-700 bg-slate-950 text-slate-300 transition hover:border-indigo-500/50 hover:text-white disabled:opacity-50"
        >
          {transcribing ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileAudio className="h-4 w-4" />}
        </button>

        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask a conceptual question, request an example, or enter a numerical problem..."
          className="flex-1 bg-transparent px-2 text-sm text-white placeholder-slate-500 focus:outline-none"
        />

        <button
          type="submit"
          disabled={!input.trim() || loading}
          className="inline-flex h-10 items-center gap-2 rounded-xl bg-indigo-500 px-4 text-xs font-semibold text-white shadow-lg shadow-indigo-500/25 transition hover:bg-indigo-400 disabled:opacity-40"
        >
          <Send className="h-3.5 w-3.5" />
          Ask AI
        </button>
      </form>
    </div>
  );
}
