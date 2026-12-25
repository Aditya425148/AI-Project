"use client";

import { useId, useRef, useState, type ChangeEvent, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import type { AgentActivityStatus, AgentConfig } from "@/config/agents";
import {
  addStagedPromptToAgent,
  useConversations,
  type ConversationDraftAttachment,
} from "@/lib/conversationStore";
import { getConversationDisplay } from "@/lib/conversationDisplay";
import { formatFileSize } from "@/lib/formatters";
import { AVAILABILITY_BADGE_STYLES } from "./AgentCard";

interface AttachedFileItem {
  id: string;
  name: string;
  sizeBytes: number;
}

const ACTIVITY_STATUS_STYLES: Record<AgentActivityStatus, string> = {
  completed: "border-status-success-border bg-status-success-bg text-status-success-ink",
  inReview: "border-edge bg-canvas text-ink",
  drafted: "border-edge bg-card text-ink-secondary",
  scheduled: "border-status-warning-border bg-status-warning-bg text-status-warning-ink",
};

interface AgentDetailsProps {
  agent: AgentConfig;
  activeConversationId: string | null;
}

export function AgentDetails({
  agent,
  activeConversationId,
}: AgentDetailsProps) {
  const router = useRouter();
  const tAgents = useTranslations("agents");
  const tSidebar = useTranslations("sidebar");
  const tCommon = useTranslations("common");

  const conversations = useConversations();

  const [promptText, setPromptText] = useState("");
  const [attachedFiles, setAttachedFiles] = useState<AttachedFileItem[]>([]);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const promptInputId = useId();

  const key = agent.translationKey;
  const name = tAgents(`items.${key}.name`);
  const department = tAgents(`items.${key}.department`);
  const description = tAgents(`items.${key}.shortDescription`);
  const purpose = tAgents(`items.${key}.purposeAndResponsibilities`);
  const statusLabel = tAgents(`availability.${agent.availability}`);

  const supportedTasks = tAgents.raw(`items.${key}.supportedTasks`) as string[];
  const regulatoryCategories = tAgents.raw(
    `items.${key}.regulatoryCategories`
  ) as string[];
  const acceptedDocuments = tAgents.raw(
    `items.${key}.acceptedDocuments`
  ) as string[];

  const agentConversations = conversations.filter(
    (conv) => conv.agentId === agent.id
  );

  const activeConversation = activeConversationId
    ? agentConversations.find((conv) => conv.id === activeConversationId) ?? null
    : null;

  const activeDisplay = activeConversation
    ? getConversationDisplay(activeConversation, tSidebar, tAgents)
    : null;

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
      return [
        ...prev,
        ...nextFiles.filter((item) => !existingIds.has(item.id)),
      ];
    });

    event.target.value = "";
  }

  function handleRemoveFile(fileId: string) {
    setAttachedFiles((prev) => prev.filter((item) => item.id !== fileId));
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = promptText.trim();
    if (!trimmed && attachedFiles.length === 0) return;

    const attachments: ConversationDraftAttachment[] = attachedFiles.map(
      (file) => ({
        name: file.name,
        sizeLabel: formatFileSize(file.sizeBytes),
      })
    );

    const savedId = addStagedPromptToAgent(
      agent.id,
      activeConversation ? activeConversation.id : null,
      trimmed,
      attachments
    );

    setPromptText("");
    setAttachedFiles([]);

    if (!activeConversation || activeConversation.id !== savedId) {
      router.replace(`/agents/${agent.id}?conversation=${savedId}`);
    }
  }

  const canSubmit = promptText.trim().length > 0 || attachedFiles.length > 0;
  const stagedEntries = activeConversation?.stagedEntries ?? [];

  return (
    <div className="mx-auto w-full max-w-5xl space-y-8">
      <div className="border-b border-edge pb-4">
        <Link
          href="/"
          className="text-xs font-medium text-ink-secondary underline underline-offset-4 hover:text-ink"
        >
          {tCommon("actions.backToHome")}
        </Link>

        <div className="mt-2.5 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-ink">
              {name}
            </h1>
            <p className="mt-1 text-sm text-ink-secondary">{department}</p>
          </div>
          <span
            className={`w-fit shrink-0 rounded border px-2.5 py-1 text-xs font-medium ${AVAILABILITY_BADGE_STYLES[agent.availability]}`}
          >
            {statusLabel}
          </span>
        </div>
      </div>

      {/* 1. Agent Overview */}
      <section aria-labelledby="agent-overview-heading" className="space-y-4">
        <h2
          id="agent-overview-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tAgents("detailPage.overviewHeading")}
        </h2>

        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-6 space-y-5">
          <p className="text-sm leading-relaxed text-ink">{description}</p>

          <div className="border-t border-canvas-muted pt-4">
            <h3 className="text-xs font-medium text-ink-muted">
              {tAgents("detailPage.purposeLabel")}
            </h3>
            <p className="mt-1.5 text-sm leading-relaxed text-ink-secondary">
              {purpose}
            </p>
          </div>

          <dl className="grid grid-cols-1 gap-4 border-t border-canvas-muted pt-4 sm:grid-cols-3">
            <div>
              <dt className="text-xs font-medium text-ink-muted">
                {tAgents("detailPage.departmentCodeLabel")}
              </dt>
              <dd className="mt-1 font-mono text-xs text-ink">
                {agent.metadata.departmentCode}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-ink-muted">
                {tAgents("detailPage.jurisdictionLabel")}
              </dt>
              <dd className="mt-1 text-xs text-ink">
                {tAgents(
                  `detailPage.jurisdictions.${agent.metadata.jurisdictionScope}`
                )}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-ink-muted">
                {tAgents("detailPage.statusLabel")}
              </dt>
              <dd className="mt-1 text-xs text-ink">{statusLabel}</dd>
            </div>
          </dl>
        </div>
      </section>

      {/* 2. Capabilities */}
      <section aria-labelledby="agent-capabilities-heading" className="space-y-4">
        <h2
          id="agent-capabilities-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tAgents("detailPage.capabilitiesHeading")}
        </h2>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5">
            <h3 className="text-xs font-semibold text-ink">
              {tAgents("detailPage.supportedTasksLabel")}
            </h3>
            <ul className="mt-3 list-disc space-y-2 pl-4 text-xs leading-relaxed text-ink-secondary">
              {supportedTasks.map((task) => (
                <li key={task}>{task}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5">
            <h3 className="text-xs font-semibold text-ink">
              {tAgents("detailPage.regulatoryCategoriesLabel")}
            </h3>
            <ul className="mt-3 list-disc space-y-2 pl-4 text-xs leading-relaxed text-ink-secondary">
              {regulatoryCategories.map((category) => (
                <li key={category}>{category}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5">
            <h3 className="text-xs font-semibold text-ink">
              {tAgents("detailPage.acceptedDocumentsLabel")}
            </h3>
            <ul className="mt-3 list-disc space-y-2 pl-4 text-xs leading-relaxed text-ink-secondary">
              {acceptedDocuments.map((doc) => (
                <li key={doc}>{doc}</li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      {/* 3. Agent Workspace */}
      <section aria-labelledby="agent-workspace-heading" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2
            id="agent-workspace-heading"
            className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
          >
            {tAgents("detailPage.workspaceHeading")}
          </h2>

          {activeConversation && (
            <Link
              href={`/agents/${agent.id}`}
              className="rounded border border-edge bg-card px-2.5 py-1 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
            >
              {tAgents("detailPage.newSessionButton")}
            </Link>
          )}
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="space-y-4 lg:col-span-2">
            <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5 space-y-4">
              {activeDisplay && (
                <div className="rounded border border-edge bg-canvas px-3.5 py-2 text-xs font-medium text-ink">
                  {tAgents("detailPage.activeThreadBanner", {
                    title: activeDisplay.title,
                  })}
                </div>
              )}

              <p className="text-xs text-ink-muted">
                {tAgents("detailPage.workspaceNotice")}
              </p>

              {stagedEntries.length === 0 ? (
                <div className="rounded border border-dashed border-edge bg-canvas px-4 py-6 text-center text-xs text-ink-muted">
                  {tAgents("detailPage.emptyWorkspace")}
                </div>
              ) : (
                <div className="space-y-3">
                  <p className="text-xs font-medium text-ink-secondary">
                    {tAgents("detailPage.stagedSubmissionsHeading")}
                  </p>
                  <ul className="space-y-2.5">
                    {stagedEntries.map((entry) => (
                      <li
                        key={entry.id}
                        className="rounded-md border border-edge bg-canvas p-3.5 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2 text-[11px] text-ink-muted">
                          <span>{tAgents("detailPage.stagedBadge")}</span>
                          <span>{entry.createdAtLabel}</span>
                        </div>
                        {entry.prompt && (
                          <p className="mt-1.5 text-sm text-ink">
                            {entry.prompt}
                          </p>
                        )}
                        {entry.attachments.length > 0 && (
                          <p className="mt-1.5 text-[11px] text-ink-secondary">
                            {tAgents("detailPage.attachedFilesLabel")}:{" "}
                            {entry.attachments
                              .map((file) => `${file.name} (${file.sizeLabel})`)
                              .join(", ")}
                          </p>
                        )}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <form
                onSubmit={handleSubmit}
                className="rounded-md border border-edge bg-card shadow-[var(--shadow-card)] transition-colors focus-within:border-accent/55 focus-within:ring-2 focus-within:ring-accent/15"
              >
                <label htmlFor={promptInputId} className="sr-only">
                  {tAgents("detailPage.promptPlaceholder")}
                </label>
                <textarea
                  id={promptInputId}
                  rows={3}
                  value={promptText}
                  onChange={(event) => setPromptText(event.target.value)}
                  placeholder={tAgents("detailPage.promptPlaceholder")}
                  className="block w-full resize-y rounded-t-md bg-transparent px-3.5 pt-3 pb-2 text-sm text-ink placeholder:text-ink-muted focus:outline-none"
                />

                {attachedFiles.length > 0 && (
                  <div className="border-t border-edge bg-canvas px-3.5 py-2">
                    <div className="flex flex-wrap gap-2">
                      {attachedFiles.map((file) => (
                        <span
                          key={file.id}
                          className="inline-flex items-center gap-2 rounded border border-edge bg-card px-2 py-0.5 text-xs text-ink"
                        >
                          <span className="max-w-[180px] truncate">
                            {file.name}
                          </span>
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

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-edge px-3.5 py-2.5">
                  <div>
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
                      className="whitespace-nowrap rounded border border-edge bg-canvas px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-edge-strong hover:bg-canvas-muted"
                    >
                      {tAgents("detailPage.attachDocument")}
                    </button>
                  </div>

                  <button
                    type="submit"
                    disabled={!canSubmit}
                    className="whitespace-nowrap rounded bg-btn-solid px-3.5 py-1.5 text-xs font-medium text-btn-solid-text transition-colors hover:bg-btn-solid-hover disabled:cursor-not-allowed disabled:bg-edge-strong disabled:text-ink-muted"
                  >
                    {tAgents("detailPage.submitPrompt")}
                  </button>
                </div>
              </form>
            </div>
          </div>

          <aside className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5">
            <h3 className="text-xs font-semibold text-ink">
              {tAgents("detailPage.previousConversationsHeading")}
            </h3>

            {agentConversations.length === 0 ? (
              <p className="mt-3 text-xs text-ink-muted">
                {tAgents("detailPage.noPreviousConversations")}
              </p>
            ) : (
              <ul className="mt-3 divide-y divide-canvas-muted">
                {agentConversations.map((conv) => {
                  const display = getConversationDisplay(
                    conv,
                    tSidebar,
                    tAgents
                  );
                  const isCurrent = activeConversation?.id === conv.id;
                  return (
                    <li key={conv.id} className="py-2.5 first:pt-1 last:pb-1">
                      <Link
                        href={`/agents/${agent.id}?conversation=${conv.id}`}
                        className={`block rounded px-2 py-1.5 transition-colors ${
                          isCurrent
                            ? "bg-canvas-muted text-ink"
                            : "hover:bg-canvas"
                        }`}
                      >
                        <p className="text-xs font-medium text-ink">
                          {display.title}
                        </p>
                        <div className="mt-1 flex items-center justify-between text-[11px] text-ink-muted">
                          <span>{display.timeLabel}</span>
                          <span className="underline underline-offset-2">
                            {tAgents("detailPage.openThread")}
                          </span>
                        </div>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            )}
          </aside>
        </div>
      </section>

      {/* 4. Activity */}
      <section aria-labelledby="agent-activity-heading" className="space-y-4">
        <h2
          id="agent-activity-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tAgents("detailPage.activityHeading")}
        </h2>

        <div className="overflow-x-auto rounded-lg border border-edge bg-card">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-edge bg-canvas text-ink-muted">
                <th className="px-5 py-3 font-medium">
                  {tAgents("detailPage.taskColumn")}
                </th>
                <th className="px-5 py-3 font-medium">
                  {tAgents("detailPage.statusColumn")}
                </th>
                <th className="px-5 py-3 font-medium">
                  {tAgents("detailPage.lastActivityColumn")}
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-canvas-muted">
              {agent.activities.map((activity) => (
                <tr key={activity.id}>
                  <td className="px-5 py-3.5 font-medium text-ink">
                    {tAgents(`items.${key}.activities.${activity.key}.title`)}
                  </td>
                  <td className="px-5 py-3.5">
                    <span
                      className={`inline-block rounded border px-2 py-0.5 text-[11px] font-medium ${ACTIVITY_STATUS_STYLES[activity.status]}`}
                    >
                      {tAgents(`detailPage.activityStatuses.${activity.status}`)}
                    </span>
                  </td>
                  <td className="px-5 py-3.5 text-ink-muted">
                    {tAgents(
                      `items.${key}.activities.${activity.key}.lastActivity`
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
