"use client";

import {
  useEffect,
  useRef,
  useState,
  type DragEvent,
  type MouseEvent as ReactMouseEvent,
  type PointerEvent as ReactPointerEvent,
} from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { MAX_RECENT_CONVERSATIONS } from "@/config/conversations";
import { TOP_NAVIGATION_ITEMS, type NavItemConfig } from "@/config/navigation";
import {
  useLive,
  type ConversationRecord,
  editThread,
  removeThread,
} from "@/lib/live";
import { SamvayLogo } from "./SamvayLogo";

interface ChatSidebarProps {
  activeNavId?: string;
  activeConversationId?: string | null;
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onMobileClose: () => void;
  onDeferredNavClick: (item: NavItemConfig) => void;
}

function SidebarNavGlyph({ id }: { id: string }) {
  switch (id) {
    case "home":
      return (
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-4 w-4"
        >
          <path d="M3 10.5 12 3l9 7.5" />
          <path d="M5 9.5V20h14V9.5" />
        </svg>
      );
    case "my-business":
      return (
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-4 w-4"
        >
          <rect x="3" y="7" width="18" height="13" rx="2" />
          <path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
        </svg>
      );
    case "agents":
      return (
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-4 w-4"
        >
          <rect x="3" y="3" width="7.5" height="7.5" rx="1.5" />
          <rect x="13.5" y="3" width="7.5" height="7.5" rx="1.5" />
          <rect x="3" y="13.5" width="7.5" height="7.5" rx="1.5" />
          <rect x="13.5" y="13.5" width="7.5" height="7.5" rx="1.5" />
        </svg>
      );
    case "digital-twin":
      return (
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-4 w-4"
        >
          <polygon points="12 3 21 8 12 13 3 8 12 3" />
          <polyline points="3 12.5 12 17.5 21 12.5" />
          <polyline points="3 16.5 12 21.5 21 16.5" />
        </svg>
      );
    case "documents":
      return (
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-4 w-4"
        >
          <path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9Z" />
          <polyline points="14 3 14 9 20 9" />
        </svg>
      );
    case "compliance":
      return (
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-4 w-4"
        >
          <path d="M12 3 4.5 6.5v5.5c0 4.5 3.2 8.2 7.5 9.2 4.3-1 7.5-4.7 7.5-9.2V6.5L12 3Z" />
          <polyline points="9 12.5 11.2 14.7 15.5 10" />
        </svg>
      );
    default:
      return (
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-4 w-4"
        >
          <polyline points="3 12 7.5 12 10 5 14 19 16.5 12 21 12" />
        </svg>
      );
  }
}

const DEFAULT_TRAY_WIDTH_PX = 186;
const SWIPE_LOCK_THRESHOLD_PX = 6;
const SWIPE_OPEN_THRESHOLD_PX = 48;
const SWIPE_CLOSE_THRESHOLD_PX = 40;

