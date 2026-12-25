"use client";

import { useState, type FormEvent } from "react";
import { useTranslations } from "next-intl";
import {
  MOCK_ACTIVE_SESSIONS,
  MOCK_LOGIN_ACTIVITY,
  type UserSecurityPreferences,
} from "@/config/userProfile";
import { formatUtcDateTime } from "@/lib/formatters";
import { updateSecurityPreferences } from "@/lib/userProfileStore";

interface AccountSecuritySectionProps {
  security: UserSecurityPreferences;
}

export function AccountSecuritySection({
  security,
}: AccountSecuritySectionProps) {
  const tProfile = useTranslations("profile");
  const tCommon = useTranslations("common");

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [passwordFeedback, setPasswordFeedback] = useState<{
    kind: "error" | "notice";
    message: string;
  } | null>(null);

  const [sessionNotice, setSessionNotice] = useState(false);
  const [signOutNotice, setSignOutNotice] = useState(false);
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);
  const [deleteStagedNotice, setDeleteStagedNotice] = useState(false);

  function handlePasswordSubmit(event: FormEvent) {
    event.preventDefault();
    if (!currentPassword.trim() || newPassword.length < 8) {
      setPasswordFeedback({
        kind: "error",
        message: tProfile("security.passwordLengthError"),
      });
      return;
    }
    if (newPassword !== confirmPassword) {
      setPasswordFeedback({
        kind: "error",
        message: tProfile("security.passwordMismatchError"),
      });
      return;
    }

    setCurrentPassword("");
    setNewPassword("");
    setConfirmPassword("");
    setPasswordFeedback({
      kind: "notice",
      message: tProfile("security.passwordSimulatedNotice"),
    });
  }

  return (
    <section
      id="section-security"
      aria-labelledby="security-heading"
      className="space-y-6"
    >
      <div>
        <h2
          id="security-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tProfile("security.heading")}
        </h2>
        <p className="mt-2 rounded-md border border-edge bg-canvas-muted px-4 py-2.5 text-xs text-ink-secondary">
          {tProfile("security.placeholderBanner")}
        </p>
      </div>

      {/* Password & Security Settings */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <form
          onSubmit={handlePasswordSubmit}
          className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5 space-y-4"
        >
          <h3 className="text-sm font-semibold text-ink">
            {tProfile("security.passwordHeading")}
          </h3>

          {passwordFeedback && (
            <p
              className={`rounded border px-3 py-2 text-xs ${
                passwordFeedback.kind === "error"
                  ? "border-status-danger-border bg-status-danger-bg text-status-danger-ink"
                  : "border-status-warning-border bg-status-warning-bg text-status-warning-ink"
              }`}
            >
              {passwordFeedback.message}
            </p>
          )}

          <div>
            <label className="block text-xs font-medium text-ink-secondary">
              {tProfile("security.currentPasswordLabel")}
            </label>
            <input
              type="password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              className="mt-1 w-full rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-ink-secondary">
              {tProfile("security.newPasswordLabel")}
            </label>
            <input
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="mt-1 w-full rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-ink-secondary">
              {tProfile("security.confirmPasswordLabel")}
            </label>
            <input
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="mt-1 w-full rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
            />
          </div>

          <button
            type="submit"
            className="rounded-md bg-btn-solid px-4 py-2 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
          >
            {tProfile("security.updatePasswordButton")}
          </button>
        </form>

        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5 space-y-5">
          <h3 className="text-sm font-semibold text-ink">
            {tProfile("security.settingsHeading")}
          </h3>

          <label className="flex cursor-pointer items-start gap-3 text-xs">
            <input
              type="checkbox"
              checked={security.two_factor_enabled}
              onChange={(e) =>
                updateSecurityPreferences({
                  two_factor_enabled: e.target.checked,
                })
              }
              className="mt-0.5 h-3.5 w-3.5 accent-accent"
            />
            <div>
              <p className="font-medium text-ink">
                {tProfile("security.twoFactorLabel")}
              </p>
              <p className="mt-0.5 text-ink-secondary">
                {tProfile("security.twoFactorDescription")}
              </p>
            </div>
          </label>

          <div>
            <label className="block text-xs font-medium text-ink-secondary">
              {tProfile("security.sessionTimeoutLabel")}
            </label>
            <select
              value={security.session_timeout_minutes}
              onChange={(e) =>
                updateSecurityPreferences({
                  session_timeout_minutes: e.target.value as "30" | "60" | "240",
                })
              }
              className="mt-1.5 w-full rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
            >
              <option value="30">{tProfile("security.timeout30")}</option>
              <option value="60">{tProfile("security.timeout60")}</option>
              <option value="240">{tProfile("security.timeout240")}</option>
            </select>
          </div>
        </div>
      </div>

      {/* Active Sessions */}
      <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5 space-y-4">
        <h3 className="text-sm font-semibold text-ink">
          {tProfile("security.sessionsHeading")}
        </h3>

        {sessionNotice && (
          <p className="rounded border border-status-warning-border bg-status-warning-bg px-3.5 py-2 text-xs text-status-warning-ink">
            {tProfile("security.sessionRevokeNotice")}
          </p>
        )}

        <ul className="divide-y divide-canvas-muted">
          {MOCK_ACTIVE_SESSIONS.map((sess) => (
            <li
              key={sess.id}
              className="flex flex-col gap-2 py-3 first:pt-1 last:pb-1 sm:flex-row sm:items-center sm:justify-between text-xs"
            >
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-medium text-ink">
                    {tProfile(`security.devices.${sess.device_key}`)}
                  </span>
                  {sess.is_current && (
                    <span className="rounded border border-status-success-border bg-status-success-bg px-2 py-0.5 text-[11px] font-medium text-status-success-ink">
                      {tProfile("security.currentSessionTag")}
                    </span>
                  )}
                </div>
                <p className="mt-0.5 text-ink-muted">
                  {sess.location} · {formatUtcDateTime(sess.last_active)}
                </p>
              </div>

              {!sess.is_current && (
                <button
                  type="button"
                  onClick={() => setSessionNotice(true)}
                  className="w-fit rounded border border-edge bg-canvas px-3 py-1 text-xs font-medium text-ink-secondary hover:text-ink"
                >
                  {tProfile("security.revokeSessionButton")}
                </button>
              )}
            </li>
          ))}
        </ul>
      </div>

      {/* Login Activity */}
      <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5 space-y-4">
        <h3 className="text-sm font-semibold text-ink">
          {tProfile("security.loginActivityHeading")}
        </h3>

        <div className="overflow-x-auto rounded border border-edge">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-edge bg-canvas text-ink-muted">
                <th className="px-4 py-2.5 font-medium">
                  {tProfile("security.loginColumns.timestamp")}
                </th>
                <th className="px-4 py-2.5 font-medium">
                  {tProfile("security.loginColumns.method")}
                </th>
                <th className="px-4 py-2.5 font-medium">
                  {tProfile("security.loginColumns.location")}
                </th>
                <th className="px-4 py-2.5 font-medium">
                  {tProfile("security.loginColumns.status")}
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-canvas-muted">
              {MOCK_LOGIN_ACTIVITY.map((log) => (
                <tr key={log.id}>
                  <td className="px-4 py-2.5 font-mono text-[11px] text-ink">
                    {formatUtcDateTime(log.timestamp)}
                  </td>
                  <td className="px-4 py-2.5 text-ink-secondary">
                    {tProfile(`security.loginMethods.${log.method_key}`)}
                  </td>
                  <td className="px-4 py-2.5 text-ink-secondary">{log.location}</td>
                  <td className="px-4 py-2.5 text-ink-secondary">
                    {tProfile(`security.loginStatuses.${log.status_key}`)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Sign out & Delete Account */}
      <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5 space-y-4">
        <h3 className="text-sm font-semibold text-ink">
          {tProfile("security.accountActionsHeading")}
        </h3>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => setSignOutNotice(true)}
            className="rounded-md border border-edge-strong bg-canvas px-3.5 py-2 text-xs font-medium text-ink hover:bg-canvas-muted"
          >
            {tProfile("security.signOutButton")}
          </button>
          <button
            type="button"
            onClick={() => {
              setDeleteStagedNotice(false);
              setConfirmDeleteOpen((prev) => !prev);
            }}
            className="rounded-md border border-status-danger-border bg-status-danger-bg px-3.5 py-2 text-xs font-medium text-status-danger-ink"
          >
            {tProfile("security.deleteAccountButton")}
          </button>
        </div>

        {signOutNotice && (
          <p className="rounded border border-edge bg-canvas px-3.5 py-2 text-xs text-ink-secondary">
            {tProfile("security.signOutNotice")}
          </p>
        )}

        {confirmDeleteOpen && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded border border-status-danger-border bg-status-danger-bg px-4 py-3">
            <span className="text-xs text-status-danger-ink">
              {tProfile("security.deleteConfirmPrompt")}
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  setConfirmDeleteOpen(false);
                  setDeleteStagedNotice(true);
                }}
                className="rounded bg-status-danger-solid px-3 py-1 text-xs font-medium text-on-accent"
              >
                {tProfile("security.confirmDeleteButton")}
              </button>
              <button
                type="button"
                onClick={() => setConfirmDeleteOpen(false)}
                className="rounded border border-edge bg-card px-3 py-1 text-xs text-ink-secondary"
              >
                {tCommon("actions.cancel")}
              </button>
            </div>
          </div>
        )}

        {deleteStagedNotice && (
          <p className="rounded border border-status-warning-border bg-status-warning-bg px-3.5 py-2 text-xs text-status-warning-ink">
            {tProfile("security.deleteStagedNotice")}
          </p>
        )}
      </div>
    </section>
  );
}
