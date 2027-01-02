"use client";
import { useState, useEffect } from "react";
import { useTranslations } from "next-intl";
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
      <svg
        viewBox="0 0 120 120"
        className="samvay-doodle samvay-doodle-team"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="2.2"
      >
        <circle cx="28" cy="35" r="8" />
        <circle cx="60" cy="27" r="9" />
        <circle cx="92" cy="35" r="8" />
        <path d="M14 70v-9c0-8 6-13 14-13s14 5 14 13v9M42 68V53c0-9 8-15 18-15s18 6 18 15v15M78 70v-9c0-8 6-13 14-13s14 5 14 13v9M11 72h36M42 70h36M75 72h34" />
        <path d="m96 15 5-8m4 15 8-2m-7 10 7 4" />
      </svg>

      <svg
        viewBox="0 0 120 120"
        className="samvay-doodle samvay-doodle-target"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="2.2"
      >
        <circle cx="48" cy="58" r="25" />
        <circle cx="48" cy="58" r="15" />
        <circle cx="48" cy="58" r="5" />
        <path d="m48 58 40-34m-10 1h11v11m-2-19 5-8m4 15 8-2m-7 10 7 4" />
      </svg>

      <svg
        viewBox="0 0 120 120"
        className="samvay-doodle samvay-doodle-government"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="2.2"
      >
        <path d="m14 39 46-21 46 21-46 10-46-10Z" />
        <path d="M23 51v35M38 54v32M53 57v29M67 57v29M82 54v32M97 51v35M17 89h86M11 97h98" />
        <path d="M60 18V7m0 0h18l-8 7 8 7H60m39 1-5-7m9 21 8-2m-7 10 7 4" />
      </svg>

      <svg
        viewBox="0 0 120 120"
        className="samvay-doodle samvay-doodle-gears"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="2.2"
      >
        <circle cx="43" cy="70" r="13" />
        <circle cx="78" cy="43" r="10" />
        <circle cx="43" cy="70" r="4" />
        <circle cx="78" cy="43" r="3" />
        <path d="m31 64-5-3m9-7-1-6m12 8 4-5m-8 30-4 5m14-8 5 3m-2-13 6-1M69 35l-4-4m10 0 1-6m10 10 5-2m-6 13 5 3" />
      </svg>

      <svg
        viewBox="0 0 120 120"
        className="samvay-doodle samvay-doodle-growth"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="2.2"
      >
        <path d="M18 96h82M22 96V84m16 12V73m16 23V60m16 36V44M19 78c15-5 26-12 37-24 9-10 18-16 38-25m-10 0 10-1-1 10" />
        <path d="m99 17 5-7m4 15 8-2m-7 10 7 4" />
      </svg>

      <svg
        viewBox="0 0 120 120"
        className="samvay-doodle samvay-doodle-laptop"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="2.2"
      >
        <rect x="15" y="20" width="90" height="61" rx="5" />
        <path d="M8 88h104l-9 11H17L8 88Zm42-42 9-8m0 0 9 8m-9-8v22m-14-8 5 5-5 5m27-10-5 5 5 5m32 21 8-2m-5 12 7 4" />
      </svg>

      <svg
        viewBox="0 0 120 120"
        className="samvay-doodle samvay-doodle-checklist"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="2.2"
      >
        <g transform="rotate(9 60 60)">
          <rect x="19" y="14" width="82" height="92" rx="7" />
          <path d="m31 36 5 5 9-11m9 8h33M31 59l5 5 9-11m9 8h33M31 82l5 5 9-11m9 8h33" />
        </g>
        <path d="m102 37 8-1m-6 11 7 4m-13 4 4 7" />
      </svg>

      <svg
        viewBox="0 0 120 120"
        className="samvay-doodle samvay-doodle-handshake"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="2.2"
      >
        <path d="m14 51 15-13 19 8 10-6c4-2 8-1 11 2l4 4 13-6 18 14-11 18-13-8-11 12c-3 3-7 3-10 0l-4-4-4 2c-3 2-7 0-8-3l-1-2c-4 1-8-2-8-6l-1-2-8 5-16-19Z" />
        <path d="m47 47 12 9c3 2 7 1 9-2l4-5M43 70l8-5m-3 11 8-6m0 11 7-6m1 9 6-6m-78-23-7 7m79-7 7 6" />
      </svg>

      <svg
        viewBox="0 0 120 120"
        className="samvay-doodle samvay-doodle-briefcase"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="2.2"
      >
        <rect x="18" y="39" width="84" height="56" rx="8" />
        <path d="M18 57h84M49 39v-8c0-4 3-7 7-7h8c4 0 7 3 7 7v8M55 57v8h10v-8m36 25 8 4m-12 7 5 7m-2-19 9-1" />
      </svg>

      <svg
        viewBox="0 0 120 120"
        className="samvay-doodle samvay-doodle-bulb"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="2.2"
      >
        <path d="M60 20c-15 0-25 11-25 25 0 10 5 16 12 22 4 3 5 7 5 12h16c0-5 1-9 5-12 7-6 12-12 12-22 0-14-10-25-25-25Z" />
        <path d="M52 87h16m-14 7h12M60 20v-8m-25 15-6-6m56 6 6-6m-67 29H15m90 0h-9" />
      </svg>

      <svg
        viewBox="0 0 120 120"
        className="samvay-doodle samvay-doodle-coins"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="2.2"
      >
        <ellipse cx="42" cy="80" rx="20" ry="8" />
        <path d="M22 80v17c0 4 9 8 20 8s20-4 20-8V80M22 89c0 4 9 8 20 8s20-4 20-8" />
        <ellipse cx="72" cy="65" rx="20" ry="8" />
        <path d="M52 65v17c0 4 9 8 20 8s20-4 20-8V65M52 74c0 4 9 8 20 8s20-4 20-8" />
      </svg>

      <svg
        viewBox="0 0 120 120"
        className="samvay-doodle samvay-doodle-bars"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="2.2"
      >
        <path d="M17 101h89M25 101V77h12v24M46 101V62h12v39M67 101V46h12v55M88 101V29h12v72" />
      </svg>
    </div>
  );
}

