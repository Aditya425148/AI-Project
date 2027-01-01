"use client";
import Link from "next/link";
import { useState, useEffect, type ReactNode } from "react";
import {
  api,
  upload,
  Confirm,
  Sources,
  Schedule,
  useLive,
  editThread,
  removeThread,
  type Doc,
  type Check,
  type Facts,
} from "@/lib/live";
import { useTranslations } from "next-intl";
import { useLocaleSwitcher } from "./providers/LocaleProvider";
function useData<T>(path: string) {
  const { report, session } = useLive();
  const [data, set] = useState<T>();
  const [rev, reload] = useState(0);
  useEffect(() => {
    let live = true;
    api<T>(path)
      .then((d) => {
        if (live) set(d);
      })
      .catch((e) => report(e.message));
    return () => {
      live = false;
    };
  }, [path, rev, session, report]);
  return [data, () => reload((n) => n + 1)] as const;
}
function Page({ title, children }: { title: string; children: ReactNode }) {
  const { session } = useLive();
  return (
    <section className="live mx-auto max-w-5xl space-y-5">
      <header className="border-b border-edge pb-4">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        <p className="mt-1 text-ink-secondary">
          {session.businesses.find((x) => x.id === session.business)?.label} · v
          {session.snapshot.version}
        </p>
        <nav className="mt-3 flex flex-wrap gap-4 text-xs text-accent-ink">
          {["Compliance", "Activity", "History", "Profile"].map((x) => (
            <a key={x} href={"/" + x.toLowerCase()}>
              {x}
            </a>
          ))}
        </nav>
      </header>
      {children}
    </section>
  );
}
function FactsList({ data }: { data: Facts }) {
  return (
    <dl className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
      {Object.entries(data).map(([k, v]) => (
        <div className="rounded-lg bg-canvas-muted px-3 py-2" key={k}>
          <dt className="text-xs text-ink-secondary capitalize">
            {k.replaceAll("_", " ")}
          </dt>
          <dd>{v}</dd>
        </div>
      ))}
    </dl>
  );
}
function Editor({ twin = false }: { twin?: boolean }) {
  const { session, act } = useLive();
  const [changes, edit] = useState<Facts>({}),
    [field, choose] = useState("name"),
    [version, base] = useState(session.snapshot.version);
  return (
    <div className="panel space-y-3">
      <h2>{twin ? "Scenario builder" : "Update your passport"}</h2>
      {twin && (
        <label>
          Baseline{" "}
          <select value={version} onChange={(e) => base(+e.target.value)}>
            {[0, ...session.versions.map((x) => x.version)].map((v) => (
              <option key={v} value={v}>
                Version {v}
              </option>
            ))}
          </select>
        </label>
      )}
      <form
        className="flex flex-wrap gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          edit({
            ...changes,
            [field]: String(new FormData(e.currentTarget).get("value")),
          });
        }}
      >
        <select value={field} onChange={(e) => choose(e.target.value)}>
          {session.fields.map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
        <input
          required
          key={field}
          defaultValue={session.snapshot.facts[field]}
          name="value"
          placeholder="Value · amounts in INR"
        />
        <button>Add change</button>
      </form>
      {Object.keys(changes).length > 0 &&
        (twin ? (
          <>
            <FactsList data={changes} />
            <button
              className="solid"
              onClick={async () => {
                if (await act("scenarios", { version, changes })) edit({});
              }}
            >
              Save & compare
            </button>
          </>
        ) : (
          <Confirm
            key={JSON.stringify(changes)}
            proposal={{ id: "", changes, version }}
          />
        ))}
    </div>
  );
}
function Switcher() {
  const { session, report } = useLive();
  async function change(path: string, body: object) {
    try {
      await api(path, body);
      location.reload();
    } catch (e) {
      report((e as Error).message);
    }
  }
  return (
    <div className="flex flex-wrap gap-2">
      <select
        value={session.business}
        onChange={(e) => change("businesses/" + e.target.value + "/select", {})}
      >
        {session.businesses.map((x) => (
          <option key={x.id} value={x.id}>
            {x.label}
          </option>
        ))}
      </select>
      <button
        onClick={() => {
          const label = prompt("Name for this workspace")?.trim();
          if (label) void change("businesses", { label: label.slice(0, 90) });
        }}
      >
        + New business
      </button>
    </div>
  );
}
export function Business() {
  const { session: s } = useLive();
  const t = useTranslations("myBusiness");
  return (
    <Page title={t("pageTitle")}>
      <Switcher />
      <div className="panel">
        <h2>Regulatory DNA · Universal Business Passport</h2>
        {s.snapshot.version ? (
          <FactsList data={s.snapshot.facts} />
        ) : (
          <Link className="chip" href="/">
            Describe your business in chat
          </Link>
        )}
      </div>
      {s.proposals.map((p) => (
        <Confirm key={p.id} proposal={p} />
      ))}
      <Editor key={s.snapshot.version} />
      <div className="panel space-y-3">
        <h2>Version history</h2>
        {s.versions.map((v) => (
          <details key={v.version}>
            <summary>Version {v.version}</summary>
            <FactsList data={v.facts} />
            <pre>{JSON.stringify(v.refs, null, 2)}</pre>
          </details>
        ))}
      </div>
      <a className="chip" href="/documents">
        Review evidence & permissions
      </a>
    </Page>
  );
}
type Scenario = {
  id: string;
  version: number;
  changes: Facts;
  baseline: Facts;
  scenario: Facts;
  before: Check[];
  after: Check[];
  new: string[];
  removed: string[];
  changed: string[];
  unresolved: string[];
  evidence: { name: string }[];
};
export function Twin() {
  const [items] = useData<Scenario[]>("scenarios");
  const { session, act } = useLive();
  return (
    <Page title="Regulatory Digital Twin">
      <Editor key={session.snapshot.version} twin />
      <div className="grid items-start gap-4 lg:grid-cols-2">
        {items?.map((x) => (
          <div key={x.id} className="panel space-y-3">
            <h2>Scenario · baseline v{x.version}</h2>
            <FactsList data={x.changes} />
            <details>
              <summary>Original profile</summary>
              <FactsList data={x.baseline} />
            </details>
            {(["new", "removed", "changed", "unresolved"] as const).map((k) => (
              <p key={k}>
                {k} · {x[k].join(", ") || "—"}
              </p>
            ))}
            <p>
              Reusable at comparison ·{" "}
              {x.evidence.map((d) => d.name).join(", ") || "—"}
            </p>
            {x.after.map((c) => (
              <details key={c.agent}>
                <summary>
                  {c.agent} · {c.status}
                </summary>
                <p>{x.before.find((b) => b.agent === c.agent)?.message}</p>
                <p>→ {c.message}</p>
                <Sources checks={[c]} />
              </details>
            ))}
            {x.version === session.snapshot.version && (
              <details>
                <summary>Review for adoption</summary>
                <Confirm
                  reason="adoption"
                  proposal={{ id: "", version: x.version, changes: x.changes }}
                />
              </details>
            )}
            <button
              onClick={() => act("scenarios/" + x.id, undefined, "DELETE")}
            >
              Discard
            </button>
          </div>
        ))}
      </div>
    </Page>
  );
}
function DocumentCard({ doc: x, refresh }: { doc: Doc; refresh: () => void }) {
  const { session, act, report } = useLive();
  const [reason, set] = useState("correction");
  const address = session.snapshot.facts.address;
  const detected = x.values.find((v) => v.field === "address")?.value;
  return (
    <div className="panel space-y-3">
      <h2>
        {x.name} · {x.kind}
      </h2>
      <a
        className="chip"
        href={"/api/evidence/" + x.id + "?revision=" + x.revision}
        target="_blank"
        rel="noreferrer"
      >
        Preview
      </a>
      <p>
        Consistency check · {x.scope} · rev {x.revision}
      </p>
      {!!x.unreadable.length && (
        <p>Unreadable pages {x.unreadable.join(", ")}</p>
      )}
      {x.values.map((v, i) => (
        <p key={i}>
          {v.field} · {v.value} · p. {v.page} · {Math.round(v.confidence * 100)}
          %
        </p>
      ))}
      {detected && address !== detected && (
        <div>
          <p>
            Passport · {address || "unknown"} → evidence · {detected}
          </p>
          <select value={reason} onChange={(e) => set(e.target.value)}>
            <option>correction</option>
            <option>move</option>
            <option>extra</option>
          </select>
          <Confirm
            key={reason}
            reason={reason}
            evidence={x.id}
            proposal={{
              id: "",
              version: session.snapshot.version,
              changes: {
                ...(x.kind === "rent" && reason !== "extra"
                  ? { occupancy: "rented" }
                  : {}),
                [reason === "extra" ? "additional_address" : "address"]:
                  detected,
              },
            }}
          />
        </div>
      )}
      <form
        className="space-y-2"
        onSubmit={async (e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          if (
            await act(
              "evidence/" + x.id,
              {
                name: f.get("name"),
                scope: f.has("allow") ? "premises" : "vault",
                expires: f.get("expires") || null,
              },
              "PATCH",
            )
          )
            refresh();
        }}
      >
        <input name="name" required defaultValue={x.name} />
        <label className="block">
          Delete after{" "}
          <input type="date" name="expires" defaultValue={x.expires} />
        </label>
        <label className="block">
          <input
            name="allow"
            type="checkbox"
            defaultChecked={x.scope === "premises"}
          />{" "}
          Allow reuse for premises checks at {address || "a confirmed address"}
        </label>
        <button>Save permissions</button>
      </form>
      <label>
        Replace{" "}
        <input
          type="file"
          accept="image/png,image/jpeg,application/pdf"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f)
              upload(f, true, undefined, x.id)
                .then(refresh)
                .catch((e) => report(e.message));
          }}
        />
      </label>
      <button
        onClick={() => {
          if (confirm("Delete this evidence?"))
            void act("evidence/" + x.id, undefined, "DELETE");
        }}
      >
        Delete
      </button>
    </div>
  );
}
export function Documents() {
  const [items, reload] = useData<Doc[]>("evidence");
  const { report } = useLive();
  const [busy, set] = useState(false);
  return (
    <Page title="Documents">
      <div className="panel border-dashed">
        <h2>Private vault</h2>
        <p>
          PDF, JPEG or PNG · up to 8 MB and 10 pages. Future reuse requires
          permission.
        </p>
        <input
          disabled={busy}
          type="file"
          accept="image/png,image/jpeg,application/pdf"
          onChange={async (e) => {
            const f = e.target.files?.[0];
            if (!f) return;
            set(true);
            e.target.value = "";
            try {
              const r = await upload(f, true);
              if ("duplicate" in r) report("Already in your vault");
              reload();
            } catch (e) {
              report((e as Error).message);
            } finally {
              set(false);
            }
          }}
        />
        {busy && " Reading pages…"}
      </div>
      <div className="grid items-start gap-4 lg:grid-cols-2">
        {items?.map((x) => (
          <DocumentCard key={x.id + x.revision} doc={x} refresh={reload} />
        ))}
      </div>
    </Page>
  );
}
type Pack = {
  plan: { items: Check[] };
  audit: { status: string; blockers: string[]; passed: string[] };
  evidence: {
    reused: { name: string; pages: number[] }[];
    blocked: { id: string; reasons: string[] }[];
    conflicts: { field: string; old: string; new: string }[];
  };
  draft: {
    revision: number;
    fields: Facts;
    missing: string[];
    version: number;
    provenance: Facts;
  };
};
export function Compliance() {
  const [pack, reload] = useData<Pack>("journeys/current/readiness");
  const { act } = useLive();
  const draft = pack?.draft;
  return (
    <Page title="Compliance & readiness">
      {pack && draft && (
        <>
          <div className="panel">
            <h2>Independent audit · {pack.audit.status}</h2>
            {pack.audit.blockers.map((x) => (
              <p key={x}>• {x}</p>
            ))}
            <p>Passed · {pack.audit.passed.join(", ") || "—"}</p>
            <button onClick={() => act("journeys/evaluate", {})}>
              Re-evaluate
            </button>
          </div>
          <div className="panel space-y-4">
            <h2>Action plan</h2>
            {pack.plan.items.map((c, i) => (
              <div key={c.agent}>
                <strong>
                  {i + 1}. {c.agent} · {c.kind} · {c.status}
                </strong>
                <p>{c.message}</p>
                <small>{c.missing.join(", ")}</small>
                <Sources checks={[c]} />
              </div>
            ))}
          </div>
          <form
            className="panel space-y-3"
            onSubmit={async (e) => {
              e.preventDefault();
              const fields = Object.fromEntries(
                [...new FormData(e.currentTarget)].filter(([, v]) => v),
              );
              if (
                await act("drafts", {
                  version: draft.version,
                  revision: draft.revision,
                  fields,
                })
              )
                reload();
            }}
          >
            <h2>Mock premises draft · no submission</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              {["name", "address", "city", "activity", "premises"].map((k) => (
                <label key={k}>
                  {k} · {draft.provenance[k] || "missing"}
                  <input
                    name={k}
                    className="w-full"
                    defaultValue={draft.fields[k]}
                  />
                </label>
              ))}
            </div>
            <button className="solid">Save draft</button>{" "}
            <a className="chip" href="/api/journeys/current/pack?format=pdf">
              Download mock PDF
            </a>{" "}
            <a className="chip" href="/api/journeys/current/pack?format=json">
              JSON
            </a>
          </form>
          <details className="panel">
            <summary>Evidence index</summary>
            {pack.evidence.reused.map((x) => (
              <p key={x.name}>
                {x.name} / pages {x.pages.join(", ")}
              </p>
            ))}
            {pack.evidence.blocked.map((x) => (
              <p key={x.id}>Excluded / {x.reasons.join(", ")}</p>
            ))}
            {pack.evidence.conflicts.map((x, i) => (
              <p key={i}>
                {x.field} / {x.old} vs {x.new}
              </p>
            ))}
            <a className="chip" href="/documents">
              Manage permissions
            </a>
          </details>
          <Schedule label="Review pending checks" />
        </>
      )}
    </Page>
  );
}
type Registry = {
  agents: { id: string; layer: number; provider: string; tool: string }[];
  activity: {
    agent_id: string;
    execution_mode: string;
    task_status: string;
    stamp: number;
  }[];
  evaluations: unknown[];
  health: { providers: Record<string, string> };
};
export function Agents({
  activity = false,
  focus,
}: {
  activity?: boolean;
  focus?: string;
}) {
  const [data] = useData<Registry>("agents");
  const t = useTranslations("agents");
  const map: Record<string, string> = {
    "gst-agent": "GSTAgent",
    "food-safety-agent": "FSSAIAgent",
    "msme-agent": "MSMEUdyamAgent",
    "labour-agent": "LabourAgent",
    "environment-agent": "EnvironmentAgent",
    "municipal-agent": "MunicipalAgent",
  };
  return (
    <Page title={activity ? "Activity & audit logs" : t("sectionTitle")}>
      {data && (
        <>
          {activity ? (
            <>
              <div className="panel">
                {data.activity.map((x, i) => (
                  <p key={i}>
                    {new Date(x.stamp * 1000).toLocaleString()} · {x.agent_id} ·{" "}
                    {x.task_status} · {x.execution_mode}
                  </p>
                ))}
              </div>
              <details className="panel">
                <summary>Dependency checks</summary>
                <pre>{JSON.stringify(data.evaluations, null, 2)}</pre>
              </details>
            </>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {data.agents
                .filter((x) => !focus || map[focus] === x.id)
                .map((x) => {
                  const last = data.activity.find((y) => y.agent_id === x.id);
                  return (
                    <article className="panel space-y-3" key={x.id}>
                      <small>
                        Layer {x.layer} · {x.provider} ·{" "}
                        {data.health.providers[x.provider]}
                      </small>
                      <h2>{x.id.replace(/([a-z])([A-Z])/g, "$1 $2")}</h2>
                      <p>{x.tool.replaceAll("_", " ")}</p>
                      <p>
                        {last
                          ? last.task_status + " · " + last.execution_mode
                          : "No runs yet"}
                      </p>
                      <a className="chip" href={"/?agent=" + x.id}>
                        Consult in chat →
                      </a>
                    </article>
                  );
                })}
            </div>
          )}
          <details className="panel">
            <summary>Local service status</summary>
            <pre>{JSON.stringify(data.health, null, 2)}</pre>
          </details>
        </>
      )}
    </Page>
  );
}
export function History() {
  const { session } = useLive();
  const [q, search] = useState("");
  return (
    <Page title="Chat history">
      <input
        placeholder="Search"
        value={q}
        onChange={(e) => search(e.target.value)}
      />
      {session.conversations
        .filter((c) => c.title.toLowerCase().includes(q.toLowerCase()))
        .map((c) => (
          <div className="panel flex flex-wrap items-center gap-2" key={c.id}>
            <a
              className="mr-auto font-semibold"
              href={"/?conversation=" + c.id}
            >
              {c.title}
            </a>
            <button onClick={() => editThread(c, { pinned: !c.pinned })}>
              {c.pinned ? "Unpin" : "Pin"}
            </button>
            <button
              onClick={() => {
                const title = prompt("Title", c.title);
                if (title) void editThread(c, { title });
              }}
            >
              Rename
            </button>
            <button onClick={() => editThread(c, { archived: !c.archived })}>
              {c.archived ? "Restore" : "Archive"}
            </button>
            <button
              onClick={() => {
                if (confirm("Delete conversation?")) void removeThread(c.id);
              }}
            >
              Delete
            </button>
          </div>
        ))}
    </Page>
  );
}
export function Profile() {
  const { session, act } = useLive();
  const { locale, setLocale } = useLocaleSwitcher();
  return (
    <Page title="Profile & settings">
      <Switcher />
      <form
        className="panel space-y-3"
        onSubmit={(e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          void act(
            "profile",
            { name: f.get("name"), remember: f.has("remember") },
            "PATCH",
          );
        }}
      >
        <h2>{session.login}</h2>
        <input
          name="name"
          maxLength={80}
          defaultValue={session.profile.name}
          placeholder="Display name"
        />
        <label className="block">
          <input
            type="checkbox"
            name="remember"
            defaultChecked={!!session.profile.name}
          />{" "}
          Save display name on this device
        </label>
        <button>Save</button>
      </form>
      <div className="panel">
        <h2>Interface language</h2>
        <button onClick={() => setLocale(locale === "en" ? "hi" : "en")}>
          {locale === "en" ? "Hindi" : "English"}
        </button>
      </div>
      <div id="section-security" className="panel">
        <h2>Local account</h2>
        <button
          onClick={async () => {
            await api("session", undefined, "DELETE");
            location.reload();
          }}
        >
          Sign out
        </button>
      </div>
    </Page>
  );
}
