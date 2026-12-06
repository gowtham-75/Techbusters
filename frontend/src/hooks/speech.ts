import { useCallback, useEffect, useRef, useState } from "react";

/* ---------- text to speech ---------- */

export function speechSynthesisSupported() {
  return typeof window !== "undefined" && "speechSynthesis" in window && typeof window.SpeechSynthesisUtterance === "function";
}

export function hasVoiceFor(locale: string) {
  if (!speechSynthesisSupported()) return false;
  const voices = window.speechSynthesis.getVoices();
  // Many browsers load voices lazily; an empty list means "unknown", so we still try.
  if (!voices.length) return true;
  const base = locale.split("-")[0].toLowerCase();
  return voices.some((v) => v.lang.toLowerCase().replace("_", "-").startsWith(base));
}

export function speak(text: string, locale: string, rate: number, voicePref: "Female" | "Male" = "Female") {
  if (!speechSynthesisSupported() || !text) return false;
  try {
    const u = new SpeechSynthesisUtterance(text);
    u.lang = locale;
    u.rate = rate;
    const base = locale.split("-")[0].toLowerCase();
    const candidates = window.speechSynthesis.getVoices().filter((v) => v.lang.toLowerCase().startsWith(base));
    const gendered = candidates.find((v) => (voicePref === "Male" ? /male|ravi|hemant|prabhat/i : /female|heera|kalpana|swara|pallavi/i).test(v.name));
    if (gendered ?? candidates[0]) u.voice = (gendered ?? candidates[0])!;
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(u);
    return true;
  } catch {
    return false;
  }
}

/**
 * Narration with a visual progress bar. If speech synthesis is unavailable the
 * progress animation still runs so the text-first experience keeps working.
 */
export function useNarration(text: string, locale: string, rate: number, voicePref: "Female" | "Male" = "Female") {
  const [playing, setPlaying] = useState(false);
  const [progress, setProgress] = useState(0);
  const timer = useRef<number | null>(null);
  const duration = Math.max(6, text.length / 16) / rate;
  const supported = speechSynthesisSupported();
  const voiceAvailable = supported && hasVoiceFor(locale);

  const clear = () => {
    if (timer.current) window.clearInterval(timer.current);
    timer.current = null;
  };
  const stop = useCallback(() => {
    clear();
    if (speechSynthesisSupported()) window.speechSynthesis.cancel();
    setPlaying(false);
  }, []);

  useEffect(() => { stop(); setProgress(0); }, [text, stop]);
  useEffect(() => () => stop(), [stop]);

  const play = () => {
    setPlaying(true);
    const start = progress >= 1 ? 0 : progress;
    const t0 = Date.now() - start * duration * 1000;
    clear();
    timer.current = window.setInterval(() => {
      const p = (Date.now() - t0) / (duration * 1000);
      if (p >= 1) { setProgress(1); stop(); } else setProgress(p);
    }, 60);
    if (!supported) return;
    try {
      if (start === 0) speak(text, locale, rate, voicePref);
      else window.speechSynthesis.resume();
    } catch { /* visual narration continues */ }
  };
  const pause = () => {
    clear();
    if (supported) window.speechSynthesis.pause();
    setPlaying(false);
  };
  const replay = () => { stop(); setProgress(0); window.setTimeout(play, 50); };
  return { playing, progress, play, pause, replay, duration, supported, voiceAvailable };
}

/* ---------- speech to text ---------- */

interface RecognitionResultEvent {
  results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal?: boolean }>;
}
interface RecognitionLike {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  continuous: boolean;
  onresult: ((e: RecognitionResultEvent) => void) | null;
  onerror: ((e: { error?: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
}
type RecognitionCtor = new () => RecognitionLike;

function recognitionCtor(): RecognitionCtor | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as { SpeechRecognition?: RecognitionCtor; webkitSpeechRecognition?: RecognitionCtor };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

export function speechRecognitionSupported() {
  return recognitionCtor() !== null;
}

/** Browser speech recognition. Audio never reaches our server; only the transcript is sent. */
export function useRecognition(locale: string) {
  const [listening, setListening] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const rec = useRef<RecognitionLike | null>(null);
  const supported = speechRecognitionSupported();

  useEffect(() => () => rec.current?.abort(), []);

  const start = (onFinal: (text: string) => void) => {
    const Ctor = recognitionCtor();
    if (!Ctor) {
      setError("Voice input is not supported in this browser. Please type instead.");
      return false;
    }
    try {
      rec.current?.abort();
      const r = new Ctor();
      r.lang = locale;
      r.interimResults = false;
      r.maxAlternatives = 1;
      r.continuous = false;
      let receivedResult = false;
      let failed = false;
      r.onresult = (e) => {
        const res = e.results[e.results.length - 1];
        const text = res?.[0]?.transcript?.trim();
        if (text) {
          receivedResult = true;
          onFinal(text);
        }
      };
      r.onerror = (e) => {
        failed = true;
        setError(e.error === "not-allowed" ? "Microphone permission was denied. Please type instead." : "I couldn't hear that. Please try again or type.");
        setListening(false);
      };
      r.onend = () => {
        if (!receivedResult && !failed) setError("No speech was detected. Please try again.");
        setListening(false);
      };
      rec.current = r;
      setError(null);
      setListening(true);
      r.start();
      return true;
    } catch {
      setListening(false);
      setError("Voice input could not start. Please type instead.");
      return false;
    }
  };
  const stop = () => { rec.current?.stop(); setListening(false); };
  return { supported, listening, error, start, stop, setError };
}
