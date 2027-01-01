"use client";

import { useEffect, useRef, useState } from "react";
import { api, Sources, useLive, type Check, type Facts } from "@/lib/live";

type Side = {
  version: number;
  assumptions: Facts;
  primary: Facts | null;
  gaps: string[];
  evidence: { id: string; name: string; pages: number[] }[];
  blocked: { id: string; reasons: string[] }[];
  draft: Facts;
  audit: {status:string; blockers:string[]};
};
type Comparison = {
  left: Side;
  right: Side;
  baseline: Facts;
  scenario: Facts;
  before: Check[];
  after: Check[];
  new: string[];
  removed: string[];
  changed: string[];
  unresolved: string[];
  warnings: string[];
  dependencies: { cycle: string[]; unmapped: string[]; affected: string[] };
};
type Saved = { id: string; version: number; changes: Facts; stamp: number };
type Preview = Comparison & Saved & { preview: string };
type Ref = string | number;
const modes = ["Turnover", "Second outlet", "Production capacity", "Employees", "Custom"];
const titles: Record<string, string> = {
  FSSAIAgent: "Food safety", MunicipalAgent: "Municipal licence",
  GSTAgent: "GST", LabourAgent: "Employees · EPF", MSMEUdyamAgent: "MSME · Udyam",
  StartupIndiaAgent: "Startup India", DGFTAgent: "International trade",
  EnvironmentAgent: "Pollution control",
};
const label = (key: string) => titles[key] ?? key.replaceAll("_", " ");
const display = (key: string, v?: string | number) =>
  v === undefined ? "—" : typeof v === "number" && ["turnover", "investment", "forecast", "income", "profit"].includes(key)
    ? "₹" + v.toLocaleString("en-IN") : String(v);
const describe = (f: Facts) => Object.entries(f).map(([k,v]) =>
  label(k) + " · " + display(k,v)).join(" / ");
const errorText = (e: unknown) => String(e instanceof Error ? e.message : e).replaceAll("_", " ");

function FactTable({ a, b }: { a: Facts; b: Facts }) {
  const keys = Array.from(new Set([...Object.keys(a), ...Object.keys(b)]));
  const changed = keys.filter(k => a[k] !== b[k]);
  return (
    <div>
      {!changed.length && <p>No field differences.</p>}
      {keys.sort((x,y) => Number(changed.includes(y)) - Number(changed.includes(x))).map(k => (
        <div key={k} className={"grid grid-cols-[1fr_1fr_1fr] gap-2 border-b border-edge px-2 py-2 " +
          (changed.includes(k) ? "bg-[var(--accent-soft)] font-medium" : "")}>
          <span className="capitalize">{label(k)}</span>
          <span>{display(k,a[k])}</span><span>{display(k,b[k])}</span>
        </div>
      ))}
    </div>
  );
}

function Evidence({ side }: { side: Side }) {
  return (
    <div className="rounded-xl bg-canvas-muted p-3">
      <strong>Reusable evidence</strong>
      {!side.evidence.length && <p>None verified for this address</p>}
      {side.evidence.map(file => (
        <p key={file.id}>{file.name} · p. {file.pages.join(", ")}</p>
      ))}
      {side.blocked.length > 0 && <p>{side.blocked.length} excluded · {Array.from(new Set(side.blocked.flatMap(x => x.reasons))).join(", ")}</p>}
      <p className="mt-3 font-medium">Still needed</p>
      <p>{side.gaps.map(label).join(", ") || "No draft or address gaps"}</p>
      <details className="mt-3">
        <summary>Simulated audit · {side.audit.status}</summary>
        <ul className="list-disc pl-4">{side.audit.blockers.map(x => <li key={x}>{x}</li>)}</ul>
      </details>
    </div>
  );
}

function Requirement({ check }: { check?: Check }) {
  if (!check) return <span>Outside this comparison</span>;
  return (
    <div className="space-y-1">
      <strong className="capitalize">{check.status}</strong> · {check.kind}
      <p>{check.message}</p>
      {!!check.missing.length && <p>Missing · {check.missing.map(label).join(", ")}</p>}
      <small>{check.source?.version ?? "Source unavailable"}</small>
    </div>
  );
}