export function Welcome({
  isListening,
  level,
  handleToggleMicrophone,
  transcriptionStatus,
}: {
  isListening: boolean;
  level: number;
  handleToggleMicrophone: () => void;
  transcriptionStatus: string;
}) {
  const tHome = useTranslations("home");
  const [titleStep, setTitleStep] = useState(0);
  const showSupportingText = true,
    isSpeaking = level > 0.1,
    voiceWaveform = Array.from(
      { length: 96 },
      (_, i) => Math.sin(i * 0.35) * level,
    ),
    stopVoiceRecognition = handleToggleMicrophone;
  useEffect(() => {
    const titleCycle = window.setInterval(
      () => setTitleStep((previousStep) => (previousStep + 1) % 3),
      3000,
    );

    return () => {
      window.clearInterval(titleCycle);
    };
  }, []);
  return (
    <>
      {" "}
      <BusinessDoodles />
      <span aria-hidden="true" className="samvay-home-glass-panel" />
      <div className="relative z-10 w-full text-center">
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
      <div className="relative z-10 my-10 flex flex-col items-center text-center sm:my-12">
        <div className="relative flex items-center justify-center">
          {isListening && (
            <>
              <span
                aria-hidden="true"
                className="absolute h-24 w-24 rounded-full border border-accent animate-[samvay-mic-border-blink_900ms_ease-in-out_infinite]"
              />
              <MicWaveform side="left" waveform={voiceWaveform} />
              <MicWaveform side="right" waveform={voiceWaveform} />
            </>
          )}

          <button
            type="button"
            onClick={handleToggleMicrophone}
            aria-pressed={isListening}
            aria-label={
              isListening ? tHome("voice.stopLabel") : tHome("voice.idleLabel")
            }
            className={`samvay-mic-button relative z-10 flex h-20 w-20 items-center justify-center rounded-full transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
              isListening ? "samvay-mic-button-listening" : "hover:bg-card"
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
      </div>
    </>
  );
}
