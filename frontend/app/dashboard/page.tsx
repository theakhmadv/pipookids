"use client";

import { useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { getTelegramBotUsername } from "@/lib/api";
import { ROLE_LABELS } from "@/lib/roles";
import { useCurrentUser } from "@/lib/useCurrentUser";

export default function DashboardPage() {
  const { user, loading } = useCurrentUser();
  const [botLink, setBotLink] = useState<string | null>(null);

  useEffect(() => {
    getTelegramBotUsername()
      .then((res) => setBotLink(`https://t.me/${res.username}`))
      .catch(() => {});
  }, []);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-zinc-50 dark:bg-black">
        <p className="text-sm text-zinc-500 dark:text-zinc-400">Yuklanmoqda...</p>
      </div>
    );
  }

  if (!user) return null;

  const showTelegramInfo = user.role === "parent" || user.role === "teacher";

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-black">
      <AppHeader active="/dashboard" role={user.role} />

      <main className="mx-auto max-w-2xl px-6 py-10">
        <div className="rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="text-base font-medium text-zinc-950 dark:text-zinc-50">
            Xush kelibsiz, {user.first_name || user.last_name
              ? `${user.first_name ?? ""} ${user.last_name ?? ""}`.trim()
              : user.email}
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

        {showTelegramInfo && (
          <div className="mt-6 rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
            <h2 className="text-base font-medium text-zinc-950 dark:text-zinc-50">Telegram bot</h2>
            <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
              Kirish kodlari va bog&apos;cha e&apos;lonlari shu Telegram bot orqali keladi. Agar
              yangi qurilmada botni qaytadan ulash kerak bo&apos;lsa, quyidagi havoladan foydalaning
              va telefon raqamingizni qayta ulashing.
            </p>

            {botLink && (
              <a
                href={botLink}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-3 inline-block rounded-lg bg-zinc-950 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200"
              >
                Telegram botni ochish
              </a>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
