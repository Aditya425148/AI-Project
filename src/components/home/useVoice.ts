import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/live";
const errors: Record<string, [string, string]> = {
  insecure: ["Use HTTPS or localhost.", "HTTPS ya localhost kholein."],
  unsupported_codec: [
    "Use a browser with WebM or MP4 audio.",
    "WebM ya MP4 wala browser kholein.",
  ],
  NotAllowedError: [
    "Allow microphone access, then retry.",
    "Mic permission dekar retry karein.",
  ],
  NotFoundError: [
    "Connect a microphone and retry.",
    "Mic connect karke retry karein.",
  ],
  NotReadableError: [
    "Close other apps using the mic.",
    "Mic use karne wale apps band karein.",
  ],
  silent_audio: [
    "No sound detected. Check your input.",
    "Awaaz nahi aayi. Mic check karein.",
  ],
  unclear_audio: [
    "Try speaking again in a quieter place.",
    "Kam shor mein dobara bolein.",
  ],
  missing_model: [
    "Install the local Whisper model.",
    "Local Whisper model install karein.",
  ],
  missing_dependency: [
    "Install backend speech packages.",
    "Backend speech packages install karein.",
  ],
  transcription_failed: [
    "Local transcription failed. Type instead or retry.",
    "Transcription fail hua. Type karein ya retry karein.",
  ],
  tts_unavailable: [
    "Local playback unavailable.",
    "Local playback available nahi hai.",
  ],
};
export function useVoice(
  locale: string,
  onTranscript: (t: string, review: boolean) => void,
) {
  const [status, set] = useState("idle"),
    [error, warn] = useState(""),
    [seconds, clock] = useState(0),
    [level, meter] = useState(0),
    [playing, play] = useState(false),
    [hint, select] = useState("auto");
  const hintRef = useRef("auto");
  const cleanup = useRef<() => void>(() => {}),
    stop = useRef<() => void>(() => {}),
    silence = useRef<() => void>(() => {}),
    pause = useRef<() => void>(() => {}),
    active = useRef(false);
  function message(code: string) {
    warn(
      errors[code]?.[locale === "hi" ? 1 : 0] ||
        (locale === "hi"
          ? "Local audio service check karein. Type bhi kar sakte hain."
          : "Check the local audio service, or type instead."),
    );
  }
  useEffect(
    () => () => {
      cleanup.current();
      silence.current();
    },
    [],
  );
  function cancel() {
    cleanup.current();
    set("idle");
    warn("");
    meter(0);
  }
  async function toggle() {
    if (active.current) {
      stop.current();
      return;
    }
    silence.current();
    play(false);
    warn("");
    active.current = true;
    set("starting");
    clock(0);
    const ctrl = new AbortController();
    let stream: MediaStream | undefined,
      ctx: AudioContext | undefined,
      timer: number | undefined,
      rec: MediaRecorder | undefined;
    function release() {
      clearInterval(timer);
      stream?.getTracks().forEach((t) => t.stop());
      if (ctx && ctx.state !== "closed") void ctx.close();
    }
    cleanup.current = () => {
      ctrl.abort();
      if (rec?.state === "recording") rec.stop();
      release();
      active.current = false;
    };
    stop.current = cancel;
    try {
      if (!window.isSecureContext) throw Error("insecure");
      if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder)
        throw Error("unsupported_codec");
      const permission = await navigator.permissions
        ?.query({ name: "microphone" as PermissionName })
        .catch(() => null);
      if (permission?.state === "denied") throw Error("NotAllowedError");
      if (ctrl.signal.aborted) return;
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (ctrl.signal.aborted) {
        release();
        return;
      }
      if (!stream.getAudioTracks().length) throw Error("NotFoundError");
      const mime = [
        "audio/webm;codecs=opus",
        "audio/mp4",
        "audio/ogg;codecs=opus",
        "audio/webm",
      ].find((x) => MediaRecorder.isTypeSupported(x));
      if (!mime) throw Error("unsupported_codec");
      rec = new MediaRecorder(stream, { mimeType: mime });
      const chunks: Blob[] = [];
      rec.ondataavailable = (e) => {
        if (e.data.size) chunks.push(e.data);
      };
      rec.onerror = () => {
        cancel();
        message("unsupported_codec");
      };
      rec.onstop = async () => {
        release();
        if (ctrl.signal.aborted) return;
        set("processing");
        try {
          const blob = new Blob(chunks, { type: rec?.mimeType || mime });
          if (!blob.size) throw Error("silent_audio");
          const form = new FormData();
          form.append(
            "file",
            blob,
            "voice." +
              (mime.includes("mp4")
                ? "mp4"
                : mime.includes("ogg")
                  ? "ogg"
                  : "webm"),
          );
          const data = await api<{ text: string; review: boolean }>(
            "voice/transcribe?hint=" + hintRef.current,
            form,
            "POST",
            ctrl.signal,
          );
          if (!ctrl.signal.aborted) {
            onTranscript(data.text, data.review !== false);
            set("completed");
          }
        } catch (e) {
          if (!ctrl.signal.aborted) {
            message((e as Error).message);
            set("idle");
          }
        } finally {
          if (!ctrl.signal.aborted) active.current = false;
        }
      };
      rec.start();
      set("recording");
      stop.current = () => {
        if (rec?.state === "recording") rec.stop();
      };
      ctx = new AudioContext();
      const analyser = ctx.createAnalyser();
      ctx.createMediaStreamSource(stream).connect(analyser);
      const samples = new Uint8Array(128),
        start = Date.now();
      timer = window.setInterval(() => {
        analyser.getByteTimeDomainData(samples);
        meter(
          Math.min(1, Math.max(...samples.map((x) => Math.abs(x - 128))) / 48),
        );
        const n = Math.floor((Date.now() - start) / 1000);
        clock(n);
        if (n >= 90) stop.current();
      }, 125);
    } catch (e) {
      if (!ctrl.signal.aborted) {
        cancel();
        message(e instanceof DOMException ? e.name : (e as Error).message);
      }
    }
  }
  async function speak(text: string, lang: string) {
    silence.current();
    if (active.current) return;
    const ctrl = new AbortController();
    let audio: HTMLAudioElement | undefined,
      url = "";
    silence.current = () => {
      ctrl.abort();
      audio?.pause();
      if (url) URL.revokeObjectURL(url);
      window.speechSynthesis?.cancel();
    };
    const done = () => {
      if (!ctrl.signal.aborted) {
        silence.current();
        play(false);
      }
    };
    play(true);
    const safe = text
      .replace(/https?:\S+|\S*[*•]{2,}\S*|\b[A-Z0-9]{8,}\b/g, "")
      .trim()
      .slice(0, 3000);
    if (!safe) {
      done();
      return;
    }
    const voice = window.speechSynthesis
      ?.getVoices()
      .find(
        (v) =>
          v.localService && v.lang.startsWith(lang === "hi" ? "en-IN" : "en"),
      );
    if (voice) {
      const u = new SpeechSynthesisUtterance(safe);
      u.voice = voice;
      u.onend = done;
      u.onerror = done;
      pause.current = () =>
        speechSynthesis.paused
          ? speechSynthesis.resume()
          : speechSynthesis.pause();
      speechSynthesis.speak(u);
      return;
    }
    try {
      const blob = await api<Blob>(
        "voice/speak",
        { text: safe, lang },
        "POST",
        ctrl.signal,
      );
      if (ctrl.signal.aborted) return;
      url = URL.createObjectURL(blob);
      audio = new Audio(url);
      audio.onended = done;
      pause.current = () =>
        audio?.paused ? void audio.play() : audio?.pause();
      await audio.play();
    } catch {
      if (!ctrl.signal.aborted) {
        message("tts_unavailable");
        done();
      }
    }
  }
  return {
    status,
    toggle,
    cancel,
    error,
    seconds,
    level,
    speak,
    playing,
    pause: () => pause.current(),
    quiet: () => {
      silence.current();
      play(false);
    },
    hint,
    select: (value: string) => {
      hintRef.current = value;
      select(value);
    },
    clear: () => {
      warn("");
      set("idle");
    },
  };
}
