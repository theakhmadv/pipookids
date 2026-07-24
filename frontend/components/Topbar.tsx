"use client";

import { ChevronDown, Search } from "lucide-react";
import type { UserOut } from "@/lib/api";
import { ROLE_LABELS } from "@/lib/roles";

function initials(user: UserOut): string {
  const parts = [user.first_name, user.last_name].filter(Boolean) as string[];
  if (parts.length === 0) return "?";
  return parts.map((p) => p[0]?.toUpperCase()).join("").slice(0, 2);
}

export function Topbar({ user }: { user: UserOut }) {
  const name = [user.first_name, user.last_name].filter(Boolean).join(" ") || ROLE_LABELS[user.role] || user.role;
  const subtitle = user.email ?? user.phone ?? "";

  return (
    <div className="hidden h-[68px] items-center justify-between gap-4 px-6 pt-4 lg:flex">
      <div className="flex w-full max-w-[400px] items-center rounded-lg border border-[var(--color-panel-border)] py-2 pl-4 pr-2 dark:border-zinc-800">
        <input
          type="text"
          placeholder="Qidirish"
          disabled
          className="w-full bg-transparent text-sm text-zinc-950 outline-none placeholder:text-[var(--color-muted)] disabled:cursor-not-allowed dark:text-zinc-50"
        />
        <Search className="size-5 shrink-0 text-[var(--color-muted)]" strokeWidth={1.75} />
      </div>

      <div className="flex shrink-0 items-center gap-8 rounded-full border border-[var(--color-panel-border)] bg-[var(--color-panel)] py-2 pl-2 pr-4 dark:border-zinc-800 dark:bg-zinc-900">
        <div className="flex items-center gap-2">
          <div className="flex size-10 shrink-0 items-center justify-center rounded-full bg-zinc-300 text-sm font-semibold text-zinc-700 dark:bg-zinc-700 dark:text-zinc-200">
            {initials(user)}
          </div>
          <div className="flex flex-col whitespace-nowrap">
            <p className="text-sm font-medium text-black dark:text-white">{name}</p>
            <p className="text-xs text-[var(--color-muted)]">{subtitle}</p>
          </div>
        </div>
        <ChevronDown className="size-5 shrink-0 text-[var(--color-muted)]" strokeWidth={1.75} />
      </div>
    </div>
  );
}
