"use client";

import { useState, type ReactNode } from "react";
import { useTranslations } from "next-intl";
import type { NavItemConfig } from "@/config/navigation";
import { TopNav } from "./TopNav";
import { ChatSidebar } from "./ChatSidebar";

interface AppShellProps {
  activeNavId?: string;
  activeConversationId?: string | null;
  children: ReactNode;
}

import { SessionGate } from "@/lib/live";
export function AppShell(props: AppShellProps) {
  return (
    <SessionGate>
      <AuthenticatedShell {...props} />
    </SessionGate>
  );
}
function AuthenticatedShell({
  activeNavId = "home",
  activeConversationId = null,
  children,
}: AppShellProps) {
  const tNav = useTranslations("navigation");
  const tCommon = useTranslations("common");

  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [deferredItem, setDeferredItem] = useState<NavItemConfig | null>(null);

  return (
    <div className="relative flex min-h-svh flex-col overflow-x-clip bg-canvas text-ink">
      <div className="relative z-10 flex min-h-svh flex-col">
        <TopNav
          sidebarCollapsed={sidebarCollapsed}
          mobileSidebarOpen={mobileSidebarOpen}
          onToggleDesktopSidebar={() => setSidebarCollapsed((prev) => !prev)}
          onToggleMobileSidebar={() => setMobileSidebarOpen((prev) => !prev)}
        />

        <div className="flex flex-1">
          <ChatSidebar
            activeNavId={activeNavId}
            activeConversationId={activeConversationId}
            collapsed={sidebarCollapsed}
            onToggleCollapse={() => setSidebarCollapsed((prev) => !prev)}
            mobileOpen={mobileSidebarOpen}
            onMobileClose={() => setMobileSidebarOpen(false)}
            onDeferredNavClick={(item) => setDeferredItem(item)}
          />

          <div className="flex min-w-0 flex-1 flex-col">
            {deferredItem && (
              <div className="border-b border-edge bg-canvas-muted px-4 py-2.5 sm:px-8">
                <div className="mx-auto flex max-w-5xl items-center justify-between gap-4 text-xs text-ink-secondary">
                  <span>
                    {tNav("deferredRouteNotice", {
                      section: tNav(`items.${deferredItem.labelKey}`),
                    })}
                  </span>
                  <button
                    type="button"
                    onClick={() => setDeferredItem(null)}
                    className="shrink-0 font-medium text-accent-ink underline underline-offset-2 hover:text-accent-ink-hover"
                  >
                    {tCommon("actions.dismiss")}
                  </button>
                </div>
              </div>
            )}

            <main className="min-w-0 flex-1 overflow-x-clip px-4 pt-3 pb-8 sm:px-8 md:pt-4 md:pb-10">
              <div className="h-full">{children}</div>
            </main>
          </div>
        </div>
      </div>
    </div>
  );
}
