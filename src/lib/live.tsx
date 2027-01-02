"use client";
import {
  createContext,
  useContext,
  useState,
  useEffect,
  useCallback,
  type ReactNode,
} from "react";
export type Facts = Record<string, string | number>;
export type Snapshot = {
  facts: Facts;
  version: number;
  refs: Record<string, { source: string; status: string; reason: string }>;
};
export type Proposal = { id: string; changes: Facts; version: number };
export type ConversationRecord = {
  id: string;
  title: string;
  stamp: number;
  pinned: boolean;
  archived: boolean;
};
export type Reminder = {
  id: string;
  label: string;
  due: number;
  state: string;
  lang: string;
};
type Session = {
  business: string;
  businesses: { id: string; label: string }[];
  fields: string[];
  snapshot: Snapshot;
  versions: Snapshot[];
  outlets?: { id: string; version: number; facts: Facts }[];
  login: string;
  profile: { name?: string };
  proposals: Proposal[];
  conversations: ConversationRecord[];
  reminders: Reminder[];
};
export type Check = {
  guide?: { title: string; url: string; steps: string[]; collapsed: boolean };
  agent: string;
  status: string;
  kind: string;
  message: string;
  missing: string[];
  source?: {
    url: string;
    authority: string;
    section: string;
    excerpt: string;
    version: string;
  };
};
export type Doc = {
  id: string;
  name: string;
  kind: string;
  scope: string;
  revision: number;
  expires: string;
  unreadable: number[];
  values: { field: string; value: string; page: number; confidence: number }[];
};
let business = "";
export async function api<T = unknown>(
  path: string,
  body?: unknown,
  method = body === undefined ? "GET" : "POST",
  signal?: AbortSignal,
): Promise<T> {
  const form = body instanceof FormData;
  const r = await fetch("/api/" + path, {
    method,
    headers: {
      "X-Samvay": "1",
      ...(business && path !== "session" ? { "X-Business": business } : {}),
      ...(form || body === undefined
        ? {}
        : { "Content-Type": "application/json" }),
    },
    body: form ? body : body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store",
    signal,
  });
  if (!r.ok) {
    const err = await r.json().catch(() => null);
    const detail = err?.detail;
    if (detail === "invalid_input" && Array.isArray(err?.errors) && err.errors.length) {
      const first = err.errors[0];
      throw Error(first.field ? `${first.field}: ${first.message}` : first.message || detail);
    }
    throw Error(detail || "service_unavailable");
  }
  if (path === "session" && method === "DELETE" && business && typeof window !== "undefined") {
    sessionStorage.removeItem("last-" + business);
  }
  return r.headers.get("content-type")?.includes("audio")
    ? ((await r.blob()) as T)
    : r.json();
}
const Context = createContext<{
  session: Session;
  refresh: () => Promise<void>;
  act: (path: string, body?: unknown, method?: string) => Promise<boolean>;
  report: (s: string) => void;
} | null>(null);
export function useLive() {
  return useContext(Context)!;
}
export function SessionGate({ children }: { children: ReactNode }) {
  const [session, set] = useState<Session | null>(null),
    [loading, load] = useState(true),
    [error, report] = useState("");
  const refresh = useCallback(async () => {
    const data = await api<Session | null>("bootstrap");
    if (!data) {
      business = "";
      set(null);
      return;
    }
    if (business && business !== data.business) {
      location.replace("/");
      return;
    }
    business = data.business;
    set(data);
  }, []);
  useEffect(() => {
    Promise.resolve()
      .then(refresh)
      .catch((e) => {
        if (e.message !== "forbidden")
          report("Start the local backend and reload.");
      })
      .finally(() => load(false));
  }, [refresh]);
  useEffect(() => {
    if (!session) return;
    const interval = setInterval(
      () => refresh().catch(() => location.reload()),
      30000,
    );
    return () => clearInterval(interval);
  }, [session, refresh]);
  async function act(path: string, body?: unknown, method = "POST") {
    try {
      report("");
      await api(path, body, method);
      await refresh();
      return true;
    } catch (e) {
      report((e as Error).message);
      return false;
    }
  }
  if (loading) return <div className="p-8">SAMVAY AI …</div>;
  if (!session)
    return (
      <main className="grid min-h-svh place-items-center px-5">
        <form
          className="live panel w-full max-w-sm space-y-4"
          onSubmit={async (e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            const login = String(f.get("login") ?? "").trim();
            const password = String(f.get("password") ?? "");
            try {
              await api("session", {
                login,
                password,
                register:
                  (e.nativeEvent as SubmitEvent).submitter?.id === "register",
              });
              report("");
              await refresh();
            } catch (e) {
              const msg = (e as Error).message;
              report(
                msg === "service_unavailable"
                  ? "Start the local backend and reload."
                  : msg,
              );
            }
          }}
        >
          <h1 className="text-2xl font-semibold">SAMVAY AI</h1>
          <p>Private local workspace</p>
          <input
            className="w-full"
            name="login"
            placeholder="Username"
            required
            minLength={3}
            maxLength={80}
            pattern="[a-zA-Z0-9_.@-]{3,80}"
            title="3-80 characters: letters, numbers, _, ., @, or -"
            autoComplete="username"
          />
          <input
            className="w-full"
            type="password"
            name="password"
            placeholder="Password · 10+ characters"
            minLength={10}
            maxLength={200}
            required
            autoComplete="current-password"
          />
          <div className="flex gap-2">
            <button>Sign in</button>
            <button id="register" className="solid">
              Create account
            </button>
          </div>
          <p role="alert">{error}</p>
        </form>
      </main>
    );
  return (
    <Context.Provider value={{ session, refresh, act, report }}>
      {children}
      {error && (
        <button
          role="alert"
          onClick={() => report("")}
          className="fixed top-20 left-1/2 z-50 -translate-x-1/2 rounded-lg bg-status-danger-bg p-3 text-status-danger-ink"
        >
          {error} ×
        </button>
      )}
    </Context.Provider>
  );
}
export function editThread(
  c: ConversationRecord,
  patch: Partial<ConversationRecord>,
) {
  const { title, pinned, archived } = { ...c, ...patch };
  return api(
    "conversations/" + c.id,
    { title, pinned: !!pinned, archived: !!archived },
    "PATCH",
  ).then(() => location.reload());
}
export function removeThread(id: string) {
  if (typeof window !== "undefined" && business) {
    if (sessionStorage.getItem("last-" + business) === id) {
      sessionStorage.removeItem("last-" + business);
    }
  }
  return api("conversations/" + id, undefined, "DELETE").then(() => {
    const token =
      typeof crypto !== "undefined" && "randomUUID" in crypto
        ? crypto.randomUUID()
        : String(Date.now());
    location.replace("/?new=" + encodeURIComponent(token));
  });
}
export async function upload(
  file: File,
  vault: boolean,
  signal?: AbortSignal,
  replace?: string,
) {
  const form = new FormData();
  form.append("file", file);
  return api<Doc>(
    "evidence?scope=" +
      (vault ? "vault" : "task") +
      (replace ? "&replace=" + replace : ""),
    form,
    "POST",
    signal,
  );
}
export function guideText(checks: Check[], links = true) {
  return checks.flatMap(({ guide }) => guide ? [
    guide.title, ...(links ? [guide.url] : []),
    ...guide.steps.map((step, i) => `${i + 1}. ${step}`),
  ] : []).join("\n");
}