function ConversationListItem({
  conversation,
  isSelected,
  isSwipeOpen,
  isConfirmingDelete,
  onOpenSwipe,
  onCloseSwipe,
  onRequestDelete,
  onConfirmDelete,
  onCancelDelete,
  onNavigate,
}: {
  conversation: ConversationRecord;
  isSelected: boolean;
  isSwipeOpen: boolean;
  isConfirmingDelete: boolean;
  onOpenSwipe: () => void;
  onCloseSwipe: () => void;
  onRequestDelete: () => void;
  onConfirmDelete: () => void;
  onCancelDelete: () => void;
  onNavigate: () => void;
}) {
  const tSidebar = useTranslations("sidebar");
  const title = conversation.title,
    department = "SAMVAY AI",
    timeLabel = new Date(conversation.stamp * 1000).toLocaleDateString();
  const rowContainerRef = useRef<HTMLDivElement>(null);
  const actionTrayRef = useRef<HTMLDivElement>(null);

  const [dragOffset, setDragOffset] = useState<number | null>(null);
  const [trayWidth, setTrayWidth] = useState<number>(DEFAULT_TRAY_WIDTH_PX);
  const [isDragging, setIsDragging] = useState(false);
  const suppressClickRef = useRef(false);

  const measureTrayWidth = (): number => {
    const measured = actionTrayRef.current?.offsetWidth ?? 0;
    return measured > 80 ? measured : DEFAULT_TRAY_WIDTH_PX;
  };

  useEffect(() => {
    if (!isSwipeOpen) return;

    function handleOutsidePointerDown(event: PointerEvent) {
      if (
        rowContainerRef.current &&
        !rowContainerRef.current.contains(event.target as Node)
      ) {
        onCloseSwipe();
      }
    }

    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onCloseSwipe();
      }
    }

    document.addEventListener("pointerdown", handleOutsidePointerDown);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("pointerdown", handleOutsidePointerDown);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [isSwipeOpen, onCloseSwipe]);

  const handlePointerDown = (event: ReactPointerEvent<HTMLDivElement>) => {
    if (isConfirmingDelete) return;
    if (event.pointerType === "mouse" && event.button !== 0) return;

    const targetEl = event.target as HTMLElement | null;
    if (targetEl?.closest("button")) return;

    const measuredTrayWidth = measureTrayWidth();
    setTrayWidth(measuredTrayWidth);
    const startX = event.clientX;
    const startY = event.clientY;
    const startOffset = isSwipeOpen ? -measuredTrayWidth : 0;

    let lockedAxis: "x" | "y" | null = null;
    let latestOffset = startOffset;
    let movedHorizontally = false;

    const handlePointerMove = (moveEvent: PointerEvent) => {
      const dx = moveEvent.clientX - startX;
      const dy = moveEvent.clientY - startY;

      if (lockedAxis === null) {
        if (
          Math.abs(dy) > SWIPE_LOCK_THRESHOLD_PX &&
          Math.abs(dy) >= Math.abs(dx)
        ) {
          lockedAxis = "y";
          cleanupListeners();
          return;
        }
        if (
          Math.abs(dx) > SWIPE_LOCK_THRESHOLD_PX &&
          Math.abs(dx) > Math.abs(dy)
        ) {
          lockedAxis = "x";
          movedHorizontally = true;
          suppressClickRef.current = true;
          setIsDragging(true);
        } else {
          return;
        }
      }

      if (lockedAxis === "x") {
        const raw = startOffset + dx;
        let clamped: number;
        if (raw > 0) {
          clamped = 0;
        } else if (raw < -measuredTrayWidth) {
          // Subtle resistance past the full action tray width
          clamped = -measuredTrayWidth + (raw + measuredTrayWidth) * 0.25;
        } else {
          clamped = raw;
        }
        latestOffset = clamped;
        setDragOffset(clamped);
      }
    };

    const cleanupListeners = () => {
      window.removeEventListener("pointermove", handlePointerMove);
      window.removeEventListener("pointerup", handlePointerEnd);
      window.removeEventListener("pointercancel", handlePointerEnd);
    };

    const handlePointerEnd = () => {
      cleanupListeners();

      if (movedHorizontally) {
        const deltaFromStart = latestOffset - startOffset;
        if (startOffset === 0) {
          if (latestOffset <= -SWIPE_OPEN_THRESHOLD_PX) {
            onOpenSwipe();
          } else {
            onCloseSwipe();
          }
        } else {
          if (
            deltaFromStart >= SWIPE_CLOSE_THRESHOLD_PX ||
            latestOffset > -(measuredTrayWidth - SWIPE_CLOSE_THRESHOLD_PX)
          ) {
            onCloseSwipe();
          } else {
            onOpenSwipe();
          }
        }

        window.setTimeout(() => {
          suppressClickRef.current = false;
        }, 0);
      }

      setIsDragging(false);
      setDragOffset(null);
    };

    window.addEventListener("pointermove", handlePointerMove);
    window.addEventListener("pointerup", handlePointerEnd);
    window.addEventListener("pointercancel", handlePointerEnd);
  };

  const handleLinkClick = (event: ReactMouseEvent<HTMLAnchorElement>) => {
    if (suppressClickRef.current) {
      event.preventDefault();
      return;
    }
    if (isSwipeOpen) {
      event.preventDefault();
      onCloseSwipe();
      return;
    }
    onNavigate();
  };

  const preventNativeLinkDrag = (event: DragEvent<HTMLAnchorElement>) => {
    event.preventDefault();
  };

  const currentTranslateX =
    dragOffset !== null ? dragOffset : isSwipeOpen ? -trayWidth : 0;

  const actionsRevealed = isSwipeOpen || currentTranslateX < -10;

  if (isConfirmingDelete) {
    return (
      <div
        role="alertdialog"
        aria-label={tSidebar("swipeActions.confirmPrompt")}
        className="rounded-md border border-status-danger-border bg-status-danger-bg p-2.5 space-y-2"
      >
        <p className="truncate text-xs font-medium text-status-danger-ink">
          {tSidebar("swipeActions.confirmPrompt")}
        </p>
        <p className="truncate text-[11px] text-ink-secondary">{title}</p>
        <div className="flex items-center justify-end gap-1.5">
          <button
            type="button"
            onClick={onCancelDelete}
            className="rounded border border-edge bg-card px-2 py-1 text-[11px] font-medium text-ink-secondary transition-colors hover:border-edge-strong hover:text-ink"
          >
            {tSidebar("swipeActions.cancel")}
          </button>
          <button
            type="button"
            onClick={onConfirmDelete}
            className="rounded bg-status-danger-solid px-2.5 py-1 text-[11px] font-medium text-on-accent transition-opacity hover:opacity-90"
          >
            {tSidebar("swipeActions.confirmDelete")}
          </button>
        </div>
      </div>
    );
  }

  return (
    <div
      ref={rowContainerRef}
      data-conversation-id={conversation.id}
      data-swipe-open={isSwipeOpen ? "true" : "false"}
      className="group relative overflow-hidden rounded-md"
    >
      {/* Hidden swipe-revealed action tray on the right */}
      <div
        ref={actionTrayRef}
        aria-hidden={!actionsRevealed}
        className={`absolute inset-y-0 right-0 z-0 flex items-center gap-1 px-1.5 transition-opacity duration-150 ${
          actionsRevealed
            ? "pointer-events-auto opacity-100"
            : "pointer-events-none opacity-0"
        }`}
      >
        <button
          type="button"
          tabIndex={actionsRevealed ? 0 : -1}
          onClick={() => {
            void editThread(conversation, { archived: true });
            onCloseSwipe();
          }}
          className="flex h-[calc(100%-8px)] shrink-0 items-center whitespace-nowrap rounded border border-edge bg-canvas-muted px-2 text-[11px] font-medium text-ink-secondary transition-colors hover:bg-edge hover:text-ink"
        >
          {tSidebar("swipeActions.archive")}
        </button>
        <button
          type="button"
          tabIndex={actionsRevealed ? 0 : -1}
          onClick={onRequestDelete}
          className="flex h-[calc(100%-8px)] shrink-0 items-center whitespace-nowrap rounded border border-status-danger-border bg-status-danger-bg px-2 text-[11px] font-medium text-status-danger-ink transition-colors hover:bg-status-danger-border"
        >
          {tSidebar("swipeActions.delete")}
        </button>
        <button
          type="button"
          tabIndex={actionsRevealed ? 0 : -1}
          onClick={() => {
            void editThread(conversation, { pinned: !conversation.pinned });
            onCloseSwipe();
          }}
          className={`flex h-[calc(100%-8px)] shrink-0 items-center whitespace-nowrap rounded px-2 text-[11px] font-medium transition-colors ${
            conversation.pinned
              ? "bg-accent text-on-accent hover:bg-accent-hover"
              : "border border-accent-soft-border bg-accent-soft text-accent-ink hover:bg-accent hover:text-on-accent"
          }`}
        >
          {conversation.pinned
            ? tSidebar("swipeActions.unpin")
            : tSidebar("swipeActions.pin")}
        </button>
      </div>

      {/* Physically sliding foreground conversation row */}
      <div
        onPointerDown={handlePointerDown}
        style={{
          touchAction: "pan-y",
          transform: `translate3d(${currentTranslateX}px, 0, 0)`,
          transition: isDragging
            ? "none"
            : "transform 240ms cubic-bezier(0.22, 1, 0.36, 1)",
          userSelect: isDragging ? "none" : undefined,
        }}
        className={`relative z-10 rounded-md border ${
          isSelected
            ? "border-accent bg-card"
            : "border-transparent bg-canvas group-hover:bg-canvas-muted"
        }`}
      >
        <div className="flex items-start gap-1.5 px-2.5 pt-2.5 pb-1">
          <Link
            href={`/?conversation=${conversation.id}`}
            draggable={false}
            onDragStart={preventNativeLinkDrag}
            onClick={handleLinkClick}
            className="min-w-0 flex-1 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <p className="truncate text-[13.5px] font-normal leading-snug text-ink">
              {title}
            </p>
          </Link>

          {conversation.pinned && (
            <span
              className="inline-flex h-4 w-4 shrink-0 items-center justify-center text-ink-muted"
              aria-label={tSidebar("pinnedTag")}
              title={tSidebar("pinnedTag")}
            >
              <svg
                aria-hidden="true"
                viewBox="0 0 24 24"
                fill="currentColor"
                className="h-3.5 w-3.5"
              >
                <path d="M16 3H8a1 1 0 0 0-.8 1.6l2.3 3.07v4.08l-2.2 3.3A1 1 0 0 0 8.13 16H11v5a1 1 0 0 0 2 0v-5h2.87a1 1 0 0 0 .83-1.55l-2.2-3.3V7.67l2.3-3.07A1 1 0 0 0 16 3Z" />
              </svg>
            </span>
          )}

          <button
            type="button"
            onClick={(event) => {
              event.preventDefault();
              event.stopPropagation();
              if (isSwipeOpen) {
                onCloseSwipe();
              } else {
                setTrayWidth(measureTrayWidth());
                onOpenSwipe();
              }
            }}
            aria-expanded={isSwipeOpen}
            aria-label={tSidebar("swipeActions.toggleLabel")}
            title={tSidebar("swipeActions.toggleLabel")}
            className={`shrink-0 rounded px-1.5 py-0.5 text-[11px] leading-none text-ink-muted transition-opacity hover:bg-edge hover:text-ink focus:opacity-100 ${
              isSwipeOpen
                ? "bg-edge text-ink opacity-100"
                : "opacity-100 sm:opacity-0 sm:group-hover:opacity-100 sm:group-focus-within:opacity-100"
            }`}
          >
            ···
          </button>
        </div>

        <Link
          href={`/?conversation=${conversation.id}`}
          draggable={false}
          onDragStart={preventNativeLinkDrag}
          onClick={handleLinkClick}
          className="flex items-center justify-between gap-3 px-2.5 pb-2.5 text-[11.5px] font-normal leading-tight text-ink-muted focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          <span className="truncate">{department}</span>
          <span className="shrink-0">{timeLabel}</span>
        </Link>
      </div>
    </div>
  );
}

