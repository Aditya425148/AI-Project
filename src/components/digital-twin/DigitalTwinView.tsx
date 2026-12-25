"use client";

import { useMemo, useState, type FormEvent } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import {
  setActiveBusinessProfile,
  useBusinessStore,
} from "@/lib/businessStore";
import {
  createDigitalTwinScenario,
  deleteDigitalTwinScenario,
  duplicateDigitalTwinScenario,
  renameDigitalTwinScenario,
  updateDigitalTwinScenario,
  useAllDigitalTwinScenarios,
} from "@/lib/digitalTwinStore";
import { getScenarioDisplay } from "@/lib/digitalTwinDisplay";
import { TwinOverviewSection } from "./TwinOverviewSection";
import { ScenarioBuilderSection } from "./ScenarioBuilderSection";
import { ScenarioEvaluationSection } from "./ScenarioEvaluationSection";
import { ScenarioComparisonSection } from "./ScenarioComparisonSection";

export function DigitalTwinView() {
  const tTwin = useTranslations("digitalTwin");
  const tBusiness = useTranslations("myBusiness");
  const tCommon = useTranslations("common");

  const { profiles, activeProfileId } = useBusinessStore();
  const allScenarios = useAllDigitalTwinScenarios();

  const activeProfile =
    profiles.find((p) => p.id === activeProfileId) ?? profiles[0] ?? null;

  const profileScenarios = useMemo(() => {
    if (!activeProfile) return [];
    return allScenarios.filter((s) => s.profile_id === activeProfile.id);
  }, [allScenarios, activeProfile]);

  const [selectedScenarioId, setSelectedScenarioId] = useState<string | null>(
    null
  );
  const [isCreatingNew, setIsCreatingNew] = useState(false);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameDraft, setRenameDraft] = useState("");
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [manualCompareIds, setManualCompareIds] = useState<string[] | null>(
    null
  );

  const activeScenario = useMemo(() => {
    if (profileScenarios.length === 0) return null;
    if (selectedScenarioId) {
      const match = profileScenarios.find((s) => s.id === selectedScenarioId);
      if (match) return match;
    }
    return profileScenarios[0];
  }, [profileScenarios, selectedScenarioId]);

  const effectiveCompareIds = useMemo(() => {
    const validIds = new Set(profileScenarios.map((s) => s.id));
    if (manualCompareIds !== null) {
      return manualCompareIds.filter((id) => validIds.has(id));
    }
    return profileScenarios.slice(0, 2).map((s) => s.id);
  }, [manualCompareIds, profileScenarios]);

  function toggleCompareId(scenarioId: string) {
    const base = effectiveCompareIds;
    const exists = base.includes(scenarioId);
    const next = exists
      ? base.filter((id) => id !== scenarioId)
      : [...base, scenarioId];
    setManualCompareIds(next);
  }

  if (!activeProfile) {
    return (
      <div className="mx-auto w-full max-w-3xl space-y-6">
        <Link
          href="/"
          className="text-xs font-medium text-ink-secondary underline underline-offset-4 hover:text-ink"
        >
          {tCommon("actions.backToHome")}
        </Link>
        <div className="rounded-lg border border-edge bg-card p-8 text-center">
          <h1 className="text-lg font-semibold text-ink">
            {tTwin("noProfile.title")}
          </h1>
          <p className="mt-2 text-sm text-ink-secondary">
            {tTwin("noProfile.description")}
          </p>
          <Link
            href="/my-business"
            className="mt-5 inline-block rounded-md bg-btn-solid px-4 py-2 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
          >
            {tTwin("noProfile.action")}
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto w-full max-w-5xl space-y-8">
      <div className="space-y-3 border-b border-edge pb-4">
        <div>
          <Link
            href="/"
            className="text-xs font-medium text-ink-secondary underline underline-offset-4 hover:text-ink"
          >
            {tCommon("actions.backToHome")}
          </Link>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-ink">
            {tTwin("pageTitle")}
          </h1>
          <p className="mt-1 text-sm text-ink-secondary">
            {tTwin("pageSubtitle")}
          </p>
        </div>

        <div className="rounded-md border border-status-success-border bg-status-success-bg px-4 py-3">
          <p className="text-xs font-semibold text-status-success-ink">
            {tTwin("isolationBanner.title")}
          </p>
          <p className="mt-0.5 text-xs text-status-success-ink">
            {tTwin("isolationBanner.description")}
          </p>
        </div>

        {profiles.length > 1 && (
          <div className="flex flex-wrap items-center gap-3 rounded-md border border-edge bg-card px-4 py-2.5">
            <label
              htmlFor="twin-profile-switcher"
              className="text-xs font-medium text-ink-secondary"
            >
              {tBusiness("profileBar.activeProfileLabel")}
            </label>
            <select
              id="twin-profile-switcher"
              value={activeProfile.id}
              onChange={(event) => {
                setActiveBusinessProfile(event.target.value);
                setSelectedScenarioId(null);
                setManualCompareIds(null);
                setIsCreatingNew(false);
              }}
              className="rounded border border-edge bg-canvas px-2.5 py-1 text-xs font-medium text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
            >
              {profiles.map((prof) => {
                const name =
                  prof.genes["dna.identity.business_name"]?.value ??
                  tTwin("overview.unknownValue");
                return (
                  <option key={prof.id} value={prof.id}>
                    {name} (v{prof.current_version})
                  </option>
                );
              })}
            </select>
          </div>
        )}
      </div>

      <TwinOverviewSection
        profile={activeProfile}
        scenarios={profileScenarios}
        onCreateNewScenario={() => {
          setIsCreatingNew(true);
          setConfirmDeleteId(null);
          setRenamingId(null);
        }}
      />

      {/* Saved Scenarios Management */}
      <section aria-labelledby="saved-scenarios-heading" className="space-y-4">
        <h2
          id="saved-scenarios-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tTwin("scenarios.heading")}
        </h2>

        {profileScenarios.length === 0 ? (
          <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] px-6 py-8 text-center text-xs text-ink-muted">
            {tTwin("scenarios.empty")}
          </div>
        ) : (
          <ul className="divide-y divide-edge rounded-lg border border-edge bg-card px-5">
            {profileScenarios.map((scen) => {
              const { title, description } = getScenarioDisplay(scen, tTwin);
              const isSelected = !isCreatingNew && activeScenario?.id === scen.id;
              const isRenaming = renamingId === scen.id;
              const isDeleting = confirmDeleteId === scen.id;
              const isOutdated =
                scen.baseline_version < activeProfile.current_version;

              return (
                <li key={scen.id} className="py-4 first:pt-3 last:pb-3">
                  <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                    <div className="min-w-0 flex-1">
                      {isRenaming ? (
                        <form
                          onSubmit={(event: FormEvent) => {
                            event.preventDefault();
                            if (renameDraft.trim()) {
                              renameDigitalTwinScenario(scen.id, renameDraft);
                              setRenamingId(null);
                            }
                          }}
                          className="flex flex-wrap items-center gap-2"
                        >
                          <label
                            htmlFor={`rename-scen-${scen.id}`}
                            className="sr-only"
                          >
                            {tTwin("scenarios.renameLabel")}
                          </label>
                          <input
                            id={`rename-scen-${scen.id}`}
                            type="text"
                            value={renameDraft}
                            onChange={(e) => setRenameDraft(e.target.value)}
                            onKeyDown={(e) => {
                              if (e.key === "Escape") setRenamingId(null);
                            }}
                            autoFocus
                            className="w-full sm:w-auto sm:min-w-[220px] flex-1 rounded-md border border-edge-active bg-card px-3 py-1.5 text-sm text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
                          />
                          <button
                            type="submit"
                            disabled={renameDraft.trim().length === 0}
                            className="rounded-md bg-btn-solid px-3 py-1.5 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover disabled:bg-edge-strong"
                          >
                            {tCommon("actions.save")}
                          </button>
                          <button
                            type="button"
                            onClick={() => setRenamingId(null)}
                            className="rounded-md border border-edge bg-card px-3 py-1.5 text-xs font-medium text-ink-secondary"
                          >
                            {tCommon("actions.cancel")}
                          </button>
                        </form>
                      ) : (
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <button
                              type="button"
                              onClick={() => {
                                setIsCreatingNew(false);
                                setSelectedScenarioId(scen.id);
                              }}
                              className={`text-left text-sm font-semibold underline-offset-4 hover:underline ${
                                isSelected
                                  ? "text-ink underline"
                                  : "text-ink"
                              }`}
                            >
                              {title}
                            </button>
                            <span
                              className={`rounded border px-2 py-0.5 text-[11px] font-medium ${
                                scen.status === "evaluated"
                                  ? "border-status-warning-border bg-status-warning-bg text-status-warning-ink"
                                  : "border-edge bg-canvas text-ink-secondary"
                              }`}
                            >
                              {tTwin(`scenarios.statuses.${scen.status}`)}
                            </span>
                            <span className="font-mono text-[11px] text-ink-muted">
                              {tTwin("scenarios.baselineRef", {
                                version: scen.baseline_version,
                              })}
                            </span>
                            {isOutdated && (
                              <span className="rounded border border-status-warning-border bg-status-warning-bg px-1.5 py-0.5 text-[11px] text-status-warning-ink">
                                {tTwin("scenarios.baselineOutdatedTag")}
                              </span>
                            )}
                          </div>
                          {description && (
                            <p className="mt-1 text-xs text-ink-secondary">
                              {description}
                            </p>
                          )}
                        </div>
                      )}
                    </div>

                    {!isRenaming && !isDeleting && (
                      <div className="flex flex-wrap items-center gap-2 shrink-0">
                        <button
                          type="button"
                          onClick={() => {
                            setIsCreatingNew(false);
                            setSelectedScenarioId(scen.id);
                          }}
                          className={`rounded border px-2.5 py-1 text-xs font-medium transition-colors ${
                            isSelected
                              ? "border-accent bg-accent text-on-accent"
                              : "border-edge bg-canvas text-ink hover:border-edge-strong hover:bg-canvas-muted"
                          }`}
                        >
                          {tTwin("scenarios.actions.select")}
                        </button>
                        <button
                          type="button"
                          onClick={() => toggleCompareId(scen.id)}
                          aria-pressed={effectiveCompareIds.includes(scen.id)}
                          className={`rounded border px-2.5 py-1 text-xs font-medium transition-colors ${
                            effectiveCompareIds.includes(scen.id)
                              ? "border-accent/50 bg-accent-soft/60 text-accent-ink"
                              : "border-edge bg-card text-ink-secondary hover:text-ink"
                          }`}
                        >
                          {tTwin("scenarios.actions.compareToggle")}
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setConfirmDeleteId(null);
                            setRenamingId(scen.id);
                            setRenameDraft(title);
                          }}
                          className="rounded border border-edge bg-card px-2.5 py-1 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
                        >
                          {tTwin("scenarios.actions.rename")}
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            const clonedId = duplicateDigitalTwinScenario(
                              scen.id,
                              title,
                              tTwin("scenarios.copyLabel")
                            );
                            if (clonedId) {
                              setIsCreatingNew(false);
                              setSelectedScenarioId(clonedId);
                            }
                          }}
                          className="rounded border border-edge bg-card px-2.5 py-1 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
                        >
                          {tTwin("scenarios.actions.duplicate")}
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setRenamingId(null);
                            setConfirmDeleteId(scen.id);
                          }}
                          className="rounded border border-edge bg-card px-2.5 py-1 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
                        >
                          {tTwin("scenarios.actions.delete")}
                        </button>
                      </div>
                    )}
                  </div>

                  {isDeleting && (
                    <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-md border border-edge bg-canvas px-4 py-2.5">
                      <span className="text-xs text-ink">
                        {tTwin("scenarios.deleteConfirmPrompt", { title })}
                      </span>
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => {
                            deleteDigitalTwinScenario(scen.id);
                            setConfirmDeleteId(null);
                            if (selectedScenarioId === scen.id) {
                              setSelectedScenarioId(null);
                            }
                          }}
                          className="rounded bg-btn-solid px-3 py-1 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
                        >
                          {tTwin("scenarios.actions.confirmDelete")}
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteId(null)}
                          className="rounded border border-edge bg-card px-3 py-1 text-xs font-medium text-ink-secondary hover:text-ink"
                        >
                          {tCommon("actions.cancel")}
                        </button>
                      </div>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </section>

      {(isCreatingNew || activeScenario) && (
        <ScenarioBuilderSection
          key={
            isCreatingNew
              ? `new-${activeProfile.id}`
              : `${activeScenario?.id ?? "none"}-${activeScenario?.updated_at ?? ""}`
          }
          profile={activeProfile}
          scenario={isCreatingNew ? null : activeScenario}
          isCreatingNew={isCreatingNew}
          onCancelNew={() => setIsCreatingNew(false)}
          onSaveScenario={(payload) => {
            if (isCreatingNew || !activeScenario) {
              const newId = createDigitalTwinScenario(activeProfile, payload);
              setIsCreatingNew(false);
              setSelectedScenarioId(newId);
            } else {
              updateDigitalTwinScenario(
                activeProfile,
                activeScenario.id,
                payload
              );
            }
          }}
        />
      )}

      {!isCreatingNew && (
        <ScenarioEvaluationSection scenario={activeScenario} />
      )}

      <ScenarioComparisonSection
        profile={activeProfile}
        scenarios={profileScenarios}
        selectedCompareIds={effectiveCompareIds}
        onToggleCompareId={toggleCompareId}
      />
    </div>
  );
}