function Results({ data: d, names }: { data: Comparison; names: string[] }) {
  const keys = Array.from(new Set([...d.before, ...d.after].map(c => c.agent)));
  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2">
        {[d.left, d.right].map((side, i) => (
          <div key={i} className="rounded-xl border border-edge p-4">
            <small>{i ? "B" : "A"} · {names[i]}</small>
            <p className="mt-1 text-base font-semibold">{Object.keys(side.assumptions).length ? "Assumptions" : "Confirmed snapshot"} · v{side.version}</p>
            <p>{describe(side.assumptions) || describe(i ? d.scenario : d.baseline) || "Empty profile"}</p>
            {side.primary && <p className="mt-2">Original outlet retained · {side.primary.city || "city unknown"} {side.primary.address}</p>}
          </div>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {(["new","changed","removed","unresolved"] as const).map(k =>
          <div className="rounded-xl bg-canvas-muted p-3" key={k}>
            <div className="text-xl font-semibold">{d[k].length}</div>
            <span className="capitalize">{k}</span>
            <p className="text-xs">{d[k].map(label).join(", ")}</p>
          </div>)}
      </div>
      {d.warnings.map(w => <p key={w} className="rounded-lg border border-edge p-3">{w}</p>)}
      <div className="grid grid-cols-3 border-b border-edge px-2 pb-2 font-semibold"><span>Business facts</span><span>A · Before</span><span>B · After</span></div>
      <FactTable a={d.baseline} b={d.scenario} />
      <h2>Requirements</h2>
      {!keys.length && <p>Add the business activity to identify relevant checks.</p>}
      {keys.map(k => {
        const a = d.before.find(x => x.agent === k), b = d.after.find(x => x.agent === k);
        const change = !a ? "New" : !b ? "Removed" : d.changed.includes(k) ? "Changed" : "Unchanged";
        return <div key={k} className="space-y-2 border-b border-edge pb-3">
          <h3 className="font-semibold">{label(k)} · {change}</h3>
          <div className="grid grid-cols-2 gap-4"><Requirement check={a} /><Requirement check={b} /></div>
          <details><summary>Rule trace and official references</summary><Sources checks={b ? [b] : a ? [a] : []} /></details>
        </div>;
      })}
      <h2>Evidence and missing details</h2>
      <div className="grid grid-cols-2 gap-3"><Evidence side={d.left} /><Evidence side={d.right} /></div>
      <div className="grid grid-cols-3 px-2 font-semibold"><span>Draft fields</span><span>A</span><span>B</span></div>
      <FactTable a={d.left.draft} b={d.right.draft} />
      <details>
        <summary>Dependency review</summary>
        <p>{d.dependencies.affected.map(label).join(" → ") || "No dependent fields changed"}</p>
        {!!d.dependencies.unmapped.length && <p>Unmapped · {d.dependencies.unmapped.join(", ")}</p>}
        {!!d.dependencies.cycle.length && <p>Cycle · {d.dependencies.cycle.join(" → ")}</p>}
      </details>
    </div>
  );
}

export default function TwinWorkspace() {
  const { session, refresh } = useLive();
  const [items, setItems] = useState<Saved[]>([]);
  const [version, setVersion] = useState(session.snapshot.version);
  const [mode, setMode] = useState(modes[0]);
  const [custom, setCustom] = useState<Facts>({});
  const [pair, setPair] = useState<[Ref, Ref]>([Math.max(0,version-1), version]);
  const [result, show] = useState<{data: Comparison; names: string[]; adopt?: Saved; token?: string}>();
  const [busy, setBusy] = useState(false);
  const [message, notify] = useState("");
  const [discard, askDiscard] = useState("");
  const output = useRef<HTMLElement>(null);
  const versions = [...session.versions, {version:0, facts:{} as Facts}];
  const base = versions.find(v => v.version === version)?.facts ?? {};
  const choices = [
    ...versions.map(v => ({id: v.version as Ref, name: "Profile v" + v.version})),
    ...items.map((x,i) => ({id:x.id as Ref, name: "S" + (items.length-i) + " · " + describe(x.changes)})),
  ];
  useEffect(() => {
    const ctrl = new AbortController();
    api<Saved[]>("scenarios",undefined,"GET",ctrl.signal).then(setItems).catch(e => {
      if (!ctrl.signal.aborted) notify(errorText(e));
    });
    return () => ctrl.abort();
  }, [session]);
  useEffect(() => {
    const id = new URLSearchParams(location.hash.slice(1)).get("scenario");
    if (!id || !/^[a-f0-9]{32}$/.test(id)) return;
    const ctrl = new AbortController();
    api<Comparison & Saved>("scenarios/"+id+"/compare", undefined, "GET", ctrl.signal).then(data => {
      setPair([data.version, id]);
      show({data, names:["Profile v"+data.version,"Simulation"], adopt:data});
    }).catch(() => {
      if (!ctrl.signal.aborted) notify("This scenario is no longer available for the active business.");
    });
    return () => ctrl.abort();
  }, []);
  useEffect(() => {
    if (result) output.current?.scrollIntoView({block:"start"});
  }, [result]);
  async function run(task: () => Promise<void>) {
    setBusy(true);
    notify("");
    try { await task(); } catch (e) { notify(errorText(e)); } finally { setBusy(false); }
  }
  const baselineName = (v: number) => "Profile v" + v;
  async function open(x: Saved, preview = false) {
    const data = await api<Preview>("scenarios/" + x.id + (preview ? "/preview" : "/compare"));
    show({data, names:[baselineName(data.left.version), "Simulation"], adopt:x, token:data.preview});
  }
  return <>
    <div className="panel space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2>Scenario builder</h2>
        <label>Start from{" "}
          <select value={version} onChange={e => {setVersion(+e.target.value); setCustom({});}}>
            {versions.map(v => <option key={v.version} value={v.version}>v{v.version}{v.version === session.snapshot.version ? " · current" : ""}</option>)}
          </select>
        </label>
      </div>
      <p>Test assumptions without updating your profile. Both sides use the same current rule catalogue and authorised evidence.</p>
      <div className="rounded-xl bg-canvas-muted p-3">{describe(base) || "Empty baseline. Add confirmed details in My Business for a more useful comparison."}</div>
      {session.outlets?.filter(x=>x.version<=version).map(x=>
        <p key={x.id}>Confirmed outlet · v{x.version} · {describe(x.facts)}</p>)}
      <div className="flex flex-wrap gap-2">{modes.map(m =>
        <button key={m} aria-pressed={mode===m} onClick={() => setMode(m)}>{m}</button>)}</div>
      <form key={version+mode} className="space-y-3" onSubmit={e => {
        e.preventDefault();
        const fields = new FormData(e.currentTarget);
        const changes = mode==="Custom" ? custom : Object.fromEntries(Array.from(fields.entries()).filter(([,v])=>String(v).trim()));
        void run(async () => {
          const data = await api<Saved & Comparison>("scenarios",{version,changes});
          setItems(old=>[data,...old]);
          setPair([version,data.id]);
          show({data, names:[baselineName(version),"Simulation"], adopt:data});
        });
      }}>
        {mode==="Turnover" && <>
          <p>Compare annual sales within {base.period || "the same financial year"}. Amounts are in INR.</p>
          {!base.period && <p>Confirm the reporting year in My Business first to assess turnover rules.</p>}
          <label>Assumed annual turnover <input required type="number" min="0" name="turnover" placeholder="5000000" /></label>
        </>}
        {mode==="Second outlet" && <>
          <p>Keep {base.city || "the existing site"} and assess another address. Its premises proof is checked separately.</p>
          <div className="flex flex-wrap gap-3">
            <label>New city <input name="additional_city" required placeholder="Noida" /></label>
            <label>State <input name="additional_state" placeholder="Uttar Pradesh" /></label>
            <label>New address <input name="additional_address" placeholder="If known" /></label>
          </div>
        </>}
        {mode==="Production capacity" && <div className="flex flex-wrap gap-3">
          <label>Proposed quantity <input required type="number" min="1" name="capacity" placeholder="100" /></label>
          <label>Unit and interval <input required name="capacity_unit" placeholder="kg/day" /></label>
        </div>}
        {mode==="Employees" && <label>Assumed headcount <input name="employees" type="number" required min="0" placeholder="12" /></label>}
        {mode==="Custom" && <>
          <p>Enter one or more proposed values. Leave unchanged fields blank.</p>
          <div className="grid max-h-72 gap-3 overflow-y-auto sm:grid-cols-3">
            {session.fields.map(k => <label className="capitalize" key={k}>{label(k)}
              <input className="w-full" value={custom[k] ?? ""} placeholder={String(base[k] ?? "")} onChange={e=>{
                const next = {...custom};
                if (e.target.value.trim()) next[k]=e.target.value; else delete next[k];
                setCustom(next);
              }} />
            </label>)}
          </div>
          <p>{describe(custom)}</p>
        </>}
        <div><button className="solid" disabled={busy || (mode==="Custom" && !Object.keys(custom).length)}>Save &amp; compare</button></div>
      </form>
    </div>
    <div className="panel space-y-3">
      <h2>Time Machine</h2>
      <p>Compare any two versions or simulations. The live profile stays at v{session.snapshot.version}.</p>
      <div className="grid items-end gap-3 sm:grid-cols-[1fr_1fr_auto]">
        {pair.map((ref,i) => <label key={i} className="min-w-0">{i ? "B · After" : "A · Before"}
          <select className="w-full" value={ref} onChange={e => {
            const next = choices.find(c => String(c.id)===e.target.value)!.id;
            setPair(i ? [pair[0],next] : [next,pair[1]]);
          }}>{choices.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select>
        </label>)}
        <button disabled={busy || pair[0]===pair[1]} onClick={()=>run(async()=>{
          const data = await api<Comparison>("scenarios/compare",{left:pair[0],right:pair[1]});
          show({data,names:pair.map(v=>choices.find(c=>c.id===v)!.name)});
        })}>Compare A &amp; B</button>
      </div>
      <h2>Saved simulations · {items.length}</h2>
      {items.map((x,i) => <div key={x.id} className="flex flex-wrap items-center justify-between gap-2 border-t border-edge pt-2">
        <div className="min-w-0"><strong>S{items.length-i} · v{x.version}</strong> {describe(x.changes)}</div>
        <div className="flex flex-wrap gap-2">
          <button disabled={busy} onClick={()=>run(()=>open(x))}>Inspect</button>
          <button disabled={busy} onClick={()=>run(()=>open(x,true))}>Review adoption</button>
          {discard!==x.id ? <button onClick={()=>askDiscard(x.id)}>Discard</button> : <>
            <button disabled={busy} onClick={()=>run(async()=>{
              await api("scenarios/"+x.id,undefined,"DELETE");
              setItems(old=>old.filter(s=>s.id!==x.id));
              show(undefined); askDiscard(""); setPair([version,session.snapshot.version]);
            })}>Confirm discard</button>
            <button onClick={()=>askDiscard("")}>Cancel</button>
          </>}
        </div>
      </div>)}
    </div>
    {message && <p className="panel sticky bottom-2 z-10" role="status">{message}</p>}
    {result && <section ref={output} className="panel scroll-mt-20 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2>{result.token ? "Adoption preview · latest confirmed version" : "Scenario comparison"}</h2>
        <button onClick={()=>{show(undefined);setVersion(session.snapshot.version);setCustom({});}}>Return to live v{session.snapshot.version}</button>
      </div>
      <Results data={result.data} names={result.names} />
      {result.adopt && (result.token ? <>
        {result.adopt.version !== result.data.left.version && (
          <p>Originally simulated on v{result.adopt.version}. This preview uses v{result.data.left.version}. Review differences before confirming.</p>
        )}
        <p>Only these changes will be confirmed. No application will be submitted.</p>
        <strong>{describe(result.adopt.changes)}</strong>
        <div><button className="solid" disabled={busy || session.snapshot.version!==result.data.left.version} onClick={()=>run(async()=>{
          const current = await api<{version:number}>("businesses/"+session.business+"/confirm", {
            version:result.data.left.version, changes:result.adopt!.changes, key:crypto.randomUUID(),
            reason:"adoption", scenario_id:result.adopt!.id, preview:result.token,
          });
          await refresh(); setVersion(current.version); setCustom({}); show(undefined);
          notify("Confirmed as profile v"+current.version);
        })}>Confirm changes to live profile</button></div>
        <button disabled={busy} onClick={()=>run(()=>open(result.adopt!,true))}>Refresh preview</button>
      </> : <button className="solid" disabled={busy} onClick={()=>run(()=>open(result.adopt!,true))}>Review against latest profile</button>)}
    </section>}
  </>;
}
