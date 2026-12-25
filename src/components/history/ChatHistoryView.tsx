"use client";

import { useMemo, useState, type FormEvent } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import type { ConversationDateBucket } from "@/config/conversations";
import {
  archiveConversation,
  deleteConversation,
  getConversationDateGroup,
  renameConversation,
  togglePinConversation,
  unarchiveConversation,
  useConversations,
  type ConversationRecord,
} from "@/lib/conversationStore";
import { getConversationDisplay } from "@/lib/conversationDisplay";

const DATE_GROUP_ORDER: readonly ConversationDateBucket[] = [
  "today",
  "yesterday",
  "previous7Days",
  "older",
];

interface HistoryRowProps {
  conversation: ConversationRecord;
  title: string;
  department: string;
  timeLabel: string;
  isEditing: boolean;
  editDraft: string;
  isConfirmingDelete: boolean;
  onStartRename: () => void;
  onChangeEditDraft: (value: string) => void;
  onSaveRename: (event: FormEvent) => void;
  onCancelRename: () => void;
  onTogglePin: () => void;
  onToggleArchive: () => void;
  onRequestDelete: () => void;
  onConfirmDelete: () => void;
  onCancelDelete: () => void;
}

function ConversationHistoryRow({
  conversation,
  title,
  department,
  timeLabel,
  isEditing,
  editDraft,
  isConfirmingDelete,
  onStartRename,
  onChangeEditDraft,
  onSaveRename,
  onCancelRename,
  onTogglePin,
  onToggleArchive,
  onRequestDelete,
  onConfirmDelete,
  onCancelDelete,
}: HistoryRowProps) {
  const tHistory = useTranslations("history");
  const tCommon = useTranslations("common");

  return (
    <li className="py-3.5 first:pt-2 last:pb-2">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0 flex-1">
          {isEditing ? (
            <form
              onSubmit={onSaveRename}
              className="flex flex-wrap items-center gap-2"
            >
              <label htmlFor={`rename-${conversation.id}`} className="sr-only">
                {tHistory("renameLabel")}
              </label>
              <input
                id={`rename-${conversation.id}`}
                type="text"
                value={editDraft}
                onChange={(event) => onChangeEditDraft(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Escape") {
                    onCancelRename();
                  }
                }}
                autoFocus
                className="w-full sm:w-auto sm:min-w-[220px] flex-1 rounded-md border border-edge-active bg-card px-3 py-1.5 text-sm text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
              />
              <button
                type="submit"
                disabled={editDraft.trim().length === 0}
                className="rounded-md bg-btn-solid px-3 py-1.5 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover disabled:bg-edge-strong disabled:text-ink-muted"
              >
                {tCommon("actions.save")}
              </button>
              <button
                type="button"
                onClick={onCancelRename}
                className="rounded-md border border-edge bg-card px-3 py-1.5 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
              >
                {tCommon("actions.cancel")}
              </button>
            </form>
          ) : (
            <div>
              <Link
                href={`/agents/${conversation.agentId}?conversation=${conversation.id}`}
                className="text-sm font-medium text-ink underline-offset-4 hover:underline"
              >
                {title}
              </Link>
              <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-ink-muted">
                <span>{department}</span>
                <span>{timeLabel}</span>
                <span>
                  {tHistory(
                    `groups.${getConversationDateGroup(conversation)}`
                  )}
                </span>
              </div>
            </div>
          )}
        </div>

        {!isEditing && !isConfirmingDelete && (
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <Link
              href={`/agents/${conversation.agentId}?conversation=${conversation.id}`}
              className="rounded border border-edge bg-canvas px-2.5 py-1 text-xs font-medium text-ink transition-colors hover:border-edge-strong hover:bg-canvas-muted"
            >
              {tHistory("actions.open")}
            </Link>
            {!conversation.archived && (
              <button
                type="button"
                onClick={onTogglePin}
                className="rounded border border-edge bg-card px-2.5 py-1 text-xs font-medium text-ink-secondary transition-colors hover:border-edge-strong hover:text-ink"
              >
                {conversation.pinned
                  ? tHistory("actions.unpin")
                  : tHistory("actions.pin")}
              </button>
            )}
            <button
              type="button"
              onClick={onStartRename}
              className="rounded border border-edge bg-card px-2.5 py-1 text-xs font-medium text-ink-secondary transition-colors hover:border-edge-strong hover:text-ink"
            >
              {tHistory("actions.rename")}
            </button>
            <button
              type="button"
              onClick={onToggleArchive}
              className="rounded border border-edge bg-card px-2.5 py-1 text-xs font-medium text-ink-secondary transition-colors hover:border-edge-strong hover:text-ink"
            >
              {conversation.archived
                ? tHistory("actions.unarchive")
                : tHistory("actions.archive")}
            </button>
            <button
              type="button"
              onClick={onRequestDelete}
              className="rounded border border-edge bg-card px-2.5 py-1 text-xs font-medium text-ink-secondary transition-colors hover:border-edge-strong hover:text-ink"
            >
              {tHistory("actions.delete")}
            </button>
          </div>
        )}
      </div>

      {isConfirmingDelete && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-md border border-edge bg-canvas px-3.5 py-2.5">
          <p className="text-xs text-ink">
            {tHistory("deleteConfirmPrompt", { title })}
          </p>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onConfirmDelete}
              className="rounded bg-btn-solid px-3 py-1 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
            >
              {tHistory("actions.confirmDelete")}
            </button>
            <button
              type="button"
              onClick={onCancelDelete}
              className="rounded border border-edge bg-card px-3 py-1 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
            >
              {tHistory("actions.cancelDelete")}
            </button>
          </div>
        </div>
      )}
    </li>
  );
}

