"use client";

import { AppHeader } from "@/components/AppHeader";
import { ROLE_LABELS } from "@/lib/roles";
import { useCurrentUser } from "@/lib/useCurrentUser";

export default function DashboardPage() {
  const { user, loading } = useCurrentUser();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-zinc-50 dark:bg-black">
        <p className="text-sm text-zinc-500 dark:text-zinc-400">Yuklanmoqda...</p>
      </div>
    );
  }

  if (!user) return null;

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-black">
      <AppHeader active="/dashboard" />

      <main className="mx-auto max-w-2xl px-6 py-10">
        <div className="rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="text-base font-medium text-zinc-950 dark:text-zinc-50">
            Xush kelibsiz, {user.email}
          </h2>
          <dl className="mt-4 grid grid-cols-2 gap-y-3 text-sm">
            <dt className="text-zinc-500 dark:text-zinc-400">Rol</dt>
            <dd className="text-zinc-900 dark:text-zinc-100">{ROLE_LABELS[user.role] ?? user.role}</dd>

            <dt className="text-zinc-500 dark:text-zinc-400">Telefon</dt>
            <dd className="text-zinc-900 dark:text-zinc-100">{user.phone ?? "—"}</dd>

            <dt className="text-zinc-500 dark:text-zinc-400">Tenant ID</dt>
            <dd className="truncate text-zinc-900 dark:text-zinc-100">{user.tenant_id ?? "—"}</dd>
          </dl>
        </div>
      </main>
    </div>
  );
}
