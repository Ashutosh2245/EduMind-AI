const API_BASE = import.meta.env.VITE_API_BASE || '/api';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const errData = await res.json();
      if (errData?.detail) message = errData.detail;
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(message);
  }
  return res.json();
}

export const api = {
  getHealth: () => request('/health'),

  chat: (payload) =>
    request('/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  getChatHistory: (sessionId = 'default-session') =>
    request(`/chat/history?session_id=${encodeURIComponent(sessionId)}&limit=40`),

  getDocuments: () => request('/documents'),

  uploadDocument: (file) => {
    const form = new FormData();
    form.append('file', file);
    return request('/documents/upload', { method: 'POST', body: form });
  },

  deleteDocument: (filename) =>
    request(`/documents/${encodeURIComponent(filename)}`, { method: 'DELETE' }),

  getConceptGraph: (source = 'All') =>
    request(`/graph?source=${encodeURIComponent(source)}&max_nodes=16`),

  generateQuiz: (payload) =>
    request('/quiz/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  submitMCQ: (payload) =>
    request('/quiz/submit-mcq', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  gradeSubjective: (payload) =>
    request('/quiz/grade-subjective', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  getFlashcards: (dueOnly = false) =>
    request(`/flashcards?due_only=${dueOnly ? 'true' : 'false'}`),

  generateFlashcards: (topic = null, limit = 8) =>
    request('/flashcards/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ topic, limit }),
    }),

  reviewFlashcard: (cardId, quality) =>
    request(`/flashcards/${cardId}/review`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ quality }),
    }),

  getAnalytics: () => request('/analytics'),

  updateStudent: (payload) =>
    request('/student', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  transcribeAudio: (audioBlob, filename = 'recording.wav') => {
    const form = new FormData();
    form.append('audio', audioBlob, filename);
    return request('/speech/stt', { method: 'POST', body: form });
  },

  synthesizeSpeech: async (text) => {
    const res = await fetch(`${API_BASE}/speech/tts`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text }),
    });
    if (!res.ok) {
      throw new Error('Speech synthesis failed');
    }
    return res.blob();
  },

  // Multiplayer Quiz Arena
  listArenaRooms: () => request('/arena/rooms'),

  createArenaRoom: (payload) =>
    request('/arena/rooms', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  joinArenaRoom: (roomCode, payload) =>
    request(`/arena/rooms/${encodeURIComponent(roomCode)}/join`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  getArenaRoom: (roomCode) =>
    request(`/arena/rooms/${encodeURIComponent(roomCode)}`),

  startArenaMatch: (roomCode, playerId) =>
    request(`/arena/rooms/${encodeURIComponent(roomCode)}/start`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ player_id: playerId }),
    }),

  nextArenaStep: (roomCode, playerId) =>
    request(`/arena/rooms/${encodeURIComponent(roomCode)}/next`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ player_id: playerId }),
    }),

  submitArenaAnswer: (roomCode, playerId, selectedAnswer) =>
    request(`/arena/rooms/${encodeURIComponent(roomCode)}/answer`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ player_id: playerId, selected_answer: selectedAnswer }),
    }),

  getArenaWsUrl: (roomCode, playerId) => {
    const path = `/ws/arena/${encodeURIComponent(roomCode)}/${encodeURIComponent(playerId)}`;
    const explicitWs = import.meta.env.VITE_WS_BASE;
    if (explicitWs) {
      return `${explicitWs.replace(/\/+$/, '')}${path}`;
    }
    if (/^https?:\/\//i.test(API_BASE)) {
      const apiUrl = new URL(API_BASE);
      const wsProto = apiUrl.protocol === 'https:' ? 'wss:' : 'ws:';
      return `${wsProto}//${apiUrl.host}${path}`;
    }
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    return `${proto}//${window.location.host}${path}`;
  },

  // Study Studio
  getCheatSheet: (source = 'All') =>
    request(`/study-studio/cheat-sheet?source=${encodeURIComponent(source)}`),

  getStudyPlan: () => request('/study-studio/plan'),

  evaluateDraft: (payload) =>
    request('/study-studio/evaluate-draft', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
};
