"use client";

import {
  useId,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
} from "react";
import { useTranslations } from "next-intl";
import {
  DOCUMENT_CATEGORIES,
  parseSupportedExtension,
  type DocumentCategory,
} from "@/config/documents";
import { addUploadedDocument } from "@/lib/documentsStore";

const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024;
const MAX_PREVIEW_BYTES = 1_500_000;

interface UploadQueueItem {
  id: string;
  name: string;
  sizeBytes: number;
  category: DocumentCategory;
  progress: number;
  state: "uploading" | "success" | "failed";
  errorKey?: "errorUnsupportedType" | "errorFileTooLarge";
}

export function formatDocumentSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${Math.round(kb)} KB`;
  return `${(kb / 1024).toFixed(1)} MB`;
}

function readFileAsDataUrl(file: File): Promise<string | null> {
  if (file.size > MAX_PREVIEW_BYTES) {
    return Promise.resolve(null);
  }
  return new Promise((resolve) => {
    const reader = new FileReader();
    reader.onload = () => {
      resolve(typeof reader.result === "string" ? reader.result : null);
    };
    reader.onerror = () => resolve(null);
    reader.readAsDataURL(file);
  });
}

interface DocumentUploadZoneProps {
  profileId: string;
}

export function DocumentUploadZone({ profileId }: DocumentUploadZoneProps) {
  const tDocs = useTranslations("documents");
  const tCommon = useTranslations("common");

  const [selectedCategory, setSelectedCategory] = useState<DocumentCategory>(
    "registration_licences"
  );
  const [dragActive, setDragActive] = useState(false);
  const [queue, setQueue] = useState<UploadQueueItem[]>([]);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const categorySelectId = useId();

  async function processFiles(files: File[]) {
    for (const file of files) {
      const queueId = `q-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
      const ext = parseSupportedExtension(file.name, file.type);

      if (!ext) {
        setQueue((prev) => [
          {
            id: queueId,
            name: file.name,
            sizeBytes: file.size,
            category: selectedCategory,
            progress: 0,
            state: "failed",
            errorKey: "errorUnsupportedType",
          },
          ...prev,
        ]);
        continue;
      }

      if (file.size > MAX_FILE_SIZE_BYTES) {
        setQueue((prev) => [
          {
            id: queueId,
            name: file.name,
            sizeBytes: file.size,
            category: selectedCategory,
            progress: 0,
            state: "failed",
            errorKey: "errorFileTooLarge",
          },
          ...prev,
        ]);
        continue;
      }

      const categoryAtStart = selectedCategory;

      setQueue((prev) => [
        {
          id: queueId,
          name: file.name,
          sizeBytes: file.size,
          category: categoryAtStart,
          progress: 35,
          state: "uploading",
        },
        ...prev,
      ]);

      const previewDataUrl = await readFileAsDataUrl(file);

      setQueue((prev) =>
        prev.map((item) =>
          item.id === queueId ? { ...item, progress: 80 } : item
        )
      );

      await new Promise((r) => setTimeout(r, 150));

      addUploadedDocument({
        profileId,
        name: file.name,
        category: categoryAtStart,
        fileType: ext,
        sizeBytes: file.size,
        previewDataUrl,
      });

      setQueue((prev) =>
        prev.map((item) =>
          item.id === queueId
            ? { ...item, progress: 100, state: "success" }
            : item
        )
      );
    }
  }

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const fileList = event.target.files;
    if (!fileList || fileList.length === 0) return;
    void processFiles(Array.from(fileList));
    event.target.value = "";
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragActive(false);
    const fileList = event.dataTransfer.files;
    if (!fileList || fileList.length === 0) return;
    void processFiles(Array.from(fileList));
  }

  return (
    <section aria-labelledby="upload-heading" className="space-y-4">
      <div>
        <h2
          id="upload-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tDocs("upload.heading")}
        </h2>
        <p className="mt-1 text-xs text-ink-secondary">{tDocs("upload.subtitle")}</p>
      </div>

      <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-6 space-y-5">
        <div className="max-w-sm">
          <label
            htmlFor={categorySelectId}
            className="block text-xs font-medium text-ink-secondary"
          >
            {tDocs("upload.categoryLabel")}
          </label>
          <select
            id={categorySelectId}
            value={selectedCategory}
            onChange={(e) =>
              setSelectedCategory(e.target.value as DocumentCategory)
            }
            className="mt-1.5 w-full rounded-md border border-edge bg-card px-3 py-2 text-sm text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
          >
            {DOCUMENT_CATEGORIES.map((category) => (
              <option key={category} value={category}>
                {tDocs(`categories.${category}`)}
              </option>
            ))}
          </select>
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={handleDrop}
          className={`rounded-md border border-dashed px-6 py-8 text-center transition-colors ${
            dragActive
              ? "border-edge-active bg-canvas-muted"
              : "border-edge-strong bg-canvas"
          }`}
        >
          <p className="text-sm font-medium text-ink">
            {tDocs("upload.dropzoneTitle")}
          </p>
          <p className="mt-1 text-xs text-ink-secondary">
            {tDocs("upload.dropzoneSubtitle")}
          </p>

          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
            onChange={handleFileChange}
            className="hidden"
            aria-hidden="true"
            tabIndex={-1}
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="mt-4 rounded-md bg-btn-solid px-4 py-2 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
          >
            {tDocs("upload.selectFilesButton")}
          </button>

          <p className="mt-3 text-[11px] text-ink-muted">
            {tDocs("upload.supportedTypesLabel")}
          </p>
        </div>

        {queue.length > 0 && (
          <div className="space-y-2.5 border-t border-canvas-muted pt-4">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-xs font-medium text-ink-secondary">
                {tDocs("upload.progressHeading")}
              </h3>
              <button
                type="button"
                onClick={() => setQueue([])}
                className="text-xs text-ink-muted underline underline-offset-2 hover:text-ink"
              >
                {tCommon("actions.clear")}
              </button>
            </div>

            <ul className="space-y-2">
              {queue.map((item) => (
                <li
                  key={item.id}
                  className="rounded-md border border-edge bg-canvas px-3.5 py-2.5 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="min-w-0">
                      <span className="font-medium text-ink">
                        {item.name}
                      </span>
                      <span className="ml-2 text-ink-muted">
                        {formatDocumentSize(item.sizeBytes)} ·{" "}
                        {tDocs(`categories.${item.category}`)}
                      </span>
                    </div>

                    <span
                      className={`font-medium ${
                        item.state === "failed"
                          ? "text-status-danger-ink"
                          : item.state === "success"
                            ? "text-status-success-ink"
                            : "text-ink-secondary"
                      }`}
                    >
                      {item.state === "uploading"
                        ? tDocs("upload.statusUploading", {
                            progress: item.progress,
                          })
                        : item.state === "success"
                          ? tDocs("upload.statusSuccess")
                          : tDocs("upload.statusFailed")}
                    </span>
                  </div>

                  {item.state === "uploading" && (
                    <div className="mt-2 h-1 w-full overflow-hidden rounded-full bg-edge">
                      <div
                        className="h-full bg-btn-solid transition-all"
                        style={{ width: `${item.progress}%` }}
                      />
                    </div>
                  )}

                  {item.errorKey && (
                    <p className="mt-1 text-[11px] text-status-danger-ink">
                      {tDocs(`upload.${item.errorKey}`)}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </section>
  );
}
