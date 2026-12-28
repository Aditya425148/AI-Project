"use client";

import { useSyncExternalStore } from "react";
import {
  INITIAL_DOCUMENT_CONFLICTS,
  INITIAL_DOCUMENTS,
  type DocumentCategory,
  type DocumentConflictRecord,
  type EvidenceDocumentRecord,
  type SupportedDocumentExtension,
} from "@/config/documents";
import { commitGeneChanges } from "./businessStore";

export interface DocumentsStoreState {
  documents: EvidenceDocumentRecord[];
  conflicts: DocumentConflictRecord[];
}

const DOCUMENTS_STORAGE_KEY = "samvay.documentsEvidence.v1";
const DOCUMENTS_CHANGE_EVENT = "samvay-documents-evidence-change";

const DEFAULT_DOCUMENTS_STATE: DocumentsStoreState = {
  documents: INITIAL_DOCUMENTS.map((d) => d),
  conflicts: INITIAL_DOCUMENT_CONFLICTS.map((c) => c),
};

let cachedRaw: string | null = null;
let cachedState: DocumentsStoreState = DEFAULT_DOCUMENTS_STATE;

function isValidState(value: unknown): value is DocumentsStoreState {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Partial<DocumentsStoreState>;
  return Array.isArray(candidate.documents) && Array.isArray(candidate.conflicts);
}

function readStateFromStorage(): DocumentsStoreState {
  if (typeof window === "undefined") {
    return DEFAULT_DOCUMENTS_STATE;
  }

  const raw = window.localStorage.getItem(DOCUMENTS_STORAGE_KEY);
  if (raw === null) {
    cachedRaw = null;
    cachedState = DEFAULT_DOCUMENTS_STATE;
    return cachedState;
  }

  if (raw === cachedRaw) {
    return cachedState;
  }

  try {
    const parsed: unknown = JSON.parse(raw);
    if (isValidState(parsed)) {
      cachedRaw = raw;
      cachedState = parsed;
      return cachedState;
    }
  } catch {
    // Fall back to default seeded state
  }

  cachedRaw = null;
  cachedState = DEFAULT_DOCUMENTS_STATE;
  return cachedState;
}

function writeStateToStorage(nextState: DocumentsStoreState): void {
  const tryWrite = (stateToPersist: DocumentsStoreState) => {
    const serialized = JSON.stringify(stateToPersist);
    window.localStorage.setItem(DOCUMENTS_STORAGE_KEY, serialized);
    cachedRaw = serialized;
    cachedState = stateToPersist;
  };

  try {
    tryWrite(nextState);
  } catch {
    // Strip large preview data URLs if browser localStorage quota is exceeded
    const stripped: DocumentsStoreState = {
      ...nextState,
      documents: nextState.documents.map((doc) => ({
        ...doc,
        preview_data_url: null,
      })),
    };
    try {
      tryWrite(stripped);
    } catch {
      cachedState = nextState;
    }
  }

  window.dispatchEvent(new Event(DOCUMENTS_CHANGE_EVENT));
}

function subscribe(callback: () => void): () => void {
  window.addEventListener("storage", callback);
  window.addEventListener(DOCUMENTS_CHANGE_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(DOCUMENTS_CHANGE_EVENT, callback);
  };
}

function getServerSnapshot(): DocumentsStoreState {
  return DEFAULT_DOCUMENTS_STATE;
}

export function useDocumentsStore(): DocumentsStoreState {
  return useSyncExternalStore(
    subscribe,
    readStateFromStorage,
    getServerSnapshot
  );
}

