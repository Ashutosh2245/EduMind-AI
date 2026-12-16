"""
Speech Processing Service:
- Speech-to-Text via OpenAI Whisper (with clean WAV reading fallback if ffmpeg is absent).
- Text-to-Speech via gTTS returning MP3 bytes.
"""

from io import BytesIO
from pathlib import Path
import shutil
import tempfile
from typing import Optional
import numpy as np

from backend.app_config import settings
from backend.core.exceptions import AudioProcessingError
from backend.core.logger import logger


class SpeechService:
    """Lazy-loading Whisper STT + gTTS TTS service."""

    _whisper_model = None

    @classmethod
    def _get_whisper(cls):
        if cls._whisper_model is None:
            try:
                import whisper

                logger.info("Loading OpenAI Whisper model '%s'...", settings.WHISPER_MODEL)
                cls._whisper_model = whisper.load_model(settings.WHISPER_MODEL, device=settings.device)
            except Exception as exc:
                raise AudioProcessingError(f"Failed loading Whisper model: {exc}") from exc
        return cls._whisper_model

    @staticmethod
    def _load_wav_array(audio_path: Path) -> Optional[np.ndarray]:
        """Attempt direct PCM WAV decoding via Python/soundfile without requiring ffmpeg."""
        try:
            import soundfile as sf

            data, sr = sf.read(str(audio_path), dtype="float32")
            if data.ndim > 1:
                data = np.mean(data, axis=1)
            if sr != 16000:
                import scipy.signal

                num_samples = int(len(data) * 16000 / sr)
                data = scipy.signal.resample(data, num_samples).astype("float32")
            return data
        except Exception:
            return None

    @classmethod
    def transcribe_bytes(cls, audio_bytes: bytes, filename: str = "audio.wav") -> dict[str, str]:
        """Transcribe uploaded audio bytes to text using Whisper."""
        if not audio_bytes:
            raise AudioProcessingError("Empty audio file provided.")

        suffix = Path(filename).suffix or ".wav"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(audio_bytes)
            tmp_path = Path(tmp.name)

        try:
            model = cls._get_whisper()
            # Try ffmpeg-free WAV decode first if it's a WAV file
            audio_input = None
            if suffix.lower() == ".wav":
                audio_input = cls._load_wav_array(tmp_path)

            if audio_input is None and shutil.which("ffmpeg") is None:
                raise AudioProcessingError(
                    "Audio format requires ffmpeg on PATH, or upload a standard PCM .wav file. "
                    "(Tip: Browser live microphone dictation also works directly via Web Speech API!)"
                )

            target = audio_input if audio_input is not None else str(tmp_path)
            result = model.transcribe(target, fp16=(settings.device == "cuda"))
            text = (result.get("text") or "").strip()
            return {
                "transcript": text,
                "language": result.get("language", "en"),
                "engine": f"openai-whisper ({settings.WHISPER_MODEL})",
            }
        except AudioProcessingError:
            raise
        except Exception as exc:
            raise AudioProcessingError(f"Whisper transcription failed: {exc}") from exc
        finally:
            tmp_path.unlink(missing_ok=True)

    @staticmethod
    def synthesize_speech(text: str, lang: str = "en", tld: str = "com") -> bytes:
        """Convert assistant text into spoken MP3 audio bytes using gTTS."""
        clean_text = text.replace("#", "").replace("*", "").replace("`", "").strip()
        if not clean_text:
            raise AudioProcessingError("Cannot synthesize empty text.")
        try:
            from gtts import gTTS

            buf = BytesIO()
            tts = gTTS(text=clean_text[:1500], lang=lang, tld=tld, slow=False)
            tts.write_to_fp(buf)
            buf.seek(0)
            return buf.read()
        except Exception as exc:
            raise AudioProcessingError(f"Text-to-Speech synthesis failed: {exc}") from exc
