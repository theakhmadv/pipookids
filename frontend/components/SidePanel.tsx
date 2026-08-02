"use client";

import { X } from "lucide-react";
import { useEffect, useState } from "react";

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
  const [rendered, setRendered] = useState(open);
  const [visible, setVisible] = useState(false);

  // Holat effektda emas, render paytida moslanadi — sabab Modal.tsx da
  // tushuntirilgan (effektdagi setState ortiqcha render zanjirini beradi).
  if (open && !rendered) setRendered(true);
  if (!open && visible) setVisible(false);

  useEffect(() => {
    if (open) {
      // Bir kadr kutiladi, aks holda sirg'alib chiqish animatsiyasi ko'rinmaydi.
      const id = requestAnimationFrame(() => setVisible(true));
      return () => cancelAnimationFrame(id);
    }
    const timeout = setTimeout(() => setRendered(false), 250);
    return () => clearTimeout(timeout);
  }, [open]);

  if (!rendered) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div
        onClick={onClose}
        className={`absolute inset-0 bg-black/40 transition-opacity duration-[250ms] ${
          visible ? "opacity-100" : "opacity-0"
        }`}
      />
      <div
        className={`relative flex h-full w-full max-w-[600px] flex-col overflow-y-auto bg-white shadow-xl transition-transform duration-[250ms] ease-out dark:bg-zinc-950 ${
          visible ? "translate-x-0" : "translate-x-full"
        }`}
      >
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
