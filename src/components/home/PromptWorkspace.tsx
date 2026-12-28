"use client";

import {
  useEffect,
  useId,
  useRef,
  useState,
  type ChangeEvent,
  type FormEvent,
} from "react";
import { useTranslations } from "next-intl";
import {
  BUSINESS_CATEGORIES,
  type BusinessCategoryId,
} from "@/config/categories";
import { useLocaleSwitcher } from "@/components/providers/LocaleProvider";
import { formatFileSize } from "@/lib/formatters";
import { BusinessCategorySelector } from "./BusinessCategorySelector";

interface AttachedFileItem {
  id: string;
  name: string;
  sizeBytes: number;
}

interface CapturedDraft {
  query: string;
  categoryId: BusinessCategoryId | null;
  businessDescription: string;
  files: AttachedFileItem[];
}

const MIC_WAVEFORM_SAMPLE_COUNT = 96;

type TranscriptionStatus = "idle" | "listening" | "processing" | "completed" | "error";

interface TranscriptionMessage {
  type: string;
  item_id?: string;
  text?: string;
  message?: string;
  code?: string;
}

interface AudioChunk {
  seq: number;
  audio: string;
}

interface VoicePitch {
  frequencyHz: number;
  normalized: number;
  confidence: number;
}

function detectVoicePitch(
  samples: Float32Array,
  sampleRate: number,
  rms: number
): VoicePitch {
  if (rms < 0.008) {
    return { frequencyHz: 0, normalized: 0, confidence: 0 };
  }

  const minFrequency = 80;
  const maxFrequency = 400;
  const minLag = Math.floor(sampleRate / maxFrequency);
  const maxLag = Math.min(
    samples.length - 1,
    Math.floor(sampleRate / minFrequency)
  );
  let mean = 0;
  for (const sample of samples) {
    mean += sample;
  }
  mean /= samples.length;

  let bestLag = 0;
  let bestCorrelation = 0;

  for (let lag = minLag; lag <= maxLag; lag += 1) {
    let correlation = 0;
    let currentEnergy = 0;
    let delayedEnergy = 0;

    for (let index = 0; index < samples.length - lag; index += 2) {
      const current = samples[index] - mean;
      const delayed = samples[index + lag] - mean;
      correlation += current * delayed;
      currentEnergy += current * current;
      delayedEnergy += delayed * delayed;
    }

    const normalizedCorrelation =
      correlation / Math.sqrt(currentEnergy * delayedEnergy || 1);
    if (normalizedCorrelation > bestCorrelation) {
      bestCorrelation = normalizedCorrelation;
      bestLag = lag;
    }
  }

  if (bestLag === 0 || bestCorrelation < 0.28) {
    return { frequencyHz: 0, normalized: 0, confidence: 0 };
  }

  const frequencyHz = sampleRate / bestLag;
  return {
    frequencyHz,
    normalized: Math.min(
      1,
      Math.max(0, (frequencyHz - minFrequency) / (maxFrequency - minFrequency))
    ),
    confidence: Math.min(1, bestCorrelation),
  };
}

function MicWaveform({
  side,
  waveform,
}: {
  side: "left" | "right";
  waveform: number[];
}) {
  const width = 96;
  const baseline = 24;
  const amplitude = 20;
  const pathData = waveform
    .map((sample, index) => {
      const x = (index / Math.max(1, waveform.length - 1)) * width;
      const y = baseline - sample * amplitude;
      return `${index === 0 ? "M" : "L"}${x.toFixed(2)} ${y.toFixed(2)}`;
    })
    .join(" ");
  return (
    <div
      aria-hidden="true"
      className={`absolute h-12 w-24 ${
        side === "left" ? "-left-24" : "-right-24"
      }`}
    >
      <svg
        aria-hidden="true"
        viewBox={`0 0 ${width} 48`}
        preserveAspectRatio="none"
        className="h-full w-full overflow-visible"
      >
        <path
          d={pathData || `M0 ${baseline} L${width} ${baseline}`}
          fill="none"
          stroke="var(--samvay-muted)"
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeWidth="1.45"
          transform={
            side === "left" ? `translate(${width} 0) scale(-1 1)` : undefined
          }
          style={{
            opacity: 1,
          }}
        />
      </svg>
    </div>
  );
}

