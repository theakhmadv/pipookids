"use client";

import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { ApiError, type TenantDetailOut, createTenantAdmin, getTenant } from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

export default function TenantDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user, token, loading } = useCurrentUser();
  const [tenant, setTenant] = useState<TenantDetailOut | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [phone, setPhone] = useState("");

  const isSuperAdmin = user?.role === "super_admin";

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      setTenant(await getTenant(token, id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, id]);

  useEffect(() => {
    reload();
  }, [reload]);

  async function handleCreateAdmin(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    try {
      await createTenantAdmin(token, id, {
        first_name: firstName,
        last_name: lastName,
        email,
        password,
        phone: phone || undefined,
      });
      setFirstName("");
      setLastName("");
      setEmail("");
      setPassword("");
      setPhone("");
      setNotice("Admin biriktirildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Admin yaratishda xatolik");
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--color-panel)] dark:bg-black">
        <p className="text-sm text-[var(--color-muted)]">Yuklanmoqda...</p>
      </div>
    );
  }
  if (!user) return null;

  return (
    <AppShell active={isSuperAdmin ? "/tenants" : "/dashboard"} user={user}>
      <div className="mx-auto max-w-2xl">
        {isSuperAdmin && (
          <button
            onClick={() => router.push("/tenants")}
            className="mb-4 text-sm text-[var(--color-muted)] hover:text-black dark:hover:text-zinc-50"
          >
            ← Bog&apos;chalar ro&apos;yxatiga qaytish
          </button>
        )}

        {error && (
          <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
            {error}
          </p>
        )}
        {notice && (
          <p className="mb-4 rounded-lg bg-emerald-50 px-4 py-2 text-sm text-emerald-700 dark:bg-emerald-950 dark:text-emerald-400">
            {notice}
          </p>
        )}

        {tenant && (
          <>
            <section className="rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
              <h2 className="text-base font-medium text-black dark:text-white">{tenant.name}</h2>
              <dl className="mt-4 grid grid-cols-2 gap-y-3 text-sm">
                <dt className="text-[var(--color-muted)]">Holat</dt>
                <dd className="text-black dark:text-zinc-100">{tenant.status}</dd>

                <dt className="text-[var(--color-muted)]">Tarif</dt>
                <dd className="text-black dark:text-zinc-100">{tenant.plan}</dd>

                <dt className="text-[var(--color-muted)]">Obuna holati</dt>
                <dd className="text-black dark:text-zinc-100">{tenant.subscription_status}</dd>

                <dt className="text-[var(--color-muted)]">INN</dt>
                <dd className="text-black dark:text-zinc-100">{tenant.inn ?? "—"}</dd>

                <dt className="text-[var(--color-muted)]">Litsenziya raqami</dt>
                <dd className="text-black dark:text-zinc-100">{tenant.license_number ?? "—"}</dd>

                <dt className="text-[var(--color-muted)]">Manzil</dt>
                <dd className="text-black dark:text-zinc-100">{tenant.address ?? "—"}</dd>

                <dt className="text-[var(--color-muted)]">Telefon</dt>
                <dd className="text-black dark:text-zinc-100">{tenant.phone ?? "—"}</dd>

                <dt className="text-[var(--color-muted)]">Ro&apos;yxatdan o&apos;tgan sana</dt>
                <dd className="text-black dark:text-zinc-100">{tenant.created_at.slice(0, 10)}</dd>
              </dl>
            </section>

            <section className="mt-6 rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
              <h2 className="text-base font-medium text-black dark:text-white">Adminlar</h2>
              <ul className="mt-3 flex flex-col gap-2">
                {tenant.admins.map((a) => (
                  <li key={a.id} className="flex justify-between text-sm">
                    <span className="text-black dark:text-zinc-100">
                      {a.first_name} {a.last_name}
                    </span>
                    <span className="text-[var(--color-muted)]">{a.email}</span>
                  </li>
                ))}
                {tenant.admins.length === 0 && (
                  <li className="text-sm text-zinc-400">Hali admin biriktirilmagan</li>
                )}
              </ul>
            </section>

            {isSuperAdmin && (
              <section className="mt-6 rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
                <h2 className="text-base font-medium text-black dark:text-white">Admin biriktirish</h2>
                <form onSubmit={handleCreateAdmin} className="mt-3 flex flex-col gap-2">
                  <input
                    required
                    value={firstName}
                    onChange={(e) => setFirstName(e.target.value)}
                    placeholder="Ismi"
                    className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                  />
                  <input
                    required
                    value={lastName}
                    onChange={(e) => setLastName(e.target.value)}
                    placeholder="Familyasi"
                    className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                  />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="Login email"
                    className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                  />
                  <input
                    type="password"
                    required
                    minLength={8}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Parol"
                    className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                  />
                  <input
                    type="tel"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="Telefon raqami (ixtiyoriy)"
                    className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                  />
                  <button className="mt-1 rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-3 py-1.5 text-sm font-medium text-white hover:brightness-110">
                    Yaratish
                  </button>
                </form>
              </section>
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}
