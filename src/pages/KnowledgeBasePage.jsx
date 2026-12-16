import { useRef, useState } from 'react';
import {
  BookOpen,
  CheckCircle2,
  FileText,
  Loader2,
  MessageSquarePlus,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import { api } from '../services/api';

export default function KnowledgeBasePage({ documents, onRefresh, onAskAboutDoc }) {
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [statusMsg, setStatusMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const fileRef = useRef(null);

  const handleFiles = async (file) => {
    if (!file) return;
    setUploading(true);
    setErrorMsg('');
    setStatusMsg('');
    try {
      const res = await api.uploadDocument(file);
      setStatusMsg(
        `${res.message} Generated ${res.flashcards_created} new flashcards (+${res.xp_awarded} XP).`
      );
      await onRefresh();
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (filename) => {
    setErrorMsg('');
    try {
      await api.deleteDocument(filename);
      setStatusMsg(`Removed '${filename}' from FAISS index.`);
      await onRefresh();
    } catch (err) {
      setErrorMsg(err.message);
    }
  };

  return (
    <div className="space-y-5 overflow-y-auto pr-1">
      {/* Header & Dropzone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          const dropped = e.dataTransfer.files?.[0];
          if (dropped) handleFiles(dropped);
        }}
        className={`rounded-2xl border-2 border-dashed p-6 text-center transition-all ${
          dragActive
            ? 'border-indigo-400 bg-indigo-500/15'
            : 'border-slate-700/80 bg-slate-900/60 hover:border-indigo-500/40'
        }`}
      >
        <input
          ref={fileRef}
          type="file"
          accept=".pdf,.docx,.pptx,.txt,.md"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) handleFiles(f);
            e.target.value = '';
          }}
          className="hidden"
        />

        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-500/15 text-indigo-300 border border-indigo-500/25">
          {uploading ? <Loader2 className="h-6 w-6 animate-spin" /> : <UploadCloud className="h-6 w-6" />}
        </div>
        <h2 className="mt-3 font-display text-lg font-bold text-white">
          Upload Study Materials for Semantic RAG & NLP Analysis
        </h2>
        <p className="mt-1 text-xs text-slate-400">
          Supports <span className="text-slate-200 font-medium">PDF, DOCX, PPTX, TXT, MD</span> — automatically extracts text, computes{' '}
          <span className="text-emerald-300">Flesch Readability</span>, TF-IDF keywords, FAISS embeddings, and SM-2 Flashcards.
        </p>
        <button
          type="button"
          disabled={uploading}
          onClick={() => fileRef.current?.click()}
          className="mt-4 inline-flex items-center gap-2 rounded-xl bg-indigo-500 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-indigo-500/25 hover:bg-indigo-400 disabled:opacity-50"
        >
          <UploadCloud className="h-4 w-4" />
          {uploading ? 'Processing & Indexing...' : 'Choose Study File'}
        </button>
      </div>

      {statusMsg && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-200">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
          {statusMsg}
        </div>
      )}
      {errorMsg && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200">
          {errorMsg}
        </div>
      )}

      {/* Indexed Document Cards */}
      <div>
        <div className="mb-3 flex items-center justify-between">
          <h3 className="font-display text-sm font-bold text-slate-200 uppercase tracking-wider">
            Indexed Knowledge Base ({documents.length})
          </h3>
        </div>

        <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
          {documents.map((doc) => (
            <div
              key={doc.filename}
              className="flex flex-col justify-between rounded-2xl border border-slate-800 bg-slate-900/75 p-4 transition hover:border-slate-700"
            >
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-indigo-500/15 text-indigo-300 border border-indigo-500/20">
                      <FileText className="h-4 w-4" />
                    </div>
                    <div className="min-w-0">
                      <h4 className="truncate text-sm font-bold text-white">{doc.filename}</h4>
                      <p className="text-[11px] text-slate-400">
                        {doc.page_count} pages · {doc.chunk_count} FAISS chunks · {doc.word_count} words
                      </p>
                    </div>
                  </div>

                  <span className="shrink-0 rounded-lg border border-amber-500/25 bg-amber-500/10 px-2 py-0.5 text-[11px] font-semibold text-amber-300">
                    {doc.difficulty_label} ({doc.readability_score})
                  </span>
                </div>

                {doc.summary && (
                  <p className="mt-3 line-clamp-3 rounded-xl bg-slate-950/70 p-3 text-xs leading-relaxed text-slate-300 border border-slate-800/80">
                    <span className="font-semibold text-indigo-300">Extractive Summary: </span>
                    {doc.summary}
                  </p>
                )}

                {doc.keywords?.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {doc.keywords.slice(0, 7).map((kw) => (
                      <span
                        key={kw}
                        className="rounded-md bg-slate-800 px-2 py-0.5 text-[11px] text-slate-300"
                      >
                        #{kw}
                      </span>
                    ))}
                  </div>
                )}
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-slate-800/80 pt-3">
                <span className="inline-flex items-center gap-1.5 text-[11px] text-emerald-300">
                  <BookOpen className="h-3.5 w-3.5" />
                  {doc.topics?.[0] || 'General'}
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      onAskAboutDoc(`Summarize the key exam concepts from ${doc.filename}`)
                    }
                    className="inline-flex items-center gap-1 rounded-lg bg-indigo-500/15 px-2.5 py-1 text-xs font-medium text-indigo-300 hover:bg-indigo-500/25"
                  >
                    <MessageSquarePlus className="h-3.5 w-3.5" />
                    Ask Tutor
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(doc.filename)}
                    className="inline-flex items-center gap-1 rounded-lg bg-rose-500/10 px-2 py-1 text-xs text-rose-300 hover:bg-rose-500/20"
                    title="Remove document"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