export function addUploadedDocument(input: {
  profileId: string;
  name: string;
  category: DocumentCategory;
  fileType: SupportedDocumentExtension;
  sizeBytes: number;
  previewDataUrl: string | null;
}): string {
  const current = readStateFromStorage();
  const nowIso = new Date().toISOString();
  const id = `doc-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;

  const record: EvidenceDocumentRecord = {
    id,
    profile_id: input.profileId,
    name: input.name,
    category: input.category,
    uploaded_at: nowIso,
    file_type: input.fileType,
    size_bytes: input.sizeBytes,
    verification_status: "uploaded",
    related_gene_ids: [],
    preview_data_url: input.previewDataUrl,
    extracted_fields: [],
    missing_or_unreadable_keys: [],
    history: [
      {
        id: `hist-${Date.now()}`,
        timestamp: nowIso,
        action_key: "uploaded",
      },
    ],
  };

  writeStateToStorage({
    ...current,
    documents: [record, ...current.documents],
  });

  return id;
}

export function renameEvidenceDocument(
  documentId: string,
  nextName: string
): void {
  const trimmed = nextName.trim();
  if (!trimmed) return;

  const current = readStateFromStorage();
  const nowIso = new Date().toISOString();

  writeStateToStorage({
    ...current,
    documents: current.documents.map((doc) =>
      doc.id === documentId
        ? {
            ...doc,
            name: trimmed,
            history: [
              {
                id: `hist-${Date.now()}`,
                timestamp: nowIso,
                action_key: "renamed",
                detail: trimmed,
              },
              ...doc.history,
            ],
          }
        : doc
    ),
  });
}

export function deleteEvidenceDocument(documentId: string): void {
  const current = readStateFromStorage();
  writeStateToStorage({
    ...current,
    documents: current.documents.filter((doc) => doc.id !== documentId),
  });
}

export function updateDocumentGeneAssociations(
  documentId: string,
  geneIds: string[]
): void {
  const current = readStateFromStorage();
  const nowIso = new Date().toISOString();

  writeStateToStorage({
    ...current,
    documents: current.documents.map((doc) =>
      doc.id === documentId
        ? {
            ...doc,
            related_gene_ids: geneIds,
            history: [
              {
                id: `hist-${Date.now()}`,
                timestamp: nowIso,
                action_key: "gene_associated",
                detail: `${geneIds.length}`,
              },
              ...doc.history,
            ],
          }
        : doc
    ),
  });
}

export function confirmExtractedFieldToDna(input: {
  profileId: string;
  documentId: string;
  fieldId: string;
  editedValue: string;
  editedUnit: string | null;
}): void {
  const current = readStateFromStorage();
  const doc = current.documents.find((d) => d.id === input.documentId);
  if (!doc) return;

  const field = doc.extracted_fields.find((f) => f.id === input.fieldId);
  if (!field) return;

  const trimmed = input.editedValue.trim();
  if (!trimmed) return;

  if (field.target_gene_id) {
    commitGeneChanges(
      input.profileId,
      [
        {
          gene_id: field.target_gene_id,
          value: trimmed,
          unit: input.editedUnit,
          source_reference: `${doc.name} (${field.page_reference})`,
          verification_status: "corroborated",
        },
      ],
      `${doc.name} — ${field.page_reference}`
    );
  }

  const nowIso = new Date().toISOString();

  writeStateToStorage({
    ...current,
    documents: current.documents.map((d) => {
      if (d.id !== input.documentId) return d;

      const updatedFields = d.extracted_fields.map((f) =>
        f.id === input.fieldId
          ? {
              ...f,
              extracted_value: trimmed,
              unit: input.editedUnit,
              confirmed_to_dna: true,
            }
          : f
      );

      const updatedGeneIds =
        field.target_gene_id && !d.related_gene_ids.includes(field.target_gene_id)
          ? [...d.related_gene_ids, field.target_gene_id]
          : d.related_gene_ids;

      return {
        ...d,
        related_gene_ids: updatedGeneIds,
        extracted_fields: updatedFields,
        history: [
          {
            id: `hist-${Date.now()}`,
            timestamp: nowIso,
            action_key: "extraction_confirmed",
            detail: trimmed,
          },
          ...d.history,
        ],
      };
    }),
  });
}

export function requestConflictClarification(
  conflictId: string,
  note: string
): void {
  const current = readStateFromStorage();
  writeStateToStorage({
    ...current,
    conflicts: current.conflicts.map((c) =>
      c.id === conflictId
        ? {
            ...c,
            status: "clarification_requested",
            clarification_note: note.trim() || null,
          }
        : c
    ),
  });
}

export function resolveDocumentConflict(
  conflictId: string,
  resolutionNote: string
): void {
  const current = readStateFromStorage();
  const nowIso = new Date().toISOString();

  writeStateToStorage({
    ...current,
    conflicts: current.conflicts.map((c) =>
      c.id === conflictId
        ? {
            ...c,
            status: "resolved",
            resolved_note: resolutionNote.trim() || null,
            resolved_at: nowIso,
          }
        : c
    ),
  });
}