export function Sources({ checks, hi = false }: { checks: Check[]; hi?: boolean }) {
  return (
    <div className="space-y-3">
      {checks.map(({ agent, guide }) => guide && (
        <details key={agent} open={!guide.collapsed}
          className="rounded-xl border border-current/20 px-4 py-3">
          <summary className="cursor-pointer font-semibold">
            {guide.title} · {guide.steps.length} steps
          </summary>
          <a href={guide.url} target="_blank" rel="noreferrer"
            className="mt-3 inline-block break-all font-medium underline underline-offset-4">
            {hi ? "Portal kholein" : "Open portal"} · {new URL(guide.url).hostname} ↗
          </a>
          <ol className="mt-3 list-decimal space-y-2 pl-5 leading-6 marker:font-semibold">
            {guide.steps.map((step, index) => <li key={index} className="pl-1">{step}</li>)}
          </ol>
        </details>
      ))}
      {checks.some(c => c.source) && <small>{hi ? "Sarkari references" : "Official references"}</small>}
    <div className="flex flex-wrap gap-1">
      {checks.map((c) =>
        c.source ? (
          <a
            className="chip"
            key={c.agent}
            href={c.source.url}
            target="_blank"
            rel="noreferrer"
            title={c.source.excerpt}
          >
            {c.source.authority} · {c.source.section} ↗
          </a>
        ) : (
          <span className="chip" key={c.agent}>
            {c.agent} · unresolved
          </span>
        ),
      )}
    </div>
    </div>
  );
}
export function Confirm({
  proposal,
  reason = "manual",
  evidence,
}: {
  proposal: Proposal;
  reason?: string;
  evidence?: string;
}) {
  const { session, act } = useLive();
  const [key] = useState(() => crypto.randomUUID());
  const [done, finish] = useState(false);
  if (done || session.snapshot.version !== proposal.version)
    return (
      <small>
        Version {session.snapshot.version} · review current profile in My
        Business.
      </small>
    );
  return (
    <form
      className="live panel space-y-3"
      onSubmit={async (e) => {
        e.preventDefault();
        const changes = Object.fromEntries(new FormData(e.currentTarget));
        if (
          await act("businesses/" + session.business + "/confirm", {
            changes,
            version: proposal.version,
            key,
            proposal: proposal.id || null,
            evidence,
            reason,
          })
        )
          finish(true);
      }}
    >
      <strong>
        Review changes · v{proposal.version} → v{proposal.version + 1}
      </strong>
      <div className="grid gap-2 sm:grid-cols-2">
        {Object.entries(proposal.changes).map(([k, v]) => (
          <label key={k}>
            {k.replaceAll("_", " ")}
            <input className="w-full" required name={k} defaultValue={v} />
          </label>
        ))}
      </div>
      <button className="solid">Confirm</button>{" "}
      <button
        type="button"
        onClick={async () => {
          if (
            !proposal.id ||
            (await act("proposals/" + proposal.id, undefined, "DELETE"))
          )
            finish(true);
        }}
      >
        Reject
      </button>
    </form>
  );
}
export function Schedule({
  label = "",
  date = "",
  lang = "en",
}: {
  label?: string;
  date?: string;
  lang?: string;
}) {
  const { act } = useLive();
  const [saved, set] = useState(false);
  return (
    <form
      className="live flex flex-wrap gap-2"
      onSubmit={async (e) => {
        e.preventDefault();
        const f = new FormData(e.currentTarget);
        const dueMs = Date.parse(String(f.get("due")));
        if (!Number.isFinite(dueMs)) return;
        set(
          await act("reminders", {
            label: String(f.get("label") ?? "").trim(),
            due: Math.floor(dueMs / 1000),
            lang,
          }),
        );
      }}
    >
      <input
        required
        name="label"
        defaultValue={label}
        placeholder="Reminder"
      />
      <input
        required
        type="datetime-local"
        name="due"
        defaultValue={date ? date + "T09:00" : ""}
      />
      <button>{saved ? "Scheduled ✓" : "Enable reminder"}</button>
    </form>
  );
}
export function Bell() {
  const { session, act } = useLive();
  const [open, set] = useState(false);
  const count = session.reminders.filter((x) => x.state === "unread").length;
  return (
    <div className="relative">
      <button
        className="relative grid h-9 w-9 place-items-center rounded-full hover:bg-card"
        aria-label="Notifications"
        onClick={() => set(!open)}
      >
        <svg
          width="19"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
        >
          <path d="M5 10a7 7 0 0 1 14 0v4l2 4H3l2-4zM10 21h4" />
        </svg>
        {count > 0 && (
          <sup className="absolute top-0 right-0 rounded-full bg-accent p-1 text-on-accent">
            {count}
          </sup>
        )}
      </button>
      {open && (
        <div className="live panel fixed top-16 right-3 z-50 max-h-[75svh] w-96 max-w-[94vw] space-y-3 overflow-auto shadow-xl">
          <button className="float-right" onClick={() => set(false)}>
            ×
          </button>
          <h2>Reminders</h2>
          {session.reminders.map((x) => (
            <div key={x.id}>
              <p>
                {x.label} · {new Date(x.due * 1000).toLocaleString()} ·{" "}
                {x.state}
              </p>
              {["read", "snooze", "cancel", "reschedule"].map((a) => (
                <button
                  key={a}
                  onClick={() => {
                    const d =
                      a === "reschedule"
                        ? prompt("New date and time (YYYY-MM-DDTHH:mm)")
                        : "";
                    if (d === null) return;
                    if (a === "reschedule") {
                      const dueMs = Date.parse(d);
                      if (!Number.isFinite(dueMs)) return;
                      void act(
                        "reminders/" +
                          x.id +
                          "/reschedule?due=" +
                          Math.floor(dueMs / 1000),
                      );
                      return;
                    }
                    void act("reminders/" + x.id + "/" + a);
                  }}
                >
                  {a}
                </button>
              ))}
            </div>
          ))}
          <Schedule />
        </div>
      )}
    </div>
  );
}
