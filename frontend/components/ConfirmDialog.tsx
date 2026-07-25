"use client";

import { Modal } from "@/components/Modal";

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = "O'chirish",
  cancelLabel = "Bekor qilish",
  danger = true,
  loading = false,
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  cancelLabel?: string;
  danger?: boolean;
  loading?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  return (
    <Modal open={open} onClose={onCancel}>
      <h3 className="text-base font-medium text-black dark:text-white">{title}</h3>
      <p className="mt-2 text-sm text-[var(--color-muted)]">{description}</p>
      <div className="mt-4 flex gap-2">
        <button
          onClick={onConfirm}
          disabled={loading}
          className={
            danger
              ? "flex-1 rounded-lg bg-[var(--color-danger)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
              : "flex-1 rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
          }
        >
          {loading ? "..." : confirmLabel}
        </button>
        <button
          type="button"
          onClick={onCancel}
          className="flex-1 rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
        >
          {cancelLabel}
        </button>
      </div>
    </Modal>
  );
}
