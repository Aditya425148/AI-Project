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

interface SpeechRecognitionAlternativeLike {
  transcript: string;
}

interface SpeechRecognitionResultLike {
  isFinal: boolean;
  length: number;
  [index: number]: SpeechRecognitionAlternativeLike;
}

interface SpeechRecognitionResultListLike {
  length: number;
  [index: number]: SpeechRecognitionResultLike;
}

interface SpeechRecognitionEventLike {
  resultIndex: number;
  results: SpeechRecognitionResultListLike;
}

interface SpeechRecognitionErrorEventLike {
  error: string;
}

interface SpeechRecognitionInstance {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onstart: (() => void) | null;
  onspeechstart: (() => void) | null;
  onspeechend: (() => void) | null;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: SpeechRecognitionErrorEventLike) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

type SpeechRecognitionConstructor = new () => SpeechRecognitionInstance;

function getSpeechRecognitionConstructor(): SpeechRecognitionConstructor | null {
  if (typeof window === "undefined") return null;
  const win = window as unknown as {
    SpeechRecognition?: SpeechRecognitionConstructor;
    webkitSpeechRecognition?: SpeechRecognitionConstructor;
  };
  return win.SpeechRecognition ?? win.webkitSpeechRecognition ?? null;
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
  const [voiceError, setVoiceError] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);
  const basePromptBeforeSpeechRef = useRef<string>("");
  const promptInputId = useId();

  useEffect(() => {
    return () => {
      recognitionRef.current?.stop();
      recognitionRef.current = null;
    };
  }, []);

  function stopVoiceRecognition() {
    recognitionRef.current?.stop();
    recognitionRef.current = null;
    setIsListening(false);
    setIsSpeaking(false);
  }

  function startVoiceRecognition() {
    setVoiceError(null);
    const SpeechRec = getSpeechRecognitionConstructor();
    if (!SpeechRec) {
      setVoiceError(tHome("voice.unsupportedError"));
      return;
    }

    try {
      const recognition = new SpeechRec();
      recognition.lang = locale === "hi" ? "hi-IN" : "en-IN";
      recognition.interimResults = true;
      recognition.continuous = true;

      basePromptBeforeSpeechRef.current = promptText.trim();

      recognition.onstart = () => {
        setIsListening(true);
        setIsSpeaking(false);
      };

      recognition.onspeechstart = () => {
        setIsSpeaking(true);
      };

      recognition.onspeechend = () => {
        setIsSpeaking(false);
      };

      recognition.onresult = (event: SpeechRecognitionEventLike) => {
        let finalText = "";
        let interimText = "";

        for (let i = 0; i < event.results.length; i += 1) {
          const result = event.results[i];
          const transcript = result[0]?.transcript ?? "";
          if (result.isFinal) {
            finalText += transcript;
          } else {
            interimText += transcript;
          }
        }

        const spoken = `${finalText} ${interimText}`.trim();
        const base = basePromptBeforeSpeechRef.current;
        setPromptText(base ? `${base} ${spoken}`.trim() : spoken);
      };

      recognition.onerror = (event: SpeechRecognitionErrorEventLike) => {
        if (
          event.error === "not-allowed" ||
          event.error === "service-not-allowed"
        ) {
          setVoiceError(tHome("voice.permissionError"));
        } else {
          setVoiceError(tHome("voice.genericError"));
        }
        setIsListening(false);
        setIsSpeaking(false);
      };

      recognition.onend = () => {
        setIsListening(false);
        setIsSpeaking(false);
        recognitionRef.current = null;
      };

      recognitionRef.current = recognition;
      recognition.start();
    } catch {
      setVoiceError(tHome("voice.genericError"));
      setIsListening(false);
      setIsSpeaking(false);
    }
  }

  function handleToggleMicrophone() {
    if (isListening) {
      stopVoiceRecognition();
    } else {
      startVoiceRecognition();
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
    <section
      aria-labelledby="welcome-heading"
      className="mx-auto flex w-full max-w-2xl flex-col items-center pt-2 sm:pt-3 md:pt-4"
    >
      {/* 1. Simple welcome heading + supporting sentence */}
      <div className="text-center">
        <h1
          id="welcome-heading"
          className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl"
        >
          {tHome("welcomeHeading")}
        </h1>
        <p className="mt-2.5 text-sm text-ink-secondary sm:text-base">
          {tHome("supportingText")}
        </p>
      </div>

      {/* 2. Prominent central microphone control */}
      <div className="my-10 flex flex-col items-center text-center sm:my-12">
        <div className="relative flex items-center justify-center">
          {isListening && (
            <span
              aria-hidden="true"
              className={`absolute h-24 w-24 rounded-full border border-accent/35 ${
                isSpeaking ? "animate-ping" : "animate-pulse"
              }`}
            />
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
            className={`relative z-10 flex h-20 w-20 items-center justify-center rounded-full border shadow-[var(--shadow-mic)] transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65 ${
              isListening
                ? "border-accent bg-accent text-on-accent hover:bg-accent-hover"
                : "border-edge-strong bg-card text-ink hover:border-accent hover:text-accent-ink"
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

        {voiceError && (
          <p
            role="alert"
            className="mt-4 max-w-md rounded-md border border-status-danger-border bg-status-danger-bg px-4 py-2 text-xs text-status-danger-ink"
          >
            {voiceError}
          </p>
        )}
      </div>

      {/* 3. Main prompt bar positioned slightly lower with integrated compact category selector */}
      <form onSubmit={handleSubmit} className="w-full space-y-4">
        <div className="rounded-xl border border-edge bg-card shadow-[var(--shadow-nav)] transition-colors focus-within:border-accent/55 focus-within:ring-2 focus-within:ring-accent/15">
          <label htmlFor={promptInputId} className="sr-only">
            {tHome("prompt.label")}
          </label>
          <textarea
            id={promptInputId}
            rows={3}
            value={promptText}
            onChange={(event) => setPromptText(event.target.value)}
            placeholder={tHome("prompt.placeholder")}
            className="block w-full resize-y rounded-t-lg bg-transparent px-4 pt-4 pb-2 text-sm leading-relaxed text-ink placeholder:text-ink-muted focus:outline-none sm:text-base"
          />

          {attachedFiles.length > 0 && (
            <div className="border-t border-edge bg-canvas px-4 py-2.5">
              <p className="mb-1.5 text-[11px] font-medium text-ink-muted">
                {tHome("prompt.attachedHeading")}
              </p>
              <div className="flex flex-wrap gap-2">
                {attachedFiles.map((file) => (
                  <span
                    key={file.id}
                    className="inline-flex items-center gap-2 rounded border border-edge bg-card px-2.5 py-1 text-xs text-ink"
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

          <div className="flex flex-wrap items-center justify-between gap-2.5 border-t border-edge px-3.5 py-2.5">
            <div className="flex flex-wrap items-center gap-2">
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
                className="whitespace-nowrap rounded-md border border-edge bg-canvas px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-edge-strong hover:bg-canvas-muted"
              >
                {tHome("prompt.attachDocument")}
              </button>

              <BusinessCategorySelector
                selectedCategoryId={selectedCategoryId}
                onSelectCategory={setSelectedCategoryId}
                businessDescription={businessDescription}
                onChangeBusinessDescription={setBusinessDescription}
              />
            </div>

            <button
              type="submit"
              disabled={!canSubmit}
              className="whitespace-nowrap rounded-md bg-accent px-4 py-1.5 text-xs font-medium text-on-accent transition-colors hover:bg-accent-hover disabled:cursor-not-allowed disabled:bg-edge-strong disabled:text-ink-muted"
            >
              {tHome("prompt.submit")}
            </button>
          </div>
        </div>
      </form>

      {capturedDraft && (
        <div
          role="status"
          className="mt-6 w-full rounded-xl border border-edge bg-card p-4 shadow-[var(--shadow-card)]"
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
  );
}
