import { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Layers, Loader2, RotateCw, Sparkles } from 'lucide-react';
import { api } from '../services/api';

const QUALITY_BUTTONS = [
  { quality: 1, label: 'Again', sub: '1d', cls: 'border-rose-500/30 bg-rose-500/10 text-rose-300 hover:bg-rose-500/20' },
  { quality: 3, label: 'Hard', sub: 'Review soon', cls: 'border-amber-500/30 bg-amber-500/10 text-amber-300 hover:bg-amber-500/20' },
  { quality: 4, label: 'Good', sub: 'SM-2 Step', cls: 'border-indigo-500/30 bg-indigo-500/10 text-indigo-300 hover:bg-indigo-500/20' },
  { quality: 5, label: 'Easy', sub: 'Boost ease', cls: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300 hover:bg-emerald-500/20' },
];

export default function FlashcardsPage({ onActivityCompleted }) {
  const [cards, setCards] = useState([]);
  const [idx, setIdx] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [loading, setLoading] = useState(false);
  const [statusMsg, setStatusMsg] = useState('');

  const loadCards = async () => {
    setLoading(true);
    try {
      const res = await api.getFlashcards(false);
      setCards(res.flashcards || []);
      setIdx(0);
      setFlipped(false);
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let mounted = true;
    api
      .getFlashcards(false)
      .then((res) => {
        if (mounted) {
          setCards(res.flashcards || []);
        }
      })
      .catch(() => {});
    return () => {
      mounted = false;
    };
  }, []);

  const handleGenerateMore = async () => {
    setLoading(true);
    try {
      const res = await api.generateFlashcards(null, 8);
      setStatusMsg(`Added ${res.created_count} new flashcards (Total: ${res.total_cards}).`);
      await loadCards();
    } catch (err) {
      setStatusMsg(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleReview = async (quality) => {
    const current = cards[idx];
    if (!current) return;
    try {
      const res = await api.reviewFlashcard(current.id, quality);
      setStatusMsg(
        `Scheduled next review in ${res.interval_days} day(s) · Ease factor ${res.ease_factor} (+${res.xp_awarded} XP)`
      );
      setCards((prev) =>
        prev.map((c) =>
          c.id === current.id
            ? { ...c, ease_factor: res.ease_factor, interval_days: res.interval_days }
            : c
        )
      );
      setFlipped(false);
      setIdx((prev) => (prev + 1) % cards.length);
      onActivityCompleted?.();
    } catch (err) {
      setStatusMsg(err.message);
    }
  };

  const currentCard = cards[idx];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-500/15 text-amber-300 border border-amber-500/20">
            <Layers className="h-5 w-5" />
          </div>
          <div>
            <h2 className="font-display text-base font-bold text-white">
              SM-2 Spaced Repetition Flashcards
            </h2>
            <p className="text-xs text-slate-400">
              Auto-mined from your uploaded study notes using NLP definition extraction
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={handleGenerateMore}
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-500 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-400 disabled:opacity-50"
        >
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
          Auto-Generate From Notes
        </button>
      </div>

      {statusMsg && (
        <div className="rounded-xl border border-indigo-500/30 bg-indigo-500/10 px-4 py-2 text-xs text-indigo-200">
          {statusMsg}
        </div>
      )}

      {currentCard ? (
        <div className="mx-auto max-w-2xl space-y-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>
              Card <strong className="text-white">{idx + 1}</strong> of {cards.length}
            </span>
            <span className="font-mono">
              Ease: {currentCard.ease_factor} · Interval: {currentCard.interval_days}d
            </span>
          </div>

          <motion.div
            onClick={() => setFlipped((f) => !f)}
            whileTap={{ scale: 0.99 }}
            className="cursor-pointer rounded-3xl border border-slate-700/80 bg-gradient-to-br from-slate-900 via-slate-900 to-indigo-950/60 p-8 shadow-2xl min-h-[260px] flex flex-col justify-between"
          >
            <div className="flex items-center justify-between text-[11px]">
              <span className="rounded-md bg-indigo-500/15 px-2.5 py-1 font-semibold text-indigo-300 border border-indigo-500/20">
                {currentCard.topic}
              </span>
              <span className="inline-flex items-center gap-1 text-slate-400">
                <RotateCw className="h-3.5 w-3.5" />
                Click card to flip
              </span>
            </div>

            <div className="my-6 text-center">
              <p className="text-[11px] uppercase tracking-widest text-slate-400 mb-2">
                {flipped ? 'Answer / Explanation' : 'Concept Prompt'}
              </p>
              <p className={`font-display ${flipped ? 'text-base text-emerald-200 leading-relaxed' : 'text-xl font-bold text-white'}`}>
                {flipped ? currentCard.back : currentCard.front}
              </p>
            </div>

            <div className="text-center text-[11px] text-slate-500">
              Source: {currentCard.source_doc}
            </div>
          </motion.div>

          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            {QUALITY_BUTTONS.map((btn) => (
              <button
                key={btn.quality}
                type="button"
                onClick={() => handleReview(btn.quality)}
                className={`rounded-xl border px-3 py-2.5 text-center transition ${btn.cls}`}
              >
                <div className="text-xs font-bold">{btn.label}</div>
                <div className="text-[10px] opacity-80">{btn.sub}</div>
              </button>
            ))}
          </div>
        </div>
      ) : (
        <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-10 text-center text-xs text-slate-400">
          No flashcards available yet. Click &ldquo;Auto-Generate From Notes&rdquo; above!
        </div>
      )}
    </div>
  );
}