function BusinessDoodles() {
  return (
    <div aria-hidden="true" className="samvay-doodles">
      <svg viewBox="0 0 120 120" className="samvay-doodle samvay-doodle-team" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2">
        <circle cx="28" cy="35" r="8" /><circle cx="60" cy="27" r="9" /><circle cx="92" cy="35" r="8" />
        <path d="M14 70v-9c0-8 6-13 14-13s14 5 14 13v9M42 68V53c0-9 8-15 18-15s18 6 18 15v15M78 70v-9c0-8 6-13 14-13s14 5 14 13v9M11 72h36M42 70h36M75 72h34" />
        <path d="m96 15 5-8m4 15 8-2m-7 10 7 4" />
      </svg>

      <svg viewBox="0 0 120 120" className="samvay-doodle samvay-doodle-target" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2">
        <circle cx="48" cy="58" r="25" /><circle cx="48" cy="58" r="15" /><circle cx="48" cy="58" r="5" />
        <path d="m48 58 40-34m-10 1h11v11m-2-19 5-8m4 15 8-2m-7 10 7 4" />
      </svg>

      <svg viewBox="0 0 120 120" className="samvay-doodle samvay-doodle-government" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2">
        <path d="m14 39 46-21 46 21-46 10-46-10Z" /><path d="M23 51v35M38 54v32M53 57v29M67 57v29M82 54v32M97 51v35M17 89h86M11 97h98" />
        <path d="M60 18V7m0 0h18l-8 7 8 7H60m39 1-5-7m9 21 8-2m-7 10 7 4" />
      </svg>

      <svg viewBox="0 0 120 120" className="samvay-doodle samvay-doodle-gears" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2">
        <circle cx="43" cy="70" r="13" /><circle cx="78" cy="43" r="10" /><circle cx="43" cy="70" r="4" /><circle cx="78" cy="43" r="3" />
        <path d="m31 64-5-3m9-7-1-6m12 8 4-5m-8 30-4 5m14-8 5 3m-2-13 6-1M69 35l-4-4m10 0 1-6m10 10 5-2m-6 13 5 3" />
      </svg>

      <svg viewBox="0 0 120 120" className="samvay-doodle samvay-doodle-growth" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2">
        <path d="M18 96h82M22 96V84m16 12V73m16 23V60m16 36V44M19 78c15-5 26-12 37-24 9-10 18-16 38-25m-10 0 10-1-1 10" />
        <path d="m99 17 5-7m4 15 8-2m-7 10 7 4" />
      </svg>

      <svg viewBox="0 0 120 120" className="samvay-doodle samvay-doodle-laptop" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2">
        <rect x="15" y="20" width="90" height="61" rx="5" /><path d="M8 88h104l-9 11H17L8 88Zm42-42 9-8m0 0 9 8m-9-8v22m-14-8 5 5-5 5m27-10-5 5 5 5m32 21 8-2m-5 12 7 4" />
      </svg>

      <svg viewBox="0 0 120 120" className="samvay-doodle samvay-doodle-checklist" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2">
        <g transform="rotate(9 60 60)"><rect x="19" y="14" width="82" height="92" rx="7" /><path d="m31 36 5 5 9-11m9 8h33M31 59l5 5 9-11m9 8h33M31 82l5 5 9-11m9 8h33" /></g>
        <path d="m102 37 8-1m-6 11 7 4m-13 4 4 7" />
      </svg>

      <svg viewBox="0 0 120 120" className="samvay-doodle samvay-doodle-handshake" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2">
        <path d="m14 51 15-13 19 8 10-6c4-2 8-1 11 2l4 4 13-6 18 14-11 18-13-8-11 12c-3 3-7 3-10 0l-4-4-4 2c-3 2-7 0-8-3l-1-2c-4 1-8-2-8-6l-1-2-8 5-16-19Z" /><path d="m47 47 12 9c3 2 7 1 9-2l4-5M43 70l8-5m-3 11 8-6m0 11 7-6m1 9 6-6m-78-23-7 7m79-7 7 6" />
      </svg>

      <svg viewBox="0 0 120 120" className="samvay-doodle samvay-doodle-briefcase" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2">
        <rect x="18" y="39" width="84" height="56" rx="8" /><path d="M18 57h84M49 39v-8c0-4 3-7 7-7h8c4 0 7 3 7 7v8M55 57v8h10v-8m36 25 8 4m-12 7 5 7m-2-19 9-1" />
      </svg>

      <svg viewBox="0 0 120 120" className="samvay-doodle samvay-doodle-bulb" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2">
        <path d="M60 20c-15 0-25 11-25 25 0 10 5 16 12 22 4 3 5 7 5 12h16c0-5 1-9 5-12 7-6 12-12 12-22 0-14-10-25-25-25Z" /><path d="M52 87h16m-14 7h12M60 20v-8m-25 15-6-6m56 6 6-6m-67 29H15m90 0h-9" />
      </svg>

      <svg viewBox="0 0 120 120" className="samvay-doodle samvay-doodle-coins" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2">
        <ellipse cx="42" cy="80" rx="20" ry="8" /><path d="M22 80v17c0 4 9 8 20 8s20-4 20-8V80M22 89c0 4 9 8 20 8s20-4 20-8" /><ellipse cx="72" cy="65" rx="20" ry="8" /><path d="M52 65v17c0 4 9 8 20 8s20-4 20-8V65M52 74c0 4 9 8 20 8s20-4 20-8" />
      </svg>

      <svg viewBox="0 0 120 120" className="samvay-doodle samvay-doodle-bars" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.2">
        <path d="M17 101h89M25 101V77h12v24M46 101V62h12v39M67 101V46h12v55M88 101V29h12v72" />
      </svg>
    </div>
  );
}

