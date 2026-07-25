"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { type TenantDetailOut, getTelegramBotUsername, getTenant } from "@/lib/api";
import { ROLE_LABELS } from "@/lib/roles";
import { useCurrentUser } from "@/lib/useCurrentUser";

export default function DashboardPage() {
  const { user, token, loading } = useCurrentUser();
  const [botLink, setBotLink] = useState<string | null>(null);
  const [tenant, setTenant] = useState<TenantDetailOut | null>(null);

  useEffect(() => {
    getTelegramBotUsername()
      .then((res) => setBotLink(`https://t.me/${res.username}`))
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (token && user?.role === "tenant_admin" && user.tenant_id) {
      getTenant(token, user.tenant_id)
        .then(setTenant)
        .catch(() => {});
    }
  }, [token, user]);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--color-panel)] dark:bg-black">
        <p className="text-sm text-[var(--color-muted)]">Yuklanmoqda...</p>
      </div>
    );
  }

  if (!user) return null;

  const showTelegramInfo = user.role === "parent" || user.role === "teacher";
  const isSuperAdmin = user.role === "super_admin";

  return (
    <AppShell active="/dashboard" user={user}>
      <div className="mx-auto max-w-2xl">
        <div className="rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="text-base font-medium text-black dark:text-white">
            Xush kelibsiz, {user.first_name || user.last_name
              ? `${user.first_name ?? ""} ${user.last_name ?? ""}`.trim()
              : user.email}
          </h2>
          <dl className="mt-4 grid grid-cols-2 gap-y-3 text-sm">
            <dt className="text-[var(--color-muted)]">Rol</dt>
            <dd className="text-black dark:text-zinc-100">{ROLE_LABELS[user.role] ?? user.role}</dd>

            <dt className="text-[var(--color-muted)]">Telefon</dt>
            <dd className="text-black dark:text-zinc-100">{user.phone ?? "—"}</dd>
          </dl>
        </div>

        {isSuperAdmin && (
          <div className="mt-6 rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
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

        {tenant && (
          <div className="mt-6 rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
            <h2 className="text-base font-medium text-black dark:text-white">Bog&apos;cha ma&apos;lumotlari</h2>
            <dl className="mt-4 grid grid-cols-2 gap-y-3 text-sm">
              <dt className="text-[var(--color-muted)]">Nomi</dt>
              <dd className="text-black dark:text-zinc-100">{tenant.name}</dd>

              <dt className="text-[var(--color-muted)]">INN</dt>
              <dd className="text-black dark:text-zinc-100">{tenant.inn ?? "—"}</dd>

              <dt className="text-[var(--color-muted)]">Litsenziya raqami</dt>
              <dd className="text-black dark:text-zinc-100">{tenant.license_number ?? "—"}</dd>

              <dt className="text-[var(--color-muted)]">Manzil</dt>
              <dd className="text-black dark:text-zinc-100">{tenant.address ?? "—"}</dd>

              <dt className="text-[var(--color-muted)]">Telefon</dt>
              <dd className="text-black dark:text-zinc-100">{tenant.phone ?? "—"}</dd>

              <dt className="text-[var(--color-muted)]">Tarif</dt>
              <dd className="text-black dark:text-zinc-100">{tenant.plan}</dd>
            </dl>
          </div>
        )}

        {showTelegramInfo && (
          <div className="mt-6 rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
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
