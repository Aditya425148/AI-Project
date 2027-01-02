"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import {
  BUSINESS_CATEGORIES,
  type BusinessCategoryId,
} from "@/config/categories";

interface BusinessCategorySelectorProps {
  selectedCategoryId: BusinessCategoryId | null;
  onSelectCategory: (categoryId: BusinessCategoryId | null) => void;
  businessDescription: string;
  onChangeBusinessDescription: (value: string) => void;
  compact?: boolean;
  compactLabel?: string;
}

export function BusinessCategorySelector({
  selectedCategoryId,
  onSelectCategory,
  businessDescription,
  onChangeBusinessDescription,
  compact = false,
  compactLabel,
}: BusinessCategorySelectorProps) {
  const tCategories = useTranslations("categories");
  const tCommon = useTranslations("common");

  const [popoverOpen, setPopoverOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [showDescriptionInput, setShowDescriptionInput] = useState(false);

  const containerRef = useRef<HTMLDivElement>(null);
  const listboxId = useId();
  const descriptionInputId = useId();

  useEffect(() => {
    if (!popoverOpen) return;

    function handleOutsideClick(event: MouseEvent) {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setPopoverOpen(false);
      }
    }

    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setPopoverOpen(false);
      }
    }

    document.addEventListener("mousedown", handleOutsideClick);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleOutsideClick);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [popoverOpen]);

  const selectedCategory = selectedCategoryId
    ? BUSINESS_CATEGORIES.find((cat) => cat.id === selectedCategoryId) ?? null
    : null;

  const selectedLabel = selectedCategory
    ? tCategories(`items.${selectedCategory.translationKey}`)
    : tCategories("sectionLabel");

  const filteredCategories = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    if (!query) return BUSINESS_CATEGORIES;
    return BUSINESS_CATEGORIES.filter((cat) => {
      const label = tCategories(`items.${cat.translationKey}`).toLowerCase();
      return label.includes(query) || cat.id.replace(/-/g, " ").includes(query);
    });
  }, [searchQuery, tCategories]);

  const isDescriptionVisible =
    showDescriptionInput ||
    selectedCategoryId === "other" ||
    businessDescription.trim().length > 0;

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setPopoverOpen((prev) => !prev)}
        aria-expanded={popoverOpen}
        aria-haspopup="dialog"
        aria-label={compact ? tCategories("sectionLabel") : undefined}
        title={compact ? tCategories("sectionLabel") : undefined}
        className={
          compact
            ? `inline-flex items-center gap-1.5 rounded-full px-2 py-2 text-sm transition-colors ${
                selectedCategory || businessDescription.trim().length > 0
                  ? "text-accent-ink"
                  : "text-ink-secondary hover:bg-canvas-muted hover:text-ink"
              }`
            : `inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
                selectedCategory || businessDescription.trim().length > 0
                  ? "border-accent bg-accent-soft text-accent-ink"
                  : "border-edge bg-canvas text-ink-secondary hover:border-edge-strong hover:bg-canvas-muted hover:text-ink"
              }`
        }
      >
        {compact ? (
          <svg
            aria-hidden="true"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.6"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="h-5 w-5 shrink-0"
          >
            <path d="M8 8.5A3.5 3.5 0 0 1 11.5 5h1A3.5 3.5 0 0 1 16 8.5v1a3.5 3.5 0 0 1 2.5 3.35V15a3.5 3.5 0 0 1-3.5 3.5h-6A3.5 3.5 0 0 1 5.5 15v-2.15A3.5 3.5 0 0 1 8 9.5v-1Z" />
            <path d="M8 12h.01M16 12h.01M9 15.5c1.8 1.1 4.2 1.1 6 0" />
          </svg>
        ) : (
          <svg
            aria-hidden="true"
            viewBox="0 0 16 16"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.4"
            className="h-3.5 w-3.5 shrink-0"
          >
            <rect x="2" y="2" width="5" height="5" rx="1" />
            <rect x="9" y="2" width="5" height="5" rx="1" />
            <rect x="2" y="9" width="5" height="5" rx="1" />
            <rect x="9" y="9" width="5" height="5" rx="1" />
          </svg>
        )}
        <span className={compact ? "hidden sm:inline" : "max-w-[160px] truncate"}>
          {compact ? compactLabel : selectedLabel}
        </span>
      </button>

      {popoverOpen && (
        <div
          role="dialog"
          aria-label={tCategories("sectionLabel")}
          className="absolute left-0 top-full z-30 mt-2 w-72 rounded-xl border border-edge bg-card p-3 shadow-[var(--shadow-popover)] sm:w-80"
        >
          <div className="mb-2 flex items-center justify-between gap-2">
            <span className="text-xs font-semibold text-ink">
              {tCategories("sectionLabel")}
            </span>
            {(selectedCategory || businessDescription.trim().length > 0) && (
              <button
                type="button"
                onClick={() => {
                  onSelectCategory(null);
                  onChangeBusinessDescription("");
                  setSearchQuery("");
                  setShowDescriptionInput(false);
                }}
                className="text-[11px] text-ink-muted underline underline-offset-2 hover:text-ink"
              >
                {tCommon("actions.clear")}
              </button>
            )}
          </div>

          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder={tCategories("searchPlaceholder")}
            aria-label={tCategories("searchPlaceholder")}
            className="w-full rounded-md border border-edge bg-canvas px-2.5 py-1.5 text-xs text-ink placeholder:text-ink-muted focus:border-accent focus:bg-card focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          />

          <ul
            id={listboxId}
            role="listbox"
            className="mt-2 max-h-44 overflow-y-auto divide-y divide-canvas-muted"
          >
            {filteredCategories.length === 0 ? (
              <li className="px-2 py-3 text-center text-xs text-ink-muted">
                {tCategories("noResults")}
              </li>
            ) : (
              filteredCategories.map((category) => {
                const label = tCategories(`items.${category.translationKey}`);
                const isSelected = category.id === selectedCategoryId;

                return (
                  <li key={category.id} role="option" aria-selected={isSelected}>
                    <button
                      type="button"
                      onClick={() => {
                        onSelectCategory(category.id);
                        if (category.id === "other") {
                          setShowDescriptionInput(true);
                        } else {
                          setPopoverOpen(false);
                        }
                      }}
                      className={`flex w-full items-center justify-between px-2 py-1.5 text-left text-xs transition-colors ${
                        isSelected
                          ? "bg-accent-soft font-semibold text-accent-ink"
                          : "text-ink-secondary hover:bg-canvas hover:text-ink"
                      }`}
                    >
                      <span>{label}</span>
                      {isSelected && (
                        <span className="text-[11px] text-accent-ink">
                          {tCategories("selectedPrefix")}
                        </span>
                      )}
                    </button>
                  </li>
                );
              })
            )}
          </ul>

          <div className="mt-2.5 border-t border-edge pt-2.5">
            {!isDescriptionVisible ? (
              <button
                type="button"
                onClick={() => setShowDescriptionInput(true)}
                className="text-xs font-medium text-ink-secondary underline underline-offset-2 hover:text-ink"
              >
                + {tCategories("customDescription.toggleAdd")}
              </button>
            ) : (
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <label
                    htmlFor={descriptionInputId}
                    className="text-[11px] font-medium text-ink-secondary"
                  >
                    {tCategories("customDescription.label")}
                  </label>
                  <span className="text-[11px] text-ink-muted">
                    {selectedCategoryId === "other"
                      ? tCategories("customDescription.requiredHint")
                      : tCategories("customDescription.optionalTag")}
                  </span>
                </div>
                <textarea
                  id={descriptionInputId}
                  rows={2}
                  value={businessDescription}
                  onChange={(e) => onChangeBusinessDescription(e.target.value)}
                  placeholder={tCategories("customDescription.placeholder")}
                  className="w-full resize-none rounded-md border border-edge bg-canvas px-2.5 py-1.5 text-xs text-ink placeholder:text-ink-muted focus:border-edge-active focus:bg-card focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                />
                <div className="flex justify-end">
                  <button
                    type="button"
                    onClick={() => setPopoverOpen(false)}
                    className="rounded bg-btn-solid px-2.5 py-1 text-[11px] font-medium text-btn-solid-text"
                  >
                    {tCategories("doneButton")}
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