function encodePcm16Base64(samples: Float32Array, sourceRate: number): string {
  const targetRate = 24_000;
  const outputLength = Math.max(1, Math.round(samples.length * targetRate / sourceRate));
  const bytes = new Uint8Array(outputLength * 2);
  const view = new DataView(bytes.buffer);
  const ratio = sourceRate / targetRate;

  for (let outputIndex = 0; outputIndex < outputLength; outputIndex += 1) {
    const sourceStart = Math.floor(outputIndex * ratio);
    const sourceEnd = Math.min(
      samples.length,
      Math.max(sourceStart + 1, Math.floor((outputIndex + 1) * ratio))
    );
    let sampleTotal = 0;
    for (let sourceIndex = sourceStart; sourceIndex < sourceEnd; sourceIndex += 1) {
      sampleTotal += samples[sourceIndex] ?? 0;
    }
    const averagedSample = sampleTotal / Math.max(1, sourceEnd - sourceStart);
    const clamped = Math.max(-1, Math.min(1, averagedSample));
    const pcm = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff;
    view.setInt16(outputIndex * 2, Math.round(pcm), true);
  }

  let binary = "";
  for (let index = 0; index < bytes.length; index += 1) {
    binary += String.fromCharCode(bytes[index]);
  }
  return window.btoa(binary);
}

