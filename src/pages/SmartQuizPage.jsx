import { useState } from 'react';
import confetti from 'canvas-confetti';
import {
  Award,
  BrainCircuit,
  CheckCircle2,
  Loader2,
  Play,
  Sparkles,
  XCircle,
} from 'lucide-react';
import { api } from '../services/api';

export default function SmartQuizPage({
  documents,
  initialTopic,
  onActivityCompleted,
}) {
  const [questionType, setQuestionType] = useState('mcq');
  const [topic, setTopic] = useState(initialTopic || 'All');
  const [difficulty, setDifficulty] = useState('medium');
  const [numQuestions, setNumQuestions] = useState(5);
  const [questions, setQuestions] = useState([]);
  const [mcqAnswers, setMcqAnswers] = useState({});
  const [subjAnswers, setSubjAnswers] = useState({});
  const [mcqResult, setMcqResult] = useState(null);
  const [subjResult, setSubjResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [grading, setGrading] = useState(false);
  const [startTime, setStartTime] = useState(() => Date.now());
  const [errorMsg, setErrorMsg] = useState('');

  const availableTopics = Array.from(
    new Set([
      'All',
      ...(initialTopic ? [initialTopic] : []),
      ...documents.flatMap((d) => d.topics || []),
      'Neural Networks & Deep Learning',
      'Transformers & NLP',
      'Supervised Machine Learning',
    ])
  );

  const handleGenerate = async () => {
    setLoading(true);
    setErrorMsg('');
    setMcqResult(null);
    setSubjResult(null);
    setMcqAnswers({});
    setSubjAnswers({});
    try {
      const res = await api.generateQuiz({
        topic,
        difficulty,
        question_type: questionType,
        num_questions: questionType === 'subjective' ? Math.min(3, numQuestions) : numQuestions,
      });
      setQuestions(res.questions || []);
      setStartTime(Date.now());
      if (!res.questions?.length) {
        setErrorMsg('No quiz items could be extracted for that topic yet. Try "All" or upload richer notes.');
      }
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmitMCQ = async () => {
    setGrading(true);
    setErrorMsg('');
    const elapsed = Math.max(5, Math.round((Date.now() - startTime) / 1000));
    try {
      const payload = {
        topic,
        difficulty,
        time_spent_sec: elapsed,
        answers: questions.map((q) => ({
          question: q.question,
          topic: q.topic || topic,
          selected_answer: mcqAnswers[q.id] || '',
          correct_answer: q.correct_answer,
          explanation: q.explanation || '',
        })),
      };
      const res = await api.submitMCQ(payload);
      setMcqResult(res);
      if (res.accuracy >= 70) {
        confetti({ particleCount: 70, spread: 60, origin: { y: 0.7 } });
      }
      onActivityCompleted?.();
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setGrading(false);
    }
  };

  const handleGradeSubjective = async () => {
    setGrading(true);
    setErrorMsg('');
    const elapsed = Math.max(10, Math.round((Date.now() - startTime) / 1000));
    try {
      const payload = {
        topic,
        time_spent_sec: elapsed,
        items: questions.map((q) => ({
          question: q.question,
          topic: q.topic || topic,
          student_answer: subjAnswers[q.id] || '',
          reference_answer: q.reference_answer,
          rubric_concepts: q.rubric_concepts || [],
        })),
      };
      const res = await api.gradeSubjective(payload);
      setSubjResult(res);
      if (res.average_score >= 75) {
        confetti({ particleCount: 65, spread: 55, origin: { y: 0.7 } });
      }
      onActivityCompleted?.();
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setGrading(false);
    }
  };

  return (
    <div className="space-y-5 overflow-y-auto pr-1">
      {/* Configuration Bar */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-500/15 text-indigo-300 border border-indigo-500/20">
              <BrainCircuit className="h-5 w-5" />
            </div>
            <div>
              <h2 className="font-display text-base font-bold text-white">
                AI Assessment & Deep Learning Subjective Grader
              </h2>
              <p className="text-xs text-slate-400">
                MCQs use <span className="text-indigo-300">Embedding Distractor Mining</span>; Subjective Mode grades via{' '}
                <span className="text-emerald-300">Sentence-Transformer Semantic Similarity</span>.
              </p>
            </div>
          </div>

          <div className="flex rounded-xl border border-slate-800 bg-slate-950 p-1">
            {[
              { id: 'mcq', label: 'MCQ Quiz' },
              { id: 'subjective', label: 'DL Subjective Grader' },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => {
                  setQuestionType(tab.id);
                  setQuestions([]);
                  setMcqResult(null);
                  setSubjResult(null);
                }}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  questionType === tab.id
                    ? 'bg-indigo-500 text-white'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-4">
          <select
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200 focus:border-indigo-500 focus:outline-none sm:col-span-2"
          >
            {availableTopics.map((t) => (
              <option key={t} value={t}>
                Topic: {t}
              </option>
            ))}
          </select>

          <select
            value={difficulty}
            onChange={(e) => setDifficulty(e.target.value)}
            disabled={questionType === 'subjective'}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200 focus:border-indigo-500 focus:outline-none disabled:opacity-40"
          >
            <option value="easy">Difficulty: Easy</option>
            <option value="medium">Difficulty: Medium</option>
            <option value="hard">Difficulty: Hard</option>
          </select>

          <button
            type="button"
            onClick={handleGenerate}
            disabled={loading}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-500 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-indigo-500/25 hover:bg-indigo-400 disabled:opacity-50"
          >
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            Generate {questionType === 'mcq' ? `${numQuestions} MCQs` : 'Open Questions'}
          </button>
        </div>

        {questionType === 'mcq' && (
          <div className="mt-3 flex items-center gap-3 text-xs text-slate-400">
            <span>Questions:</span>
            {[3, 5, 8].map((n) => (
              <button
                key={n}
                type="button"
                onClick={() => setNumQuestions(n)}
                className={`rounded-md px-2.5 py-1 font-mono ${
                  numQuestions === n ? 'bg-slate-700 text-white' : 'bg-slate-950 text-slate-400'
                }`}
              >
                {n}
              </button>
            ))}
          </div>
        )}
      </div>

      {errorMsg && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200">
          {errorMsg}
        </div>
      )}

      {/* MCQ Workspace */}
      {questionType === 'mcq' && questions.length > 0 && !mcqResult && (
        <div className="space-y-4">
          {questions.map((q, idx) => (
            <div key={q.id} className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-[11px] text-slate-400">
                <span>Question {idx + 1} of {questions.length}</span>
                <span className="rounded bg-slate-800 px-2 py-0.5 text-indigo-300">{q.topic}</span>
              </div>
              <p className="mt-2 text-sm font-medium text-white leading-relaxed">{q.question}</p>
              <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
                {q.options.map((opt) => {
                  const chosen = mcqAnswers[q.id] === opt;
                  return (
                    <button
                      key={opt}
                      type="button"
                      onClick={() => setMcqAnswers((prev) => ({ ...prev, [q.id]: opt }))}
                      className={`rounded-xl border px-3.5 py-2.5 text-left text-xs transition ${
                        chosen
                          ? 'border-indigo-400 bg-indigo-500/20 text-white font-semibold'
                          : 'border-slate-800 bg-slate-950/70 text-slate-300 hover:border-slate-700'
                      }`}
                    >
                      {opt}
                    </button>
                  );
                })}
              </div>
            </div>
          ))}

          <button
            type="button"
            onClick={handleSubmitMCQ}
            disabled={grading}
            className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-5 py-2.5 text-xs font-bold text-slate-950 shadow-lg shadow-emerald-500/20 hover:bg-emerald-400 disabled:opacity-50"
          >
            {grading ? <Loader2 className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
            Submit Quiz & Save Mastery Analytics
          </button>
        </div>
      )}

      {/* MCQ Results */}
      {mcqResult && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-5">
            <div className="flex items-center gap-3">
              <Award className="h-8 w-8 text-emerald-400" />
              <div>
                <h3 className="font-display text-lg font-bold text-white">
                  Score: {mcqResult.score} / {mcqResult.max_score} ({mcqResult.accuracy}%)
                </h3>
                <p className="text-xs text-emerald-200">
                  +{mcqResult.xp_awarded} XP awarded & recorded in ML Readiness Lab!
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={handleGenerate}
              className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white border border-slate-700 hover:bg-slate-800"
            >
              Take Another Quiz
            </button>
          </div>

          {mcqResult.breakdown.map((item, idx) => (
            <div
              key={idx}
              className={`rounded-2xl border p-4 text-xs ${
                item.is_correct
                  ? 'border-emerald-500/25 bg-emerald-500/5'
                  : 'border-rose-500/25 bg-rose-500/5'
              }`}
            >
              <div className="flex items-start gap-2">
                {item.is_correct ? (
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400 mt-0.5" />
                ) : (
                  <XCircle className="h-4 w-4 shrink-0 text-rose-400 mt-0.5" />
                )}
                <div className="space-y-1">
                  <p className="font-semibold text-white">{item.question}</p>
                  <p className="text-slate-300">
                    Your answer: <span className="font-semibold">{item.selected_answer || 'Unanswered'}</span> · Correct:{' '}
                    <span className="font-semibold text-emerald-300">{item.correct_answer}</span>
                  </p>
                  <p className="text-slate-400">{item.explanation}</p>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Subjective Grader Workspace */}
      {questionType === 'subjective' && questions.length > 0 && !subjResult && (
        <div className="space-y-4">
          {questions.map((q, idx) => (
            <div key={q.id} className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-[11px] text-slate-400">
                <span>Open Question {idx + 1}</span>
                <span className="text-indigo-300">{q.source} (p.{q.page})</span>
              </div>
              <p className="mt-2 text-sm font-semibold text-white">{q.question}</p>
              <textarea
                rows={4}
                value={subjAnswers[q.id] || ''}
                onChange={(e) => setSubjAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
                placeholder="Write your conceptual answer here... Our Deep Learning grader checks semantic similarity & key concepts."
                className="mt-3 w-full rounded-xl border border-slate-700 bg-slate-950 p-3 text-xs text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
              />
            </div>
          ))}

          <button
            type="button"
            onClick={handleGradeSubjective}
            disabled={grading}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-500 px-5 py-2.5 text-xs font-bold text-white shadow-lg shadow-indigo-500/25 hover:bg-indigo-400 disabled:opacity-50"
          >
            {grading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            Evaluate with Deep Learning Grader
          </button>
        </div>
      )}

      {/* Subjective Grading Results */}
      {subjResult && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-indigo-500/30 bg-indigo-500/10 p-5">
            <div>
              <h3 className="font-display text-lg font-bold text-white">
                Semantic Evaluation Average: {subjResult.average_score}%
              </h3>
              <p className="text-xs text-indigo-200">+{subjResult.xp_awarded} XP awarded!</p>
            </div>
            <button
              type="button"
              onClick={handleGenerate}
              className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white border border-slate-700 hover:bg-slate-800"
            >
              Try New Subjective Set
            </button>
          </div>

          {subjResult.results.map((r, idx) => (
            <div key={idx} className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4 space-y-2.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-semibold text-white text-sm">{r.question}</p>
                <span className="rounded-lg bg-emerald-500/15 px-2.5 py-1 font-mono font-bold text-emerald-300 border border-emerald-500/25">
                  Score: {r.score}%
                </span>
              </div>

              <div className="flex flex-wrap gap-3 text-[11px] text-slate-300">
                <span>Semantic Cosine Sim: <strong className="text-indigo-300">{r.semantic_similarity}%</strong></span>
                <span>Concept Recall: <strong className="text-emerald-300">{r.concept_coverage}%</strong></span>
              </div>

              <p className="text-slate-200">{r.feedback}</p>

              <div className="flex flex-wrap gap-1.5">
                {r.matched_concepts.map((c) => (
                  <span key={c} className="rounded-md bg-emerald-500/15 px-2 py-0.5 text-emerald-300 border border-emerald-500/20">
                    ✓ {c}
                  </span>
                ))}
                {r.missing_concepts.map((c) => (
                  <span key={c} className="rounded-md bg-amber-500/15 px-2 py-0.5 text-amber-300 border border-amber-500/20">
                    + Add: {c}
                  </span>
                ))}
              </div>

              <div className="rounded-xl bg-slate-950/80 p-3 text-slate-300 border border-slate-800">
                <span className="font-semibold text-indigo-300">Reference Answer: </span>
                {r.reference_answer}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
