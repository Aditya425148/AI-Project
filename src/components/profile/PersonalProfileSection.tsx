"use client";

import { useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { useTranslations } from "next-intl";
import { useLocaleSwitcher } from "@/components/providers/LocaleProvider";
import type { UserPersonalProfile } from "@/config/userProfile";
import { SUPPORTED_LOCALES, type AppLocale } from "@/i18n/types";
import { formatUtcDate } from "@/lib/formatters";
import {
  getInitialsFromName,
  updatePersonalProfile,
} from "@/lib/userProfileStore";

const MAX_AVATAR_BYTES = 2 * 1024 * 1024;

interface PersonalProfileSectionProps {
  personal: UserPersonalProfile;
}

export function PersonalProfileSection({
  personal,
}: PersonalProfileSectionProps) {
  const tProfile = useTranslations("profile");
  const tNav = useTranslations("navigation");
  const tCommon = useTranslations("common");
  const { locale, setLocale } = useLocaleSwitcher();

  const resolvedName = personal.full_name ?? tNav("profile.name");
  const resolvedInitials = personal.full_name
    ? getInitialsFromName(personal.full_name)
    : tNav("profile.initials");

  const [editing, setEditing] = useState(false);
  const [nameDraft, setNameDraft] = useState(resolvedName);
  const [emailDraft, setEmailDraft] = useState(personal.email);
  const [phoneDraft, setPhoneDraft] = useState(personal.phone);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState(false);
  const [photoError, setPhotoError] = useState(false);

  const photoInputRef = useRef<HTMLInputElement>(null);

  function handlePhotoSelected(event: ChangeEvent<HTMLInputElement>) {
    setPhotoError(false);
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;

    const validType =
      file.type === "image/png" ||
      file.type === "image/jpeg" ||
      /\.(png|jpg|jpeg)$/i.test(file.name);

    if (!validType || file.size > MAX_AVATAR_BYTES) {
      setPhotoError(true);
      return;
    }

    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") {
        updatePersonalProfile({ avatar_data_url: reader.result });
        setSavedNotice(true);
      }
    };
    reader.readAsDataURL(file);
  }

  function handleStartEdit() {
    setNameDraft(resolvedName);
    setEmailDraft(personal.email);
    setPhoneDraft(personal.phone);
    setErrorMsg(null);
    setSavedNotice(false);
    setEditing(true);
  }

  function handleSave(event: FormEvent) {
    event.preventDefault();
    const trimmedName = nameDraft.trim();
    const trimmedEmail = emailDraft.trim();
    if (!trimmedName || !trimmedEmail) {
      setErrorMsg(tProfile("personal.validationRequired"));
      return;
    }

    updatePersonalProfile({
      full_name: trimmedName,
      email: trimmedEmail,
      phone: phoneDraft.trim(),
    });
    setErrorMsg(null);
    setEditing(false);
    setSavedNotice(true);
  }

  return (
    <section
      id="section-personal"
      aria-labelledby="personal-profile-heading"
      className="space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2
          id="personal-profile-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tProfile("personal.heading")}
        </h2>

        {!editing && (
          <button
            type="button"
            onClick={handleStartEdit}
            className="rounded-md border border-edge bg-card px-3 py-1.5 text-xs font-medium text-ink hover:border-edge-strong hover:bg-canvas"
          >
            {tProfile("personal.editButton")}
          </button>
        )}
      </div>

      <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-6 space-y-6">
        {savedNotice && (
          <p className="rounded border border-status-success-border bg-status-success-bg px-3.5 py-2 text-xs text-status-success-ink">
            {tProfile("personal.savedNotice")}
          </p>
        )}

        {/* Avatar row */}
        <div className="flex flex-col gap-4 border-b border-canvas-muted pb-6 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-4">
            {personal.avatar_data_url ? (
              <div
                role="img"
                aria-label={resolvedName}
                className="h-14 w-14 shrink-0 rounded-full border border-edge bg-cover bg-center"
                style={{ backgroundImage: `url(${personal.avatar_data_url})` }}
              />
            ) : (
              <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full border border-edge bg-canvas-muted text-base font-semibold text-ink">
                {resolvedInitials}
              </div>
            )}

            <div>
              <p className="text-xs font-medium text-ink">
                {tProfile("personal.avatarLabel")}
              </p>
              <p className="mt-0.5 text-[11px] text-ink-muted">
                {tProfile("personal.photoHint")}
              </p>
              {photoError && (
                <p className="mt-1 text-[11px] text-status-danger-ink">
                  {tProfile("personal.photoInvalidError")}
                </p>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <input
              ref={photoInputRef}
              type="file"
              accept=".png,.jpg,.jpeg,image/png,image/jpeg"
              onChange={handlePhotoSelected}
              className="hidden"
              aria-hidden="true"
              tabIndex={-1}
            />
            <button
              type="button"
              onClick={() => photoInputRef.current?.click()}
              className="rounded border border-edge-strong bg-canvas px-3 py-1.5 text-xs font-medium text-ink hover:bg-canvas-muted"
            >
              {tProfile("personal.uploadPhoto")}
            </button>
            {personal.avatar_data_url && (
              <button
                type="button"
                onClick={() => {
                  updatePersonalProfile({ avatar_data_url: null });
                  setSavedNotice(true);
                }}
                className="rounded border border-edge bg-card px-3 py-1.5 text-xs text-ink-secondary hover:text-ink"
              >
                {tProfile("personal.removePhoto")}
              </button>
            )}
          </div>
        </div>

        {editing ? (
          <form onSubmit={handleSave} className="space-y-4">
            {errorMsg && (
              <p className="rounded border border-status-danger-border bg-status-danger-bg px-3.5 py-2 text-xs text-status-danger-ink">
                {errorMsg}
              </p>
            )}

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-ink-secondary">
                  {tProfile("personal.fullNameLabel")}
                </label>
                <input
                  type="text"
                  value={nameDraft}
                  onChange={(e) => setNameDraft(e.target.value)}
                  className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-ink-secondary">
                  {tProfile("personal.emailLabel")}
                </label>
                <input
                  type="email"
                  value={emailDraft}
                  onChange={(e) => setEmailDraft(e.target.value)}
                  className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-ink-secondary">
                  {tProfile("personal.phoneLabel")}
                </label>
                <input
                  type="text"
                  value={phoneDraft}
                  onChange={(e) => setPhoneDraft(e.target.value)}
                  className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-ink-secondary">
                  {tProfile("personal.preferredLanguageLabel")}
                </label>
                <select
                  value={locale}
                  onChange={(e) => setLocale(e.target.value as AppLocale)}
                  className="mt-1.5 w-full rounded-md border border-edge bg-card px-3 py-2 text-sm text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
                >
                  {SUPPORTED_LOCALES.map((loc) => (
                    <option key={loc} value={loc}>
                      {tNav(`language.${loc}`)}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="flex items-center justify-end gap-2 border-t border-canvas-muted pt-4">
              <button
                type="button"
                onClick={() => {
                  setEditing(false);
                  setErrorMsg(null);
                }}
                className="rounded-md border border-edge bg-card px-3.5 py-2 text-xs font-medium text-ink-secondary"
              >
                {tCommon("actions.cancel")}
              </button>
              <button
                type="submit"
                className="rounded-md bg-btn-solid px-4 py-2 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
              >
                {tProfile("personal.saveButton")}
              </button>
            </div>
          </form>
        ) : (
          <dl className="grid grid-cols-1 gap-5 text-xs sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <dt className="font-medium text-ink-muted">
                {tProfile("personal.fullNameLabel")}
              </dt>
              <dd className="mt-1 text-sm font-medium text-ink">
                {resolvedName}
              </dd>
            </div>

            <div>
              <dt className="font-medium text-ink-muted">
                {tProfile("personal.emailLabel")}
              </dt>
              <dd className="mt-1 text-sm text-ink">{personal.email}</dd>
            </div>

            <div>
              <dt className="font-medium text-ink-muted">
                {tProfile("personal.phoneLabel")}
              </dt>
              <dd className="mt-1 text-sm text-ink">
                {personal.phone || tNav("profile.role")}
              </dd>
            </div>

            <div>
              <dt className="font-medium text-ink-muted">
                {tProfile("personal.preferredLanguageLabel")}
              </dt>
              <dd className="mt-1 text-sm text-ink">
                {tNav(`language.${locale}`)}
              </dd>
            </div>

            <div>
              <dt className="font-medium text-ink-muted">
                {tProfile("personal.accountCreatedLabel")}
              </dt>
              <dd className="mt-1 font-mono text-xs text-ink">
                {formatUtcDate(personal.created_at)}
              </dd>
            </div>
          </dl>
        )}
      </div>
    </section>
  );
}
