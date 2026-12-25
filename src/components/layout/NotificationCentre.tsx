"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useTranslations } from "next-intl";
import {
  dismissNotification,
  markAllNotificationsRead,
  markNotificationRead,
  useNotificationsStore,
} from "@/lib/notificationsStore";
import {
  formatRelativeNotificationTime,
  NotificationToastCard,
} from "./NotificationToastCard";

const MAX_STACK_VISIBLE = 3;
const STACK_PEEK_STEP_PX = 12;
const EXPANDED_CARD_GAP_PX = 12;
const FALLBACK_CARD_HEIGHT_PX = 148;
const DISMISS_DURATION_MS = 220;
const USER_PROFILE_STORAGE_KEY = "samvay.userProfile.v1";

function checkReducedMotion(): boolean {
  if (typeof window === "undefined") return false;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    return true;
  }
  try {
    const raw = window.localStorage.getItem(USER_PROFILE_STORAGE_KEY);
    if (!raw) return false;
    const parsed = JSON.parse(raw) as {
      preferences?: { accessibility_reduced_motion?: boolean };
    };
    return parsed?.preferences?.accessibility_reduced_motion === true;
  } catch {
    return false;
  }
}

export function NotificationCentre() {
  const tActivity = useTranslations("activity");
  const notifications = useNotificationsStore();

  const [open, setOpen] = useState(false);
  const [filterMode, setFilterMode] = useState<"all" | "unread">("all");
  const [isHovered, setIsHovered] = useState(false);
  const [clickExpanded, setClickExpanded] = useState(false);
  const [dismissingIds, setDismissingIds] = useState<string[]>([]);
  const [cardHeights, setCardHeights] = useState<Record<string, number>>({});
  const [nowMs, setNowMs] = useState<number | null>(null);
  const [reducedMotion, setReducedMotion] = useState(false);

  const containerRef = useRef<HTMLDivElement>(null);
  const cardMeasureRefs = useRef<Record<string, HTMLDivElement | null>>({});
  const dismissTimersRef = useRef<number[]>([]);

  useEffect(() => {
    const interval = window.setInterval(() => setNowMs(Date.now()), 60000);
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const handleMotionChange = () => setReducedMotion(checkReducedMotion());
    mq.addEventListener("change", handleMotionChange);
    return () => {
      window.clearInterval(interval);
      mq.removeEventListener("change", handleMotionChange);
    };
  }, []);

  useEffect(() => {
    return () => {
      for (const timer of dismissTimersRef.current) {
        window.clearTimeout(timer);
      }
      dismissTimersRef.current = [];
    };
  }, []);

  useEffect(() => {
    function handleOutsideClick(event: MouseEvent) {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setOpen(false);
        setIsHovered(false);
        setClickExpanded(false);
      }
    }

    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
        setIsHovered(false);
        setClickExpanded(false);
      }
    }

    document.addEventListener("mousedown", handleOutsideClick);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleOutsideClick);
      document.removeEventListener("keydown", handleEscape);
    };
  }, []);

  const visibleNotifications = useMemo(
    () =>
      notifications
        .filter((n) => !n.dismissed)
        .slice()
        .sort(
          (a, b) =>
            new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
        ),
    [notifications]
  );

  const unreadCount = useMemo(
    () => visibleNotifications.filter((n) => !n.read).length,
    [visibleNotifications]
  );

  const filteredNotifications = useMemo(() => {
    if (filterMode === "unread") {
      return visibleNotifications.filter((n) => !n.read);
    }
    return visibleNotifications;
  }, [visibleNotifications, filterMode]);

  const isExpanded =
    clickExpanded || isHovered || filteredNotifications.length <= 1;

  // Observe rendered card sizes dynamically (initial open, language change, resize)
  useEffect(() => {
    if (!open || filteredNotifications.length === 0) return;

    const updateHeights = () => {
      setCardHeights((prev) => {
        let changed = false;
        const next: Record<string, number> = { ...prev };
        for (const notif of filteredNotifications) {
          const node = cardMeasureRefs.current[notif.id];
          if (!node) continue;
          const measured = Math.ceil(node.getBoundingClientRect().height);
          if (measured > 0 && next[notif.id] !== measured) {
            next[notif.id] = measured;
            changed = true;
          }
        }
        return changed ? next : prev;
      });
    };

    if (typeof ResizeObserver !== "undefined") {
      const observer = new ResizeObserver(updateHeights);
      for (const notif of filteredNotifications) {
        const node = cardMeasureRefs.current[notif.id];
        if (node) observer.observe(node);
      }
      return () => observer.disconnect();
    }

    const frame = window.requestAnimationFrame(updateHeights);
    return () => window.cancelAnimationFrame(frame);
  }, [open, filteredNotifications]);

  const handleDismissCard = useCallback(
    (id: string) => {
      if (reducedMotion) {
        dismissNotification(id);
        return;
      }

      setDismissingIds((prev) => (prev.includes(id) ? prev : [...prev, id]));
      const timer = window.setTimeout(() => {
        dismissNotification(id);
        setDismissingIds((prev) => prev.filter((item) => item !== id));
      }, DISMISS_DURATION_MS);
      dismissTimersRef.current.push(timer);
    },
    [reducedMotion]
  );

  const stackLayout = useMemo(() => {
    const count = filteredNotifications.length;
    if (count === 0) {
      return {
        collapsedHeight: 0,
        expandedHeight: 0,
        expandedOffsets: [] as number[],
      };
    }

    const heights = filteredNotifications.map(
      (n) => cardHeights[n.id] ?? FALLBACK_CARD_HEIGHT_PX
    );

    const topCardHeight = heights[0];
    const stackedVisibleCount = Math.min(count, MAX_STACK_VISIBLE);
    const collapsedHeight =
      topCardHeight + Math.max(0, stackedVisibleCount - 1) * STACK_PEEK_STEP_PX;

    const expandedOffsets: number[] = [];
    let runningY = 0;
    for (let i = 0; i < heights.length; i++) {
      expandedOffsets.push(runningY);
      runningY +=
        heights[i] + (i < heights.length - 1 ? EXPANDED_CARD_GAP_PX : 0);
    }

    return {
      collapsedHeight,
      expandedHeight: runningY,
      expandedOffsets,
    };
  }, [cardHeights, filteredNotifications]);

  const handleClosePanel = () => {
    setOpen(false);
    setIsHovered(false);
    setClickExpanded(false);
  };

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => {
          if (open) {
            handleClosePanel();
          } else {
            setNowMs(Date.now());
            setReducedMotion(checkReducedMotion());
            setOpen(true);
            setIsHovered(false);
            setClickExpanded(false);
          }
        }}
        aria-expanded={open}
        aria-haspopup="dialog"
        aria-label={tActivity("notifications.buttonLabel")}
        title={tActivity("notifications.buttonLabel")}
        className="relative flex h-9 w-9 items-center justify-center rounded-lg border border-edge bg-card/90 text-ink transition-colors hover:border-edge-strong hover:bg-canvas-muted"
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
          <path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" />
          <path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
        </svg>
        {unreadCount > 0 && (
          <span className="absolute -right-1 -top-1 inline-flex min-w-[16px] items-center justify-center rounded-full bg-accent px-1 py-0.2 text-[10px] font-semibold leading-tight text-on-accent">
            {unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div
          role="dialog"
          aria-label={tActivity("notifications.title")}
          className="samvay-toast-stack-enter fixed inset-x-3 top-[4.5rem] z-50 sm:absolute sm:inset-x-auto sm:right-0 sm:top-full sm:mt-2.5 sm:w-[420px]"
        >
          {/* Floating compact header strip */}
          <div className="mb-2.5 rounded-2xl border border-edge bg-card/95 px-4 py-3 shadow-[var(--shadow-popover)] backdrop-blur-md">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <h2 className="text-[15px] font-semibold text-ink">
                  {tActivity("notifications.title")}
                </h2>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[12px] font-medium ${
                    unreadCount > 0
                      ? "bg-accent-soft text-accent-ink"
                      : "bg-canvas-muted text-ink-muted"
                  }`}
                >
                  {unreadCount > 0
                    ? tActivity("notifications.unreadCountLabel", {
                        count: unreadCount,
                      })
                    : tActivity("notifications.allCaughtUpBadge")}
                </span>
              </div>

              {unreadCount > 0 && (
                <button
                  type="button"
                  onClick={() => markAllNotificationsRead()}
                  className="whitespace-nowrap text-[12px] font-medium text-accent-ink transition-colors hover:text-accent-ink-hover"
                >
                  {tActivity("notifications.markAllRead")}
                </button>
              )}
            </div>

            <div className="mt-2.5 flex items-center justify-between gap-2">
              <div className="inline-flex items-center gap-1 rounded-xl bg-canvas-muted p-1">
                <button
                  type="button"
                  onClick={() => setFilterMode("all")}
                  className={`rounded-lg px-2.5 py-1 text-[12px] font-medium transition-colors ${
                    filterMode === "all"
                      ? "bg-card text-ink shadow-[var(--shadow-card)]"
                      : "text-ink-secondary hover:text-ink"
                  }`}
                >
                  {tActivity("notifications.filterAll")} (
                  {visibleNotifications.length})
                </button>
                <button
                  type="button"
                  onClick={() => setFilterMode("unread")}
                  className={`rounded-lg px-2.5 py-1 text-[12px] font-medium transition-colors ${
                    filterMode === "unread"
                      ? "bg-card text-ink shadow-[var(--shadow-card)]"
                      : "text-ink-secondary hover:text-ink"
                  }`}
                >
                  {tActivity("notifications.filterUnread")} ({unreadCount})
                </button>
              </div>

              {filteredNotifications.length > 1 && (
                <button
                  type="button"
                  onClick={() => {
                    setClickExpanded((prev) => !prev);
                    setIsHovered(false);
                  }}
                  aria-expanded={isExpanded}
                  className="whitespace-nowrap rounded-lg px-2.5 py-1 text-[12px] font-medium text-ink-secondary transition-colors hover:bg-canvas-muted hover:text-ink"
                >
                  {isExpanded
                    ? tActivity("notifications.collapseStack")
                    : tActivity("notifications.expandStack", {
                        count: filteredNotifications.length,
                      })}
                </button>
              )}
            </div>
          </div>

          {/* Animated Overlapping Toast Stack */}
          {filteredNotifications.length === 0 ? (
            <div className="rounded-2xl border border-edge bg-card px-5 py-8 text-center shadow-[var(--shadow-popover)]">
              <p className="text-[14px] text-ink-muted">
                {filterMode === "unread"
                  ? tActivity("notifications.emptyUnread")
                  : tActivity("notifications.emptyAll")}
              </p>
            </div>
          ) : (
            <div
              onMouseEnter={() => {
                if (filteredNotifications.length > 1) setIsHovered(true);
              }}
              onMouseLeave={() => setIsHovered(false)}
              className={`pr-0.5 ${
                isExpanded
                  ? "max-h-[64vh] overflow-y-auto overflow-x-hidden pb-2"
                  : "overflow-visible"
              }`}
            >
              <div
                onClick={() => {
                  if (!isExpanded && filteredNotifications.length > 1) {
                    setClickExpanded(true);
                  }
                }}
                style={{
                  height: `${
                    isExpanded
                      ? stackLayout.expandedHeight
                      : stackLayout.collapsedHeight
                  }px`,
                  transition: reducedMotion
                    ? "none"
                    : "height 360ms cubic-bezier(0.22, 1, 0.36, 1)",
                }}
                className={`relative w-full ${
                  !isExpanded && filteredNotifications.length > 1
                    ? "cursor-pointer"
                    : ""
                }`}
              >
                {filteredNotifications.map((notif, index) => {
                  const isVisibleInStack = index < MAX_STACK_VISIBLE;
                  const topOffset = isExpanded
                    ? stackLayout.expandedOffsets[index] ?? 0
                    : isVisibleInStack
                    ? index * STACK_PEEK_STEP_PX
                    : (MAX_STACK_VISIBLE - 1) * STACK_PEEK_STEP_PX;

                  const scale = isExpanded
                    ? 1
                    : isVisibleInStack
                    ? 1 - index * 0.04
                    : 0.9;

                  const opacity = isExpanded
                    ? 1
                    : isVisibleInStack
                    ? 1 - index * 0.05
                    : 0;

                  const topCardHeight =
                    cardHeights[filteredNotifications[0].id] ??
                    FALLBACK_CARD_HEIGHT_PX;

                  const shouldClampToTop = !isExpanded && index > 0;
                  const isInteractive = isExpanded || index === 0;
                  const relativeTimeLabel = formatRelativeNotificationTime(
                    notif.created_at,
                    nowMs,
                    tActivity
                  );

                  return (
                    <div
                      key={notif.id}
                      style={{
                        position: "absolute",
                        top: 0,
                        left: 0,
                        right: 0,
                        zIndex: filteredNotifications.length - index,
                        height: shouldClampToTop ? `${topCardHeight}px` : "auto",
                        overflow: shouldClampToTop ? "hidden" : "visible",
                        transform: `translate3d(0, ${topOffset}px, 0) scale(${scale})`,
                        transformOrigin: "bottom center",
                        opacity,
                        pointerEvents:
                          !isExpanded && !isVisibleInStack ? "none" : "auto",
                        transition: reducedMotion
                          ? "none"
                          : "transform 360ms cubic-bezier(0.22, 1, 0.36, 1), opacity 240ms ease",
                        transitionDelay: reducedMotion
                          ? "0ms"
                          : `${Math.min(index, 6) * 32}ms`,
                      }}
                    >
                      <div
                        ref={(el) => {
                          cardMeasureRefs.current[notif.id] = el;
                        }}
                      >
                        <NotificationToastCard
                          notification={notif}
                          relativeTimeLabel={relativeTimeLabel}
                          isInteractive={isInteractive}
                          isDismissing={dismissingIds.includes(notif.id)}
                          onOpen={(id) => {
                            markNotificationRead(id);
                            handleClosePanel();
                          }}
                          onMarkRead={(id) => markNotificationRead(id)}
                          onDismiss={handleDismissCard}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>

              {!isExpanded && filteredNotifications.length > 1 && (
                <button
                  type="button"
                  onClick={() => setClickExpanded(true)}
                  className="mt-2.5 flex w-full items-center justify-center rounded-xl py-1.5 text-[12px] font-medium text-ink-muted transition-colors hover:text-ink"
                >
                  {tActivity("notifications.stackHint", {
                    count: filteredNotifications.length,
                  })}
                </button>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