export function PromptWorkspace() {
  const tHome = useTranslations("home");
  const tCategories = useTranslations("categories");
  const tCommon = useTranslations("common");
  const { locale } = useLocaleSwitcher();

  const [promptText, setPromptText] = useState("");
  const [attachedFiles, setAttachedFiles] = useState<AttachedFileItem[]>([]);
  const [selectedCategoryId, setSelectedCategoryId] =
    useState<BusinessCategoryId | null>(null);
  const [businessDescription, setBusinessDescription] = useState("");
  const [capturedDraft, setCapturedDraft] = useState<CapturedDraft | null>(
    null
  );

  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [transcriptionStatus, setTranscriptionStatus] =
    useState<TranscriptionStatus>("idle");
  const [finalTranscript, setFinalTranscript] = useState("");
  const [partialTranscript, setPartialTranscript] = useState("");
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [, setVoiceLevel] = useState(0);
  const [voiceWaveform, setVoiceWaveform] = useState<number[]>(() =>
    Array.from({ length: MIC_WAVEFORM_SAMPLE_COUNT }, () => 0)
  );
  const [titleStep, setTitleStep] = useState(0);
  const [showSupportingText] = useState(true);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const animationFrameRef = useRef<number | null>(null);
  const waveformPhaseRef = useRef(0);
  const promptInputId = useId();
  const transcriptionSocketRef = useRef<WebSocket | null>(null);
  const mediaSourceRef = useRef<MediaStreamAudioSourceNode | null>(null);
  const audioProcessorRef = useRef<ScriptProcessorNode | null>(null);
  const silentGainRef = useRef<GainNode | null>(null);
  const sessionActiveRef = useRef(false);
  const captureActiveRef = useRef(false);
  const awaitingFinalRef = useRef(false);
  const reconnectAttemptsRef = useRef(0);
  const reconnectTimerRef = useRef<number | null>(null);
  const audioHistoryRef = useRef<AudioChunk[]>([]);
  const nextAudioSequenceRef = useRef(0);
  const basePromptBeforeSpeechRef = useRef("");
  const finalSegmentsRef = useRef<Map<string, string>>(new Map());
  const partialSegmentsRef = useRef<Map<string, string>>(new Map());
  const transcriptionReadyRef = useRef(false);

  useEffect(() => {
    const titleCycle = window.setInterval(
      () => setTitleStep((previousStep) => (previousStep + 1) % 3),
      3000
    );

    return () => {
      window.clearInterval(titleCycle);
    };
  }, []);

  useEffect(() => {
    return () => {
      sessionActiveRef.current = false;
      captureActiveRef.current = false;
      if (reconnectTimerRef.current !== null) {
        window.clearTimeout(reconnectTimerRef.current);
      }
      transcriptionSocketRef.current?.close();
      audioProcessorRef.current?.disconnect();
      mediaSourceRef.current?.disconnect();
      mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
      if (audioContextRef.current && audioContextRef.current.state !== "closed") {
        void audioContextRef.current.close();
      }
    };
  }, []);

  function getTranscriptionSocketUrl() {
    const configuredUrl = process.env.NEXT_PUBLIC_TRANSCRIPTION_WS_URL;
    if (configuredUrl) return configuredUrl;
    const protocol = window.location.protocol === "https:" ? "wss" : "ws";
    return `${protocol}://${window.location.hostname}:8000/ws/transcription`;
  }

  function composeTranscript() {
    return Array.from(finalSegmentsRef.current.values()).join(" ").trim();
  }

  function updatePromptPreview() {
    const finalText = composeTranscript();
    const partialText = Array.from(partialSegmentsRef.current.values())
      .join(" ")
      .trim();
    setFinalTranscript(finalText);
    setPartialTranscript(partialText);
    const spoken = `${finalText} ${partialText}`.trim();
    const base = basePromptBeforeSpeechRef.current;
    setPromptText(base ? `${base} ${spoken}`.trim() : spoken);
  }

  function stopAudioCapture() {
    captureActiveRef.current = false;
    if (animationFrameRef.current !== null) {
      window.cancelAnimationFrame(animationFrameRef.current);
      animationFrameRef.current = null;
    }
    if (audioProcessorRef.current) {
      audioProcessorRef.current.onaudioprocess = null;
      audioProcessorRef.current.disconnect();
      audioProcessorRef.current = null;
    }
    mediaSourceRef.current?.disconnect();
    mediaSourceRef.current = null;
    silentGainRef.current?.disconnect();
    silentGainRef.current = null;
    mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
    mediaStreamRef.current = null;
    analyserRef.current = null;

    const audioContext = audioContextRef.current;
    audioContextRef.current = null;
    if (audioContext && audioContext.state !== "closed") {
      void audioContext.close();
    }

    setVoiceLevel(0);
    setIsSpeaking(false);
    waveformPhaseRef.current = 0;
    setVoiceWaveform(Array.from({ length: MIC_WAVEFORM_SAMPLE_COUNT }, () => 0));
  }

  function finishTranscription() {
    sessionActiveRef.current = false;
    awaitingFinalRef.current = false;
    stopAudioCapture();
    updatePromptPreview();
    setIsListening(false);
    setTranscriptionStatus("completed");
    transcriptionSocketRef.current?.close(1000, "transcription completed");
    transcriptionSocketRef.current = null;
    transcriptionReadyRef.current = false;
  }

  function flushAudioHistory() {
    const socket = transcriptionSocketRef.current;
    if (!socket || socket.readyState !== WebSocket.OPEN || !transcriptionReadyRef.current) return;
    for (const chunk of audioHistoryRef.current) {
      socket.send(JSON.stringify({ type: "audio", ...chunk }));
    }
    if (awaitingFinalRef.current) {
      socket.send(JSON.stringify({ type: "stop" }));
    }
  }

  function handleTranscriptionMessage(message: TranscriptionMessage) {
    if (message.type === "ready") {
      transcriptionReadyRef.current = true;
      flushAudioHistory();
      setTranscriptionStatus("listening");
      return;
    }
    if (message.type === "partial") {
      const itemId = message.item_id ?? "current";
      const previous = partialSegmentsRef.current.get(itemId) ?? "";
      partialSegmentsRef.current.set(itemId, `${previous}${message.text ?? ""}`);
      updatePromptPreview();
      return;
    }
    if (message.type === "final") {
      const itemId = message.item_id ?? `segment-${finalSegmentsRef.current.size}`;
      const transcript = (message.text ?? "").trim();
      if (transcript && !finalSegmentsRef.current.has(itemId)) {
        finalSegmentsRef.current.set(itemId, transcript);
      }
      partialSegmentsRef.current.delete(itemId);
      updatePromptPreview();
      return;
    }
    if (message.type === "completed") {
      finishTranscription();
      return;
    }
    if (message.type === "error") {
      sessionActiveRef.current = false;
      awaitingFinalRef.current = false;
      stopAudioCapture();
      setIsListening(false);
      setTranscriptionStatus("error");
      setVoiceError(
        message.code === "missing_server_key"
          ? "Voice transcription is not configured on the server."
          : message.message ?? tHome("voice.genericError")
      );
      transcriptionSocketRef.current?.close();
      transcriptionSocketRef.current = null;
    }
  }

  function sendAudioChunk(chunk: AudioChunk) {
    audioHistoryRef.current.push(chunk);
    const socket = transcriptionSocketRef.current;
    if (socket?.readyState === WebSocket.OPEN && transcriptionReadyRef.current) {
      socket.send(JSON.stringify({ type: "audio", ...chunk }));
    }
  }

  function openTranscriptionSocket() {
    const socket = new WebSocket(getTranscriptionSocketUrl());
    transcriptionSocketRef.current = socket;
    transcriptionReadyRef.current = false;

    socket.onopen = () => {
      reconnectAttemptsRef.current = 0;
      socket.send(JSON.stringify({
        type: "start",
        session_id: crypto.randomUUID?.() ?? `${Date.now()}`,
        locale,
      }));
    };

    socket.onmessage = (event) => {
      try {
        handleTranscriptionMessage(JSON.parse(event.data as string) as TranscriptionMessage);
      } catch {
        setVoiceError(tHome("voice.genericError"));
      }
    };

    socket.onerror = () => {
      if (!sessionActiveRef.current) return;
      setVoiceError(tHome("voice.genericError"));
    };

    socket.onclose = () => {
      transcriptionReadyRef.current = false;
      if (!sessionActiveRef.current || reconnectAttemptsRef.current >= 3) {
        if (sessionActiveRef.current) {
          sessionActiveRef.current = false;
          stopAudioCapture();
          setIsListening(false);
          setTranscriptionStatus("error");
        }
        return;
      }
      reconnectAttemptsRef.current += 1;
      reconnectTimerRef.current = window.setTimeout(openTranscriptionSocket, 500 * reconnectAttemptsRef.current);
    };
  }

  function startWaveformLoop(audioContext: AudioContext, analyser: AnalyserNode) {
    const sampleData = new Float32Array(analyser.fftSize);
    const frequencyData = new Uint8Array(analyser.frequencyBinCount);
    const updateVoiceLevel = () => {
      if (!captureActiveRef.current || analyserRef.current !== analyser) return;

      analyser.getFloatTimeDomainData(sampleData);
      let squaredTotal = 0;
      for (const sample of sampleData) squaredTotal += sample * sample;
      const rms = Math.sqrt(squaredTotal / sampleData.length);
      const nextLevel = Math.min(1, rms * 8);
      const pitch = detectVoicePitch(sampleData, audioContext.sampleRate, rms);
      analyser.getByteFrequencyData(frequencyData);
      const pitchBin = Math.min(
        frequencyData.length - 1,
        Math.max(1, Math.round((pitch.frequencyHz * analyser.fftSize) / audioContext.sampleRate))
      );
      const nearbyFrequencyEnergy =
        (frequencyData[Math.max(0, pitchBin - 1)] +
          frequencyData[pitchBin] +
          frequencyData[Math.min(frequencyData.length - 1, pitchBin + 1)]) /
        (255 * 3);
      const voiceAmplitude = nextLevel < 0.025
        ? 0
        : Math.min(1, nextLevel * 0.78 + nearbyFrequencyEnergy * 0.22);
      waveformPhaseRef.current += 0.025 + pitch.normalized * 0.24;
      const waveformWindowSamples = Math.min(
        sampleData.length,
        Math.max(256, Math.round(audioContext.sampleRate * 0.04))
      );
      const waveformStart = sampleData.length - waveformWindowSamples;
      const waveformCycles = 0.8 + pitch.normalized * 2.6;
      const waveformAmplitude = Math.min(1, voiceAmplitude * 1.25);
      const nextWaveform = Array.from({ length: MIC_WAVEFORM_SAMPLE_COUNT }, (_, index) => {
        const position = index / Math.max(1, MIC_WAVEFORM_SAMPLE_COUNT - 1);
        const sampleIndex = Math.floor(waveformStart + position * (waveformWindowSamples - 1));
        let smoothedSample = 0;
        for (let offset = -4; offset <= 4; offset += 1) {
          const sourceIndex = Math.min(sampleData.length - 1, Math.max(0, sampleIndex + offset));
          smoothedSample += sampleData[sourceIndex];
        }
        smoothedSample /= 9;
        const normalizedSample = smoothedSample / Math.max(rms * 2.2, 0.02);
        const pitchWave = Math.sin(waveformPhaseRef.current + position * Math.PI * 2 * waveformCycles);
        return Math.max(-1, Math.min(1, (normalizedSample * 0.72 + pitchWave * pitch.confidence * 0.28) * waveformAmplitude));
      });

      setVoiceLevel((previousLevel) => previousLevel * 0.72 + nextLevel * 0.28);
      setIsSpeaking(nextLevel > 0.035);
      setVoiceWaveform((previousWaveform) => previousWaveform.map(
        (previousValue, index) => previousValue * 0.68 + nextWaveform[index] * 0.32
      ));
      animationFrameRef.current = window.requestAnimationFrame(updateVoiceLevel);
    };
    updateVoiceLevel();
  }

  async function startVoiceRecognition() {
    if (!navigator.mediaDevices?.getUserMedia || typeof WebSocket === "undefined") {
      setVoiceError(tHome("voice.unsupportedError"));
      return;
    }
    setVoiceError(null);
    setTranscriptionStatus("listening");
    setFinalTranscript("");
    setPartialTranscript("");
    finalSegmentsRef.current.clear();
    partialSegmentsRef.current.clear();
    audioHistoryRef.current = [];
    nextAudioSequenceRef.current = 0;
    reconnectAttemptsRef.current = 0;
    awaitingFinalRef.current = false;
    sessionActiveRef.current = true;
    captureActiveRef.current = true;
    basePromptBeforeSpeechRef.current = promptText.trim();

    const AudioContextConstructor = window.AudioContext ??
      (window as typeof window & { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!AudioContextConstructor) {
      setVoiceError(tHome("voice.unsupportedError"));
      sessionActiveRef.current = false;
      captureActiveRef.current = false;
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      const audioContext = new AudioContextConstructor({ sampleRate: 24_000 });
      await audioContext.resume();
      const source = audioContext.createMediaStreamSource(stream);
      const analyser = audioContext.createAnalyser();
      const processor = audioContext.createScriptProcessor(4096, 1, 1);
      const silentGain = audioContext.createGain();
      silentGain.gain.value = 0;
      analyser.fftSize = 2048;
      analyser.smoothingTimeConstant = 0.35;
      source.connect(analyser);
      source.connect(processor);
      processor.connect(silentGain);
      silentGain.connect(audioContext.destination);
      processor.onaudioprocess = (event) => {
        if (!captureActiveRef.current) return;
        const channel = event.inputBuffer.getChannelData(0);
        sendAudioChunk({ seq: nextAudioSequenceRef.current++, audio: encodePcm16Base64(channel, audioContext.sampleRate) });
      };
      audioContextRef.current = audioContext;
      mediaStreamRef.current = stream;
      mediaSourceRef.current = source;
      analyserRef.current = analyser;
      audioProcessorRef.current = processor;
      silentGainRef.current = silentGain;
      setIsListening(true);
      openTranscriptionSocket();
      startWaveformLoop(audioContext, analyser);
    } catch (error) {
      sessionActiveRef.current = false;
      stopAudioCapture();
      setIsListening(false);
      setTranscriptionStatus("error");
      setVoiceError(error instanceof DOMException && error.name === "NotAllowedError"
        ? tHome("voice.permissionError")
        : tHome("voice.genericError"));
    }
  }

  function stopVoiceRecognition() {
    if (!sessionActiveRef.current || awaitingFinalRef.current) return;
    awaitingFinalRef.current = true;
    setTranscriptionStatus("processing");
    setIsListening(false);
    stopAudioCapture();
    const socket = transcriptionSocketRef.current;
    if (socket?.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ type: "stop" }));
    }
  }

  function handleToggleMicrophone() {
    if (transcriptionStatus === "processing") return;
    if (isListening) {
      stopVoiceRecognition();
    } else {
      void startVoiceRecognition();
    }
  }

  function handleFilesSelected(event: ChangeEvent<HTMLInputElement>) {
    const fileList = event.target.files;
    if (!fileList || fileList.length === 0) return;

    const nextFiles: AttachedFileItem[] = Array.from(fileList).map((file) => ({
      id: `${file.name}-${file.size}-${file.lastModified}`,
      name: file.name,
      sizeBytes: file.size,
    }));

    setAttachedFiles((prev) => {
      const existingIds = new Set(prev.map((item) => item.id));
      const uniqueNew = nextFiles.filter((item) => !existingIds.has(item.id));
      return [...prev, ...uniqueNew];
    });

    event.target.value = "";
  }

  function handleRemoveFile(fileId: string) {
    setAttachedFiles((prev) => prev.filter((item) => item.id !== fileId));
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isListening) {
      stopVoiceRecognition();
    }
    const trimmed = promptText.trim();
    if (!trimmed && attachedFiles.length === 0) return;

    setCapturedDraft({
      query: trimmed,
      categoryId: selectedCategoryId,
      businessDescription: businessDescription.trim(),
      files: attachedFiles,
    });
  }

  const capturedCategory = capturedDraft?.categoryId
    ? BUSINESS_CATEGORIES.find((cat) => cat.id === capturedDraft.categoryId) ??
      null
    : null;

  const canSubmit = promptText.trim().length > 0 || attachedFiles.length > 0;

  return (
    <div className="relative isolate w-full">
      <BusinessDoodles />
      <span aria-hidden="true" className="samvay-home-glass-panel" />

      <section
        aria-labelledby="welcome-heading"
        className="relative z-10 mx-auto flex w-full max-w-2xl flex-col items-center pt-2 sm:pt-3 md:pt-4"
      >
      {/* 1. Staged welcome heading + supporting sentence */}
      <div className="w-full text-center">
        <h1
          id="welcome-heading"
          aria-label={tHome("welcomeHeading")}
          className="relative flex h-36 w-full items-center justify-center overflow-visible px-4 text-[clamp(1.75rem,7vw,2.25rem)] font-semibold leading-[1.15] tracking-tight text-ink sm:h-40 sm:text-4xl"
        >
          {(
            [
              tHome("titleSteps.business"),
              tHome("titleSteps.department"),
              tHome("titleSteps.conversation"),
            ] as string[]
          ).map((phrase, index) => {
            const relativePosition = (index - titleStep + 3) % 3;
            const isActive = relativePosition === 0;
            const isPrevious = relativePosition === 2;
            const verticalOffset = isActive ? 0 : isPrevious ? -64 : 64;
            const scale = isActive ? 1 : 0.94;
            const opacity = isActive ? 1 : isPrevious ? 0.22 : 0;

            return (
              <span
                key={phrase}
                aria-hidden="true"
                className="absolute inset-0 flex items-center justify-center whitespace-nowrap transition-[transform,filter,opacity] duration-1000 ease-[cubic-bezier(0.22,0.61,0.36,1)] motion-reduce:transition-none"
                style={{
                  transform: `translate3d(0, ${verticalOffset}px, 0) scale(${scale})`,
                  filter: isPrevious ? "blur(2px)" : "blur(0px)",
                  opacity,
                  willChange: "transform, filter, opacity",
                }}
              >
                {phrase}
              </span>
            );
          })}
        </h1>
        <p
          className={`mt-2.5 text-sm text-ink-secondary transition-opacity duration-700 sm:text-base ${
            showSupportingText ? "opacity-100" : "opacity-0"
          }`}
        >
          {tHome("supportingText")}
        </p>
      </div>

      {/* 2. Prominent central microphone control */}
      <div className="my-10 flex flex-col items-center text-center sm:my-12">
        <div className="relative flex items-center justify-center">
          {isListening && (
            <>
              <span
                aria-hidden="true"
                className="absolute h-24 w-24 rounded-full border border-accent animate-[samvay-mic-border-blink_900ms_ease-in-out_infinite]"
              />
              <MicWaveform
                side="left"
                waveform={voiceWaveform}
              />
              <MicWaveform
                side="right"
                waveform={voiceWaveform}
              />
            </>
          )}

          <button
            type="button"
            onClick={handleToggleMicrophone}
            aria-pressed={isListening}
            aria-label={
              isListening
                ? tHome("voice.stopLabel")
                : tHome("voice.idleLabel")
            }
            className={`samvay-mic-button relative z-10 flex h-20 w-20 items-center justify-center rounded-full transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
              isListening
                ? "samvay-mic-button-listening"
                : "hover:bg-card"
            }`}
          >
            <svg
              aria-hidden="true"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.6"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-8 w-8"
            >
              <rect x="9" y="3" width="6" height="11" rx="3" />
              <path d="M5 11a7 7 0 0 0 14 0" />
              <line x1="12" y1="18" x2="12" y2="21" />
              <line x1="9" y1="21" x2="15" y2="21" />
            </svg>
          </button>
        </div>

        <div className="mt-4 space-y-1.5">
          {isListening ? (
            <>
              <p className="text-sm font-medium text-ink">
                {isSpeaking
                  ? tHome("voice.speakingLabel")
                  : tHome("voice.listeningLabel")}
              </p>
              <button
                type="button"
                onClick={stopVoiceRecognition}
                className="rounded-md border border-edge-strong bg-card px-3 py-1 text-xs font-medium text-ink hover:bg-canvas-muted"
              >
                {tHome("voice.stopLabel")}
              </button>
            </>
          ) : transcriptionStatus === "processing" ? (
            <p className="text-sm font-medium text-ink">
              {tHome("voice.processingLabel")}
            </p>
          ) : transcriptionStatus === "completed" ? (
            <p className="text-sm font-medium text-ink">
              {tHome("voice.completedLabel")}
            </p>
          ) : (
            <>
              <p className="text-sm font-medium text-ink">
                {tHome("voice.idleLabel")}
              </p>
              <p className="text-xs text-ink-muted">
                {tHome("voice.idleHint")}
              </p>
            </>
          )}
        </div>

        {(finalTranscript || partialTranscript) && (
          <p className="mt-4 max-w-xl text-sm leading-relaxed text-ink-secondary">
            <span>{finalTranscript}</span>{" "}
            <span className="text-ink-muted italic">{partialTranscript}</span>
          </p>
        )}

        {voiceError && (
          <p
            role="alert"
            className="mt-4 max-w-md rounded-md border border-status-danger-border bg-status-danger-bg px-4 py-2 text-xs text-status-danger-ink"
          >
            {voiceError}
          </p>
        )}
      </div>

      {/* 3. Compact ChatGPT-style prompt bar */}
      <form
        onSubmit={handleSubmit}
        className="mx-auto mt-16 w-full max-w-2xl space-y-4 sm:mt-24"
      >
        <div className="rounded-[2rem] border border-edge bg-canvas p-2 transition-colors focus-within:border-accent focus-within:ring-2 focus-within:ring-accent">
          <label htmlFor={promptInputId} className="sr-only">
            {tHome("prompt.label")}
          </label>
          <div className="flex min-h-12 items-center gap-1.5 px-1">
            <input
              ref={fileInputRef}
              type="file"
              multiple
              onChange={handleFilesSelected}
              className="hidden"
              aria-hidden="true"
              tabIndex={-1}
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              aria-label={tHome("prompt.attachDocument")}
              title={tHome("prompt.attachDocument")}
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-ink-secondary transition-colors hover:bg-canvas-muted hover:text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" className="h-5 w-5">
                <path d="M12 5v14M5 12h14" />
              </svg>
            </button>

            <textarea
              id={promptInputId}
              rows={1}
              value={promptText}
              onChange={(event) => setPromptText(event.target.value)}
              placeholder={tHome("prompt.placeholder")}
              className="min-h-10 min-w-0 flex-1 resize-none bg-transparent px-2 py-2.5 text-sm leading-relaxed text-ink placeholder:text-ink-muted focus:outline-none sm:text-base"
            />

            <BusinessCategorySelector
              selectedCategoryId={selectedCategoryId}
              onSelectCategory={setSelectedCategoryId}
              businessDescription={businessDescription}
              onChangeBusinessDescription={setBusinessDescription}
              compact
              compactLabel={tHome("prompt.thinkMode")}
            />

            <button
              type="submit"
              disabled={!canSubmit}
              aria-label={tHome("prompt.submit")}
              title={tHome("prompt.submit")}
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-accent text-on-accent transition-colors hover:bg-accent-hover disabled:cursor-not-allowed disabled:bg-edge-strong disabled:text-ink-muted"
            >
              <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" className="h-5 w-5">
                <path d="M8 14v-4M12 17V7M16 14v-4" />
              </svg>
            </button>
          </div>

          {attachedFiles.length > 0 && (
            <div className="border-t border-edge px-3 pb-2 pt-2">
              <div className="flex flex-wrap gap-2">
                {attachedFiles.map((file) => (
                  <span
                    key={file.id}
                    className="inline-flex items-center gap-2 rounded-full border border-edge bg-canvas px-2.5 py-1 text-xs text-ink"
                  >
                    <span className="max-w-[200px] truncate">{file.name}</span>
                    <span className="text-[11px] text-ink-muted">
                      {formatFileSize(file.sizeBytes)}
                    </span>
                    <button
                      type="button"
                      onClick={() => handleRemoveFile(file.id)}
                      className="text-[11px] text-ink-muted underline underline-offset-2 hover:text-ink"
                    >
                      {tCommon("actions.remove")}
                    </button>
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </form>

      {capturedDraft && (
        <div
          role="status"
          className="mt-6 w-full rounded-xl border border-edge bg-card p-4"
        >
          <div className="flex items-start justify-between gap-4">
            <div>
              <p className="text-sm font-medium text-ink">
                {tHome("prompt.draftCaptured.title")}
              </p>
              <p className="mt-0.5 text-xs text-ink-muted">
                {tHome("prompt.draftCaptured.subtitle")}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setCapturedDraft(null)}
              className="text-xs text-ink-muted underline underline-offset-2 hover:text-ink"
            >
              {tCommon("actions.dismiss")}
            </button>
          </div>

          <dl className="mt-3 space-y-1.5 border-t border-edge pt-3 text-xs">
            <div className="flex flex-col gap-0.5 sm:flex-row sm:gap-3">
              <dt className="w-36 shrink-0 font-medium text-ink-secondary">
                {tHome("prompt.draftCaptured.promptLabel")}
              </dt>
              <dd className="text-ink">
                {capturedDraft.query ||
                  tHome("prompt.draftCaptured.noneSelected")}
              </dd>
            </div>
            <div className="flex flex-col gap-0.5 sm:flex-row sm:gap-3">
              <dt className="w-36 shrink-0 font-medium text-ink-secondary">
                {tHome("prompt.draftCaptured.categoryLabel")}
              </dt>
              <dd className="text-ink">
                {capturedCategory
                  ? tCategories(`items.${capturedCategory.translationKey}`)
                  : tHome("prompt.draftCaptured.noneSelected")}
              </dd>
            </div>
            {capturedDraft.businessDescription && (
              <div className="flex flex-col gap-0.5 sm:flex-row sm:gap-3">
                <dt className="w-36 shrink-0 font-medium text-ink-secondary">
                  {tHome("prompt.draftCaptured.descriptionLabel")}
                </dt>
                <dd className="text-ink">
                  {capturedDraft.businessDescription}
                </dd>
              </div>
            )}
            {capturedDraft.files.length > 0 && (
              <div className="flex flex-col gap-0.5 sm:flex-row sm:gap-3">
                <dt className="w-36 shrink-0 font-medium text-ink-secondary">
                  {tHome("prompt.draftCaptured.filesLabel")}
                </dt>
                <dd className="text-ink">
                  {capturedDraft.files.map((f) => f.name).join(", ")}
                </dd>
              </div>
            )}
          </dl>
        </div>
      )}
      </section>
    </div>
  );
}