export function ChatSidebar({
  activeNavId = "home",
  activeConversationId = null,
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onMobileClose,
  onDeferredNavClick,
}: ChatSidebarProps) {
  const tSidebar = useTranslations("sidebar");
  const tNav = useTranslations("navigation");
  const tCommon = useTranslations("common");
  const pathname = usePathname();
  const router = useRouter();
  const newThread = () => router.push("/?new=" + crypto.randomUUID());
  const conversations = useLive().session.conversations;
  const [openSwipeKey, setOpenSwipeKey] = useState<string | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const activeConversations = conversations.filter((c) => !c.archived);
  const pinnedConversations = activeConversations.filter((c) => c.pinned);
  const latestUnpinnedConversations = activeConversations
    .filter((c) => !c.pinned)
    .slice(0, MAX_RECENT_CONVERSATIONS);

  const visibleConversations = [
    ...pinnedConversations,
    ...latestUnpinnedConversations,
  ].slice(0, MAX_RECENT_CONVERSATIONS);

  const isHistoryPage = pathname === "/history";

  const renderExpandedNavItem = (item: NavItemConfig, isMobile: boolean) => {
    const isActive = item.id === activeNavId;
    const label = tNav(`items.${item.labelKey}`);
    const purpose = tNav(`purposes.${item.purposeKey}`);

    const className = `flex w-full items-center justify-between gap-2.5 rounded-lg px-2.5 py-2 text-left text-[13.5px] transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
      isActive
        ? "bg-accent-soft font-medium text-accent-ink"
        : "text-ink-secondary hover:bg-canvas-muted hover:text-ink"
    }`;

    if (item.implemented) {
      return (
        <Link
          key={item.id}
          href={item.href}
          aria-current={isActive ? "page" : undefined}
          onClick={() => {
            setOpenSwipeKey(null);
            setConfirmDeleteId(null);
            if (isMobile) onMobileClose();
          }}
          className={className}
        >
          <span className="min-w-0">
            <span className="block truncate">{label}</span>
            {isActive && (
              <span
                className={`mt-0.5 block truncate text-[11px] font-normal ${
                  isActive ? "text-accent-ink" : "text-ink-muted"
                }`}
              >
                {purpose}
              </span>
            )}
          </span>
          {isActive && (
            <span
              aria-hidden="true"
              className="h-1.5 w-1.5 shrink-0 rounded-full bg-accent"
            />
          )}
        </Link>
      );
    }

    return (
      <button
        key={item.id}
        type="button"
        onClick={() => {
          onDeferredNavClick(item);
          if (isMobile) onMobileClose();
        }}
        className={className}
      >
        <span>{label}</span>
      </button>
    );
  };

  const renderCollapsedNavItem = (item: NavItemConfig) => {
    const isActive = item.id === activeNavId;
    const label = tNav(`items.${item.labelKey}`);

    const className = `flex h-9 w-9 items-center justify-center rounded-lg transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
      isActive
        ? "bg-accent-soft text-accent-ink"
        : "text-ink-secondary hover:bg-canvas-muted hover:text-ink"
    }`;

    if (item.implemented) {
      return (
        <Link
          key={item.id}
          href={item.href}
          aria-label={label}
          title={label}
          aria-current={isActive ? "page" : undefined}
          className={className}
        >
          <SidebarNavGlyph id={item.id} />
        </Link>
      );
    }

    return (
      <button
        key={item.id}
        type="button"
        aria-label={label}
        title={label}
        onClick={() => onDeferredNavClick(item)}
        className={className}
      >
        <SidebarNavGlyph id={item.id} />
      </button>
    );
  };

  const sidebarContent = (isMobile: boolean) => (
    <div className="flex h-full min-h-0 flex-col">
      {isMobile && (
        <div className="flex shrink-0 items-center justify-between gap-2 px-3 pt-4 pb-2">
          <Link
            href="/"
            onClick={onMobileClose}
            className="flex min-w-0 items-center gap-2 text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded-lg"
          >
            <SamvayLogo size={28} />
            <span className="truncate text-sm font-semibold tracking-wider text-ink">
              {tCommon("brand.name")}
            </span>
          </Link>
          <button
            type="button"
            onClick={onMobileClose}
            className="rounded border border-edge bg-card px-2 py-1 text-[11px] font-medium text-ink-secondary hover:text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {tSidebar("closeMenu")}
          </button>
        </div>
      )}

      {/* MIDDLE — Permanently visible primary navigation */}
      <nav
        aria-label="Primary navigation"
        className="shrink-0 space-y-0.5 px-3 pt-2.5 pb-2"
      >
        {TOP_NAVIGATION_ITEMS.map((item) =>
          renderExpandedNavItem(item, isMobile),
        )}
      </nav>

      {/* BOTTOM — Conversations section moved closer to navigation */}
      <div className="shrink-0 px-3 pt-1.5 pb-2">
        <div className="mb-2 flex items-center justify-between gap-2 px-1">
          <span className="text-[11.5px] font-bold uppercase tracking-wider text-ink-secondary">
            {tSidebar("title")}
          </span>
          {!isMobile && (
            <button
              type="button"
              onClick={() => {
                setOpenSwipeKey(null);
                setConfirmDeleteId(null);
                onToggleCollapse();
              }}
              className="rounded px-1.5 py-0.5 text-[11px] font-normal text-ink-muted hover:bg-canvas-muted hover:text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {tSidebar("collapse")}
            </button>
          )}
        </div>

        <Link
          href="/?new=1"
          onClick={(e) => {
            e.preventDefault();
            newThread();
            setOpenSwipeKey(null);
            setConfirmDeleteId(null);
            if (isMobile) onMobileClose();
          }}
          className="inline-flex w-full items-center gap-1.5 rounded-md px-1.5 py-1 text-left text-[13px] font-medium text-accent-ink transition-colors hover:bg-accent-soft hover:text-accent-ink-hover focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          <span aria-hidden="true" className="text-sm leading-none">
            +
          </span>
          <span>{tSidebar("newConversation")}</span>
        </Link>
      </div>

      {/* Scrollable conversation history below top controls */}
      <div className="min-h-0 flex-1 overflow-y-auto overflow-x-hidden px-3 pt-1.5 pb-4">
        <section aria-labelledby="recent-heading">
          <h2
            id="recent-heading"
            className="mb-2 px-2.5 text-[11.5px] font-bold uppercase tracking-wider text-ink-secondary"
          >
            {tSidebar("recentHeading")}
          </h2>

          {visibleConversations.length === 0 ? (
            <p className="px-2.5 py-2 text-xs text-ink-muted">
              {tSidebar("emptyRecent")}
            </p>
          ) : (
            <div className="space-y-2">
              {visibleConversations.map((conv) => {
                const rowKey = `${isMobile ? "mobile" : "desktop"}:${conv.id}`;
                return (
                  <ConversationListItem
                    key={conv.id}
                    conversation={conv}
                    isSelected={activeConversationId === conv.id}
                    isSwipeOpen={openSwipeKey === rowKey}
                    isConfirmingDelete={confirmDeleteId === conv.id}
                    onOpenSwipe={() => {
                      setConfirmDeleteId(null);
                      setOpenSwipeKey(rowKey);
                    }}
                    onCloseSwipe={() =>
                      setOpenSwipeKey((prev) => (prev === rowKey ? null : prev))
                    }
                    onRequestDelete={() => {
                      setOpenSwipeKey(null);
                      setConfirmDeleteId(conv.id);
                    }}
                    onConfirmDelete={() => {
                      void removeThread(conv.id);
                      setConfirmDeleteId(null);
                      setOpenSwipeKey(null);
                    }}
                    onCancelDelete={() => setConfirmDeleteId(null)}
                    onNavigate={() => {
                      setOpenSwipeKey(null);
                      setConfirmDeleteId(null);
                      if (isMobile) onMobileClose();
                    }}
                  />
                );
              })}
            </div>
          )}
        </section>
      </div>

      <div className="shrink-0 border-t border-edge px-3 py-3">
        <Link
          href="/history"
          onClick={() => {
            setOpenSwipeKey(null);
            setConfirmDeleteId(null);
            if (isMobile) onMobileClose();
          }}
          aria-current={isHistoryPage ? "page" : undefined}
          className={`block w-full rounded-md px-2.5 py-1.5 text-left text-[11px] font-semibold uppercase tracking-wider transition-colors ${
            isHistoryPage
              ? "border border-edge-strong bg-card text-ink"
              : "text-ink-secondary hover:bg-canvas-muted hover:text-ink"
          }`}
        >
          {tSidebar("seeMore")}
        </Link>
      </div>
    </div>
  );

  return (
    <>
      <div
        className={`samvay-sidebar hidden lg:sticky lg:top-0 lg:z-20 lg:-mt-16 lg:flex lg:h-svh lg:shrink-0 lg:self-start lg:flex-col border-r border-edge overflow-hidden transition-[width] duration-300 ease-out ${
          collapsed
            ? "lg:w-14 lg:items-center lg:justify-between lg:pt-20 lg:pb-3"
            : "lg:w-72 lg:pt-16"
        }`}
      >
        {collapsed ? (
          <>
            <nav
              aria-label="Primary navigation"
              className="flex flex-col items-center gap-1"
            >
              {TOP_NAVIGATION_ITEMS.map((item) => renderCollapsedNavItem(item))}
            </nav>

            <div className="flex flex-col items-center gap-1.5 pt-2">
              <Link
                href="/?new=1"
                onClick={(e) => {
                  e.preventDefault();
                  newThread();
                }}
                aria-label={tSidebar("newConversation")}
                title={tSidebar("newConversation")}
                className="flex h-9 w-9 items-center justify-center rounded-lg border border-edge-strong bg-card text-sm font-medium text-ink transition-colors hover:bg-canvas-muted focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                +
              </Link>
              <Link
                href="/history"
                aria-label={tSidebar("seeMore")}
                title={tSidebar("seeMore")}
                aria-current={isHistoryPage ? "page" : undefined}
                className={`flex h-9 w-9 items-center justify-center rounded-lg transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                  isHistoryPage
                    ? "bg-accent-soft text-accent-ink"
                    : "text-ink-secondary hover:bg-canvas-muted hover:text-ink"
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
                  className="h-4 w-4"
                >
                  <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
                </svg>
              </Link>
              <button
                type="button"
                onClick={onToggleCollapse}
                aria-label={tSidebar("expand")}
                title={tSidebar("expand")}
                className="flex h-8 w-9 items-center justify-center rounded-lg border border-edge bg-card text-[11px] font-medium text-ink-secondary transition-colors hover:border-edge-strong hover:text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                ›
              </button>
            </div>
          </>
        ) : (
          sidebarContent(false)
        )}
      </div>

      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 flex lg:hidden"
          role="dialog"
          aria-modal="true"
          aria-label={tSidebar("title")}
        >
          <div className="fixed inset-0 bg-backdrop" onClick={onMobileClose} />
          <aside className="samvay-sidebar relative z-10 flex h-full w-72 max-w-[85vw] flex-col border-r border-edge">
            {sidebarContent(true)}
          </aside>
        </div>
      )}
    </>
  );
}