export function ChatHistoryView() {
  const tHistory = useTranslations("history");
  const tSidebar = useTranslations("sidebar");
  const tAgents = useTranslations("agents");
  const tCommon = useTranslations("common");

  const conversations = useConversations();

  const [searchQuery, setSearchQuery] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editDraft, setEditDraft] = useState("");
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const enrichedConversations = useMemo(() => {
    return conversations.map((conversation) => ({
      conversation,
      ...getConversationDisplay(conversation, tSidebar, tAgents),
    }));
  }, [conversations, tSidebar, tAgents]);

  const filtered = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    if (!query) return enrichedConversations;
    return enrichedConversations.filter((item) =>
      item.title.toLowerCase().includes(query)
    );
  }, [enrichedConversations, searchQuery]);

  const pinnedItems = useMemo(
    () =>
      filtered.filter(
        (item) => !item.conversation.archived && item.conversation.pinned
      ),
    [filtered]
  );

  const recentItems = useMemo(
    () =>
      filtered.filter(
        (item) => !item.conversation.archived && !item.conversation.pinned
      ),
    [filtered]
  );

  const archivedItems = useMemo(
    () => filtered.filter((item) => item.conversation.archived === true),
    [filtered]
  );

  const groupedRecent = useMemo(() => {
    return DATE_GROUP_ORDER.map((bucket) => ({
      bucket,
      items: recentItems.filter(
        (item) => getConversationDateGroup(item.conversation) === bucket
      ),
    })).filter((group) => group.items.length > 0);
  }, [recentItems]);

  function renderRow(item: (typeof enrichedConversations)[number]) {
    const { conversation, title, department, timeLabel } = item;
    return (
      <ConversationHistoryRow
        key={conversation.id}
        conversation={conversation}
        title={title}
        department={department}
        timeLabel={timeLabel}
        isEditing={editingId === conversation.id}
        editDraft={editDraft}
        isConfirmingDelete={confirmDeleteId === conversation.id}
        onStartRename={() => {
          setConfirmDeleteId(null);
          setEditingId(conversation.id);
          setEditDraft(title);
        }}
        onChangeEditDraft={setEditDraft}
        onSaveRename={(event) => {
          event.preventDefault();
          if (editDraft.trim()) {
            renameConversation(conversation.id, editDraft);
            setEditingId(null);
          }
        }}
        onCancelRename={() => {
          setEditingId(null);
          setEditDraft("");
        }}
        onTogglePin={() => togglePinConversation(conversation.id)}
        onToggleArchive={() =>
          conversation.archived
            ? unarchiveConversation(conversation.id)
            : archiveConversation(conversation.id)
        }
        onRequestDelete={() => {
          setEditingId(null);
          setConfirmDeleteId(conversation.id);
        }}
        onConfirmDelete={() => {
          deleteConversation(conversation.id);
          setConfirmDeleteId(null);
        }}
        onCancelDelete={() => setConfirmDeleteId(null)}
      />
    );
  }

  return (
    <div className="mx-auto w-full max-w-4xl space-y-6">
      <div className="flex flex-col gap-3 border-b border-edge pb-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <Link
            href="/"
            className="text-xs font-medium text-ink-secondary underline underline-offset-4 hover:text-ink"
          >
            {tCommon("actions.backToHome")}
          </Link>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-ink">
            {tHistory("title")}
          </h1>
          <p className="mt-1 text-sm text-ink-secondary">{tHistory("subtitle")}</p>
        </div>

        <span className="text-xs text-ink-muted">
          {tHistory("countLabel", { count: filtered.length })}
        </span>
      </div>

      <div className="flex items-center gap-3">
        <input
          type="text"
          value={searchQuery}
          onChange={(event) => setSearchQuery(event.target.value)}
          placeholder={tHistory("searchPlaceholder")}
          aria-label={tHistory("searchPlaceholder")}
          className="w-full rounded-md border border-edge bg-card px-3.5 py-2.5 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
        />
        {searchQuery && (
          <button
            type="button"
            onClick={() => setSearchQuery("")}
            className="shrink-0 rounded-md border border-edge bg-card px-3 py-2.5 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
          >
            {tCommon("actions.clear")}
          </button>
        )}
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] px-6 py-10 text-center text-sm text-ink-muted">
          {searchQuery.trim()
            ? tHistory("emptySearch", { query: searchQuery.trim() })
            : tHistory("emptyAll")}
        </div>
      ) : (
        <div className="space-y-10">
          <section aria-labelledby="history-pinned-heading">
            <h2
              id="history-pinned-heading"
              className="mb-3 text-xs font-semibold uppercase tracking-wider text-ink-muted"
            >
              {tHistory("sections.pinned")}
            </h2>
            {pinnedItems.length === 0 ? (
              <p className="rounded-lg border border-edge bg-card px-5 py-4 text-xs text-ink-muted">
                {tHistory("sections.pinnedEmpty")}
              </p>
            ) : (
              <ul className="divide-y divide-edge rounded-lg border border-edge bg-card px-5">
                {pinnedItems.map(renderRow)}
              </ul>
            )}
          </section>

          <section aria-labelledby="history-recent-heading" className="space-y-6">
            <h2
              id="history-recent-heading"
              className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
            >
              {tHistory("sections.recent")}
            </h2>

            {groupedRecent.length === 0 ? (
              <p className="rounded-lg border border-edge bg-card px-5 py-4 text-xs text-ink-muted">
                {tHistory("sections.recentEmpty")}
              </p>
            ) : (
              groupedRecent.map((group) => (
                <div key={group.bucket} className="space-y-2">
                  <h3 className="text-xs font-medium text-ink-secondary">
                    {tHistory(`groups.${group.bucket}`)}
                  </h3>
                  <ul className="divide-y divide-edge rounded-lg border border-edge bg-card px-5">
                    {group.items.map(renderRow)}
                  </ul>
                </div>
              ))
            )}
          </section>

          {archivedItems.length > 0 && (
            <section aria-labelledby="history-archived-heading">
              <h2
                id="history-archived-heading"
                className="mb-3 text-xs font-semibold uppercase tracking-wider text-ink-muted"
              >
                {tHistory("sections.archived")}
              </h2>
              <ul className="divide-y divide-edge rounded-lg border border-edge bg-card px-5">
                {archivedItems.map(renderRow)}
              </ul>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
