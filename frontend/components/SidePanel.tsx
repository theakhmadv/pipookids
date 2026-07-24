"use client";

import { X } from "lucide-react";

export function SidePanel({
  open,
  onClose,
  title,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
}) {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div onClick={onClose} className="absolute inset-0 bg-black/40" />
      <div className="relative flex h-full w-full max-w-[600px] flex-col overflow-y-auto bg-white shadow-xl dark:bg-zinc-950">
        <div className="flex items-center justify-between border-b border-[var(--color-panel-border)] p-6 dark:border-zinc-800">
          <p className="text-2xl font-medium text-black dark:text-white">{title}</p>
          <button
            onClick={onClose}
            aria-label="Yopish"
            className="text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200"
          >
            <X className="size-5" />
          </button>
        </div>
        <div className="flex flex-1 flex-col gap-6 p-6">{children}</div>
      </div>
    </div>
  );
}
