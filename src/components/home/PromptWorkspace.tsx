"use client";
import Link from "next/link";
import { useState, useEffect, useRef, Suspense, useEffectEvent } from "react";
import { useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { useLocaleSwitcher } from "@/components/providers/LocaleProvider";
import {
  useLive,
  api,
  upload,
  Confirm,
  Schedule,
  Sources,
  type Check,
  guideText,
  type Doc,
  type Proposal,
} from "@/lib/live";
import { useVoice } from "./useVoice";
import { Welcome } from "./Welcome";
type Payload = {
  client: string;
  text: string;
  conversation: string | null;
  locale: string;
  think: boolean;
  source: string;
  attachments: string[];
  agent: string | null;
};
type Result = {
  document_question?: boolean;
  local_approvals?: boolean;
  answer: string;
  lang: string;
  mode: string;
  checks: Check[];
  proposal?: Proposal;
  activity: {
    agent: string;
    mode: string;
    priority?: string;
    status: string;
  }[];
  artifacts: {
    ComplianceDominoAgent?: { affected: string[] };
    IndependentAuditAgent?: { status: string; blockers: string[] };
    ComplianceReminderAgent?: { date: string; label: string };
    RegulatoryDigitalTwinAgent?: { id?: string };
    ZeroFormIntelligenceAgent?: unknown;
    DocumentVerificationAgent?: {
      conflicts: { field: string; old: string; new: string }[];
    };
    DocumentIntelligenceAgent?: { documents: Doc[] };
  };
};
type Turn = {
  id: string;
  conversation: string;
  status: string;
  input: Payload;
  result?: Result;
  files?: File[];
  vault?: boolean;
  error?: string;
};
function AttachmentPreview({
  file,
  remove,
}: {
  file: File;
  remove: () => void;
}) {
  const [url, set] = useState("");
  useEffect(() => {
    if (!["image/png", "image/jpeg"].includes(file.type)) return;
    const path = URL.createObjectURL(file);
    queueMicrotask(() => set(path));
    return () => URL.revokeObjectURL(path);
  }, [file]);
  return (
    <button onClick={remove}>
      {url && (
        <span
          className="inline-block h-9 w-9 rounded bg-cover"
          style={{ backgroundImage: "url(" + url + ")" }}
        />
      )}
      {file.name} ({Math.ceil(file.size / 1024)} KB) remove
    </button>
  );
}
function Content() {
  const params = useSearchParams();
  const { session } = useLive();
  const [promoted, setPromoted] = useState<{ from: string; to: string } | null>(
    null,
  );
  const requestedConversation = params.get("conversation");
  const newToken = params.get("new");
  const agent = params.get("agent");
  const stored =
    !newToken && typeof window !== "undefined"
      ? sessionStorage.getItem("last-" + session.business)
      : null;
  const validStored =
    stored && session.conversations.some((conv) => conv.id === stored)
      ? stored
      : null;
  useEffect(() => {
    if (stored && !validStored) {
      sessionStorage.removeItem("last-" + session.business);
    }
  }, [stored, validStored, session.business]);
  const current = requestedConversation || validStored;
  const candidateKey =
    session.business +
    ":" +
    (requestedConversation
      ? "conv:" + requestedConversation
      : newToken
        ? "new:" + newToken
        : "last:" + (current || "empty")) +
    ":" +
    (agent || "");
  const activeKey =
    promoted && promoted.to === candidateKey ? promoted.from : candidateKey;
  return (
    <Chat
      key={activeKey}
      initial={current}
      agent={agent}
      onCreate={(id) => {
        setPromoted({
          from: activeKey,
          to: session.business + ":conv:" + id + ":" + (agent || ""),
        });
      }}
    />
  );
}
export function PromptWorkspace() {
  return (
    <Suspense>
      <Content />
    </Suspense>
  );
}
function Chat({
  initial: original,
  agent,
  onCreate,
}: {
  initial: string | null;
  agent: string | null;
  onCreate: (id: string) => void;
}) {
  const [initial] = useState(original);
  const { session, refresh, report } = useLive(),
    { locale } = useLocaleSwitcher(),
    t = useTranslations("home");
  const [turns, update] = useState<Turn[]>([]),
    [loading, load] = useState(!!initial),
    [text, edit] = useState(""),
    [busy, setBusy] = useState(false),
    [stage, show] = useState(""),
    [think, review] = useState(false),
    [files, attach] = useState<File[]>([]),
    [vault, save] = useState(false),
    [docs, list] = useState<Doc[]>([]),
    [picked, pick] = useState(""),
    [options, menu] = useState(false),
    [voiceMode, listen] = useState(false),
    [audible, sound] = useState(true);
  const [handsFree, auto] = useState(false),
    [countdown, count] = useState(0);
  const voice = useVoice(locale, (s, needsReview) => {
    if (
      handsFree &&
      !needsReview &&
      !text &&
      !files.length &&
      !picked &&
      /^(hello|hi|namaste|what is pending|show my pending tasks)[?.! ]*$/i.test(
        s,
      )
    )
      count(4);
    edit((p) => [p, s].filter(Boolean).join(" "));
    listen(true);
  });
  const ref = useRef<HTMLInputElement>(null),
    log = useRef<HTMLDivElement>(null),
    near = useRef(true),
    conversation = useRef(initial),
    ctrl = useRef<AbortController | null>(null),
    stream = useRef<EventSource | null>(null),
    run = useRef(""),
    locked = useRef(false);
  const key = "last-" + session.business;
  const recording = voice.status === "recording",
    active = turns.length > 0;
  function remember(id: string) {
    conversation.current = id;
    sessionStorage.setItem(key, id);
    if (location.search.includes("new=") || !location.search.includes("conversation=")) {
      onCreate(id);
      window.history.replaceState(
        window.history.state,
        "",
        "/?conversation=" +
          encodeURIComponent(id) +
          (agent ? "&agent=" + encodeURIComponent(agent) : ""),
      );
    }
  }
  function release() {
    locked.current = false;
    setBusy(false);
    show("");
    stream.current?.close();
    run.current = "";
  }
  function patch(client: string, change: Partial<Turn>) {
    update((prev) =>
      prev.map((m) => (m.input.client === client ? { ...m, ...change } : m)),
    );
  }
  function follow(m: Turn) {
    remember(m.conversation);
    run.current = m.id;
    locked.current = true;
    setBusy(true);
    const es = new EventSource("/api/runs/" + m.id + "/events");
    stream.current = es;
    let errors = 0;
    es.onerror = () => {
      if (++errors > 2) {
        release();
        patch(m.input.client, {
          status: "failed",
          error: "Connection interrupted",
        });
      }
    };
    es.onmessage = (e) => {
      const { stage, payload } = JSON.parse(e.data);
      if (stage === "agent")
        show(payload.agent_id + " · " + payload.task_status);
      if (stage === "running") show(payload.stage);
      if (["completed", "failed", "cancelled"].includes(stage)) {
        release();
        if (stage === "completed" && !payload.answer) {
          location.reload();
          return;
        }
        patch(m.input.client, {
          status: stage,
          result: stage === "completed" ? payload : undefined,
        });
        if (stage === "completed" && m.input.source === "voice" && audible)
          void voice.speak(payload.answer, payload.lang);
        void refresh();
      }
    };
  }
  const autoSubmit = useEffectEvent(() => {
    void submit();
  });
  useEffect(() => {
    if (!countdown) return;
    const timer = setTimeout(() => {
      if (countdown === 1) autoSubmit();
      count(countdown - 1);
    }, 1000);
    return () => clearTimeout(timer);
  }, [countdown]);
  const restore = useEffectEvent((data: Turn[]) => {
    update(data);
    const last = data.at(-1);
    if (last && ["queued", "running"].includes(last.status)) follow(last);
  });
  useEffect(() => {
    const abort = new AbortController();
    if (!initial) sessionStorage.removeItem(key);
    else {
      sessionStorage.setItem(key, initial);
      api<Turn[]>(
        "conversations/" + initial + "/messages",
        undefined,
        "GET",
        abort.signal,
      )
        .then(restore)
        .catch(() => {
          if (!abort.signal.aborted) {
            if (sessionStorage.getItem(key) === initial) {
              sessionStorage.removeItem(key);
            }
            conversation.current = null;
            show("Could not load conversation. Start a new chat or reload.");
          }
        })
        .finally(() => {
          if (!abort.signal.aborted) load(false);
        });
    }
    return () => {
      abort.abort();
      ctrl.current?.abort();
      stream.current?.close();
    };
  }, [initial, key]);
  useEffect(() => {
    if (near.current && log.current)
      log.current.scrollTop = log.current.scrollHeight;
  }, [turns, stage]);
  async function submit(retry?: Turn) {
    if (
      locked.current ||
      ["recording", "starting", "processing"].includes(voice.status) ||
      loading ||
      (!retry && !text.trim() && !files.length && !picked)
    )
      return;
    locked.current = true;
    setBusy(true);
    count(0);
    voice.clear();
    voice.quiet();
    const input: Payload = retry?.input || {
      client: crypto.randomUUID(),
      text: text.trim(),
      conversation: conversation.current,
      attachments: picked ? [picked] : [],
      think,
      locale,
      source: voiceMode ? "voice" : files.length ? "attachment" : "text",
      agent,
    };
    const m = retry || {
      input,
      status: "queued",
      id: "",
      conversation: "",
      files,
      vault,
    };
    if (retry) patch(input.client, { status: "queued", error: "" });
    else update((prev) => [...prev, m]);
    edit("");
    attach([]);
    pick("");
    menu(false);
    listen(false);
    const request = new AbortController();
    ctrl.current = request;
    try {
      const ids = [...input.attachments];
      for (const [i, f] of (m.files || []).entries()) {
        show("Reading " + (i + 1) + " / " + m.files!.length + " · " + f.name);
        ids.push((await upload(f, !!m.vault, request.signal)).id);
      }
      const data = await api<Turn>(
        "chat/turns",
        { ...input, attachments: ids },
        "POST",
        request.signal,
      );
      if (request.signal.aborted) return;
      const changed = {
        id: data.id,
        status: data.status,
        conversation: data.conversation,
      };
      patch(input.client, changed);
      follow({ ...m, ...changed });
    } catch (e) {
      if (!request.signal.aborted) {
        patch(input.client, { status: "failed", error: (e as Error).message });
        release();
      }
    }
  }
  function stop() {
    ctrl.current?.abort();
    if (run.current) void api("runs/" + run.current + "/cancel", {});
    const last = turns.at(-1);
    if (last) patch(last.input.client, { status: "cancelled" });
    release();
  }
  if (loading) return <p>…</p>;
  return (
    <div className="relative isolate mx-auto w-full">
      <section
        className={
          "mx-auto flex w-full max-w-2xl flex-col items-center pt-2 sm:pt-3 md:pt-4 " +
          (active ? "thread" : "")
        }
      >
        {!active ? (
          <Welcome
            isListening={recording}
            level={voice.level}
            handleToggleMicrophone={voice.toggle}
            transcriptionStatus={voice.status}
          />
        ) : (
          <div
            ref={log}
            onScroll={(e) => {
              const l = e.currentTarget;
              near.current = l.scrollHeight - l.scrollTop - l.clientHeight < 90;
            }}
            className="live w-full min-h-0 flex-1 space-y-7 overflow-y-auto px-1 pb-6"
          >
            {turns.map((m, i) => {
              const r = m.result,
                a = r?.artifacts;
              const paragraphs = r?.answer.split("\n\n") ?? [];
              const followUp = r?.checks.some(c => c.guide) && paragraphs.at(-1)?.includes("?")
                ? paragraphs.pop() : undefined;
              return (
                <article key={m.input.client} className="space-y-4">
                  <div className="ml-auto w-fit max-w-[86%] rounded-3xl bg-canvas-muted px-5 py-3 whitespace-pre-wrap">
                    {m.input.text}
                    {(m.files?.length || m.input.attachments.length) > 0 && (
                      <p>
                        ▧{" "}
                        {m.files?.map((f) => f.name).join(", ") ||
                          "Attached evidence"}
                      </p>
                    )}
                  </div>
                  {r && (
                    <>
                      <small>
                        SAMVAY AI · {r.mode} ·{" "}
                        {r.lang === "hi"
                          ? /[\u0900-\u097f]/.test(r.answer)
                            ? "हिन्दी"
                            : "Hinglish"
                          : "English"}
                      </small>
                      <div className="space-y-3 leading-6">
<<<<<<< HEAD
                        {r.answer.split(/(```[\s\S]*?```)/g).map((seg, bi) => {
                          if (seg.startsWith("```") && seg.endsWith("```")) {
                            const codeBody = seg.replace(/^```[^\n]*\n?/, "").replace(/```$/, "");
                            return (
                              <pre
                                key={bi}
                                className="overflow-x-auto rounded-xl bg-canvas-muted p-3 text-xs leading-5 font-mono"
                              >
                                <code>{codeBody}</code>
                              </pre>
                            );
                          }
                          return seg
                            .split("\n\n")
                            .filter(Boolean)
                            .map((p, j) => (
                              <p key={`${bi}-${j}`} className="whitespace-pre-wrap">
                                {p
                                  .split("**")
                                  .map((s, k) =>
                                    k % 2 ? <strong key={k}>{s}</strong> : s,
                                  )}
                              </p>
                            ));
                        })}
=======
                        {paragraphs.map((p, j) => (
                          <p key={j}>
                            {p
                              .split("**")
                              .map((s, k) =>
                                k % 2 ? <strong key={k}>{s}</strong> : s,
                              )}
                          </p>
                        ))}
>>>>>>> origin/Ai-ka-aloo-paratha
                      </div>
                      {r.document_question && r.checks.some(c => c.agent === "FSSAIAgent" && c.source) && (
                        <div className="flex flex-wrap gap-2">
                          <a className="chip" target="_blank" rel="noreferrer" href="https://foscos.fssai.gov.in/public/assets/docs/DocumentsrequiredforRegistrationCertificate.pdf">Registration checklist ↗</a>
                          <a className="chip" target="_blank" rel="noreferrer" href="https://foscos.fssai.gov.in/document-required/SL">State licence ↗</a>
                          <a className="chip" target="_blank" rel="noreferrer" href="https://foscos.fssai.gov.in/document-required/CL">Central licence ↗</a>
                        </div>
                      )}
                      {r.local_approvals && (
                        <a className="chip" target="_blank" rel="noreferrer" href="https://www.nsws.gov.in/">
                          NSWS · Know Your Approvals ↗
                        </a>
                      )}
                      <Sources checks={r.checks} hi={r.lang === "hi"} />
                      {followUp && <p className="font-medium leading-6">{followUp}</p>}
                      <details>
                        <summary>Activity · {r.activity.length}</summary>
                        {r.activity.map((x, j) => (
                          <p key={j}>
                            {x.agent} · {x.mode} / {x.status}{" "}
                            {x.priority && " / " + x.priority}
                          </p>
                        ))}
                        {r.checks.map((c) => (
                          <div
                            key={c.agent}
                            className="my-2 rounded-lg bg-canvas-muted p-3"
                          >
                            <p>
                              {c.kind} / {c.status}
                            </p>
                            <p>{c.message}</p>
                            <small>{c.missing.join(", ")}</small>
                          </div>
                        ))}
                        {a?.ComplianceDominoAgent && (
                          <p>
                            Recheck order /{" "}
                            {a.ComplianceDominoAgent.affected.join(" / ")}
                          </p>
                        )}
                        {a?.IndependentAuditAgent && (
                          <p>
                            Audit / {a.IndependentAuditAgent.status} /{" "}
                            {a.IndependentAuditAgent.blockers.join(", ")}
                          </p>
                        )}
                      </details>
                      {a?.DocumentIntelligenceAgent?.documents.map((x) => (
                        <p className="panel" key={x.id}>
                          {x.kind} ·{" "}
                          {x.values
                            .map((v) => v.value + " (p. " + v.page + ")")
                            .join(", ")}
                        </p>
                      ))}
                      {a?.DocumentVerificationAgent?.conflicts.map((x, j) => (
                        <p key={j}>
                          {x.field} · {x.old} → {x.new}
                        </p>
                      ))}
                      {!!a?.DocumentVerificationAgent && (
                        <a href="/documents" className="chip">
                          Review evidence
                        </a>
                      )}
                      {!!a?.RegulatoryDigitalTwinAgent?.id && (
                        <a className="chip" href={"/digital-twin#scenario=" + a.RegulatoryDigitalTwinAgent.id}>
                          Compare scenario
                        </a>
                      )}
                      {!!a?.ComplianceReminderAgent && (
                        <Schedule
                          {...a.ComplianceReminderAgent}
                          lang={r.lang}
                        />
                      )}
                      {r.proposal &&
                        session.proposals.some(
                          (p) => p.id === r.proposal?.id,
                        ) &&
                        i === turns.length - 1 && (
                          <Confirm proposal={r.proposal} />
                        )}
                      <div className="flex flex-wrap gap-1">
                        <button
                          onClick={() =>
                            navigator.clipboard.writeText([r.answer, guideText(r.checks)].filter(Boolean).join("\n\n"))
                          }
                        >
                          Copy
                        </button>
                        <button onClick={() => voice.speak([r.answer, guideText(r.checks, false)].join("\n"), r.lang)}>
                          Read aloud
                        </button>
                        <a className="chip" href="/compliance">
                          Action plan & draft
                        </a>
                      </div>
                    </>
                  )}
                  {["failed", "cancelled"].includes(m.status) && (
                    <p>
                      {m.error || m.status}{" "}
                      <button
                        onClick={() =>
                          submit(
                            m.status === "cancelled"
                              ? {
                                  ...m,
                                  input: {
                                    ...m.input,
                                    client: crypto.randomUUID(),
                                  },
                                }
                              : m,
                          )
                        }
                      >
                        Retry
                      </button>
                    </p>
                  )}
                </article>
              );
            })}
          </div>
        )}
        <div
          className={
            "relative z-10 w-full " + (active ? "pt-2" : "mt-16 sm:mt-24")
          }
        >
          <div className="live max-h-[33dvh] space-y-1 overflow-auto text-sm">
            {agent && (
              <p>
                {agent} · <Link href="/">Clear focus</Link>
              </p>
            )}
            {!!countdown && (
              <button onClick={() => count(0)}>
                Cancel auto-send ({countdown})
              </button>
            )}
            {options && (
              <label>
                <input
                  type="checkbox"
                  checked={handsFree}
                  onChange={(e) => auto(e.target.checked)}
                />{" "}
                Auto-send clear greetings and task requests
              </label>
            )}
            {voiceMode && !countdown && (
              <p>
                {locale === "hi"
                  ? "Transcript check karke send karein."
                  : "Review the transcript before sending."}
              </p>
            )}
            {stage && <p role="status">{stage}</p>}
            {voice.error && <p role="alert">{voice.error}</p>}
            {["starting", "processing", "recording"].includes(voice.status) && (
              <div>
                {voice.status} {voice.seconds}s <meter value={voice.level} />{" "}
                <button onClick={voice.cancel}>Cancel</button>
              </div>
            )}
            {(voiceMode || recording || options) && (
              <label>
                <input
                  type="checkbox"
                  checked={audible}
                  onChange={(e) => sound(e.target.checked)}
                />{" "}
                Speak replies ·{" "}
                <select
                  aria-label="Speech language"
                  value={voice.hint}
                  onChange={(e) => voice.select(e.target.value)}
                >
                  <option value="auto">Auto language</option>
                  <option value="hi">Hindi</option>
                  <option value="en">English</option>
                </select>
              </label>
            )}
            {voice.playing && (
              <div>
                <button onClick={voice.pause}>Pause / resume</button>{" "}
                <button onClick={voice.quiet}>Stop audio</button>
              </div>
            )}
            {options && (
              <div className="panel flex flex-wrap gap-2">
                <button onClick={() => ref.current?.click()}>
                  Upload PDF or image
                </button>
                <select value={picked} onChange={(e) => pick(e.target.value)}>
                  <option value="">From vault</option>
                  {docs.map((x) => (
                    <option key={x.id} value={x.id}>
                      {x.name}
                    </option>
                  ))}
                </select>
                <label>
                  <input
                    type="checkbox"
                    checked={vault}
                    onChange={(e) => save(e.target.checked)}
                  />{" "}
                  Save uploads to vault
                </label>
              </div>
            )}
            {files.map((f, i) => (
              <AttachmentPreview
                key={i}
                file={f}
                remove={() => attach(files.filter((x) => x !== f))}
              />
            ))}
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void submit();
            }}
            className="rounded-[2rem] border border-edge bg-canvas p-2 transition-colors focus-within:border-accent focus-within:ring-2 focus-within:ring-accent"
          >
            <div className="flex min-h-12 items-center gap-1.5 px-1">
              <input
                type="file"
                accept="application/pdf,image/jpeg,image/png"
                multiple
                hidden
                ref={ref}
                onChange={(e) => {
                  attach(Array.from(e.target.files || []).slice(0, 3));
                  e.target.value = "";
                }}
              />
              <button
                type="button"
                aria-label={t("prompt.attachDocument")}
                className="w-8 text-xl"
                onClick={() => {
                  menu(!options);
                  void api<Doc[]>("evidence")
                    .then(list)
                    .catch((e) => report(e.message));
                }}
              >
                +
              </button>
              <textarea
                rows={Math.min(4, text.split("\n").length)}
                value={text}
                aria-label={t("prompt.label")}
                placeholder={t("prompt.placeholder")}
                onChange={(e) => {
                  count(0);
                  edit(e.target.value);
                }}
                onKeyDown={(e) => {
                  if (
                    e.key === "Enter" &&
                    !e.shiftKey &&
                    !e.nativeEvent.isComposing
                  ) {
                    e.preventDefault();
                    if (!e.repeat) void submit();
                  }
                }}
                className="min-h-10 min-w-0 flex-1 resize-none bg-transparent px-2 py-2.5 text-sm text-ink outline-none placeholder:text-ink-muted sm:text-base"
              />
              <button
                type="button"
                aria-pressed={think}
                onClick={() => review(!think)}
                className={
                  "rounded-full border border-edge px-3 py-1.5 text-xs " +
                  (think ? "bg-accent text-on-accent" : "")
                }
              >
                {t("prompt.thinkMode")}
              </button>
              {busy ? (
                <button type="button" onClick={stop}>
                  Stop
                </button>
              ) : (
                <>
                  <button
                    type="button"
                    aria-label={recording ? "Stop recording" : "Record voice"}
                    onClick={voice.toggle}
                    className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-edge-strong text-ink"
                  >
                    <svg
                      viewBox="0 0 24 24"
                      width="20"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1.8"
                      strokeLinecap="round"
                    >
                      <path d="M8 14v-4M12 17V7M16 14v-4" />
                    </svg>
                  </button>
                  {!!(text.trim() || files.length || picked) && (
                    <button
                      type="submit"
                      disabled={[
                        "starting",
                        "recording",
                        "processing",
                      ].includes(voice.status)}
                      aria-label={t("prompt.submit")}
                      className="h-9 w-9 shrink-0 rounded-full bg-accent text-on-accent"
                    >
                      ↑
                    </button>
                  )}
                </>
              )}
            </div>
          </form>
        </div>
      </section>
    </div>
  );
}
