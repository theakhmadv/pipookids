"use client";

import { Baby, Landmark } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { ApiError, type TodaySummaryOut, getTelegramBotUsername, getTodaySummary } from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

const MONTH_LABELS = [
  "yanvar",
  "fevral",
  "mart",
  "aprel",
  "may",
  "iyun",
  "iyul",
  "avgust",
  "sentabr",
  "oktabr",
  "noyabr",
  "dekabr",
];

function formatSum(value: string): string {
  return `${Number(value).toLocaleString("uz-UZ")} so'm`;
}

function formatDate(value: string): string {
  const d = new Date(value);
  return `${d.getDate()} ${MONTH_LABELS[d.getMonth()]} ${d.getFullYear()}`;
}

export default function DashboardPage() {
  const { user, token, loading } = useCurrentUser();
  const [botLink, setBotLink] = useState<string | null>(null);
  const [summary, setSummary] = useState<TodaySummaryOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  const isTenantAdmin = user?.role === "tenant_admin";
  const isSuperAdmin = user?.role === "super_admin";
  const showTelegramInfo = user?.role === "parent" || user?.role === "teacher";

  const reload = useCallback(async () => {
    if (!token || !isTenantAdmin) return;
    try {
      setSummary(await getTodaySummary(token));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, isTenantAdmin]);

  useEffect(() => {
    reload();
  }, [reload]);

  useEffect(() => {
    if (showTelegramInfo) {
      getTelegramBotUsername()
        .then((res) => setBotLink(`https://t.me/${res.username}`))
        .catch(() => {});
    }
  }, [showTelegramInfo]);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--color-panel)] dark:bg-black">
        <p className="text-sm text-[var(--color-muted)]">Yuklanmoqda...</p>
      </div>
    );
  }

  if (!user) return null;

  if (isTenantAdmin) {
    return (
      <AppShell active="/dashboard" user={user}>
        {error && (
          <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
            {error}
          </p>
        )}

        <div className="flex items-center justify-between pb-4">
          <div>
            <h1 className="text-2xl font-medium text-black dark:text-white">Bugungi hisobot</h1>
            {summary && <p className="mt-1 text-sm text-[var(--color-muted)]">{formatDate(summary.date)}</p>}
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="flex items-center gap-4 rounded-2xl border border-[var(--color-panel-border)] bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
            <div className="flex size-11 shrink-0 items-center justify-center rounded-full bg-[var(--color-panel)] text-[var(--color-brand)] dark:bg-zinc-900">
              <Baby className="size-5" strokeWidth={1.75} />
            </div>
            <div>
              <p className="text-sm text-[var(--color-muted)]">Bugun kelgan bolalar</p>
              <p className="text-2xl font-medium text-black dark:text-white">{summary?.total_present ?? 0}</p>
            </div>
          </div>

          <div className="flex items-center gap-4 rounded-2xl border border-[var(--color-panel-border)] bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
            <div className="flex size-11 shrink-0 items-center justify-center rounded-full bg-[rgba(0,201,80,0.15)] text-[var(--color-success)]">
              <Landmark className="size-5" strokeWidth={1.75} />
            </div>
            <div>
              <p className="text-sm text-[var(--color-muted)]">Bugun tushgan pul</p>
              <p className="text-2xl font-medium text-black dark:text-white">
                {formatSum(summary?.total_payment ?? "0")}
              </p>
            </div>
          </div>
        </div>

        <div className="mt-4 overflow-hidden rounded-2xl border border-[var(--color-panel-border)] dark:border-zinc-800">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[500px] text-left text-sm">
              <thead>
                <tr className="border-b border-[var(--color-panel-border)] text-[var(--color-muted)] dark:border-zinc-800">
                  <th className="px-4 py-2 font-normal">Guruh</th>
                  <th className="px-4 py-2 font-normal">Bugun kelgan bolalar</th>
                  <th className="px-4 py-2 font-normal">Bugun tushgan pul</th>
                </tr>
              </thead>
              <tbody>
                {summary?.groups.map((g) => (
                  <tr
                    key={g.group_id ?? "no-group"}
                    className="border-b border-[var(--color-panel-border)] last:border-0 transition-colors hover:bg-zinc-50 dark:border-zinc-900 dark:hover:bg-zinc-900"
                  >
                    <td className="px-4 py-3 text-black dark:text-zinc-100">{g.group_name}</td>
                    <td className="px-4 py-3 text-black dark:text-zinc-100">{g.present_count}</td>
                    <td className="px-4 py-3 text-black dark:text-zinc-100">{formatSum(g.payment_total)}</td>
                  </tr>
                ))}
                {(!summary || summary.groups.length === 0) && (
                  <tr>
                    <td colSpan={3} className="px-4 py-6 text-center text-[var(--color-muted)]">
                      Bugun hali harakat bo&apos;lmagan
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell active="/dashboard" user={user}>
      <div className="mx-auto max-w-2xl">
        {isSuperAdmin && (
          <div className="rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
            <h2 className="text-base font-medium text-black dark:text-white">Bog&apos;chalar</h2>
            <p className="mt-1 text-sm text-[var(--color-muted)]">
              Barcha bog&apos;chalarni ko&apos;rish, yangisini yaratish va admin biriktirish.
            </p>
            <Link
              href="/tenants"
              className="mt-3 inline-block rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
            >
              Bog&apos;chalar ro&apos;yxati
            </Link>
          </div>
        )}

        {showTelegramInfo && (
          <div className="rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
            <h2 className="text-base font-medium text-black dark:text-white">Telegram bot</h2>
            <p className="mt-1 text-sm text-[var(--color-muted)]">
              Kirish kodlari va bog&apos;cha e&apos;lonlari shu Telegram bot orqali keladi. Agar
              yangi qurilmada botni qaytadan ulash kerak bo&apos;lsa, quyidagi havoladan foydalaning
              va telefon raqamingizni qayta ulashing.
            </p>

            {botLink && (
              <a
                href={botLink}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-3 inline-block rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
              >
                Telegram botni ochish
              </a>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
}
