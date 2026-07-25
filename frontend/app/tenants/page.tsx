"use client";

import { Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { CountTabs } from "@/components/CountTabs";
import { RowActionsMenu } from "@/components/RowActionsMenu";
import { SidePanel } from "@/components/SidePanel";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, type TenantSummaryOut, createTenant, listTenants, updateTenantStatus } from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

type Tab = "all" | "active" | "inactive";

const PLAN_LABELS: Record<string, string> = {
  trial: "Sinov",
  basic: "Basic",
  pro: "Pro",
};

export default function TenantsPage() {
  const router = useRouter();
  const { user, token, loading } = useCurrentUser();
  const [tenants, setTenants] = useState<TenantSummaryOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("all");
  const [search, setSearch] = useState("");

  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState("");
  const [inn, setInn] = useState("");
  const [licenseNumber, setLicenseNumber] = useState("");
  const [address, setAddress] = useState("");
  const [phone, setPhone] = useState("");

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      setTenants(await listTenants(token));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token]);

  useEffect(() => {
    reload();
  }, [reload]);

  const counts = useMemo(
    () => ({
      all: tenants.length,
      active: tenants.filter((t) => t.status === "active").length,
      inactive: tenants.filter((t) => t.status !== "active").length,
    }),
    [tenants]
  );

  const filtered = useMemo(() => {
    let list = tenants;
    if (tab === "active") list = list.filter((t) => t.status === "active");
    if (tab === "inactive") list = list.filter((t) => t.status !== "active");
    const q = search.trim().toLowerCase();
    if (q) list = list.filter((t) => t.name.toLowerCase().includes(q));
    return list;
  }, [tenants, tab, search]);

  async function toggleStatus(id: string, nextActive: boolean) {
    if (!token) return;
    setError(null);
    try {
      await updateTenantStatus(token, id, nextActive ? "active" : "suspended");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Holatni o'zgartirishda xatolik");
    }
  }

  async function handleCreateTenant(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    try {
      await createTenant(token, {
        name,
        inn,
        license_number: licenseNumber,
        address,
        phone: phone || undefined,
      });
      setName("");
      setInn("");
      setLicenseNumber("");
      setAddress("");
      setPhone("");
      setShowCreate(false);
      setNotice("Bog'cha yaratildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Bog'cha yaratishda xatolik");
    }
  }

  if (loading) return null;
  if (!user) return null;

  if (user.role !== "super_admin") {
    return (
      <AppShell active="/tenants" user={user}>
        <p className="text-sm text-[var(--color-muted)]">Bu bo&apos;lim faqat super-admin uchun mavjud.</p>
      </AppShell>
    );
  }

  return (
    <AppShell active="/tenants" user={user}>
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

      <div className="flex items-center justify-between pb-4">
        <div>
          <h1 className="text-2xl font-medium text-black dark:text-white">Bog&apos;chalar</h1>
          <p className="mt-1 text-sm text-[var(--color-muted)]">Platformadagi barcha bog&apos;chalar</p>
        </div>
        <button
          onClick={() => setShowCreate(true)}
          className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
        >
          Bog&apos;cha qo&apos;shish
        </button>
      </div>

      <CountTabs
        tabs={[
          { key: "all", label: "Barchasi", count: counts.all, badgeClassName: "bg-[var(--color-muted)]" },
          { key: "active", label: "Faol", count: counts.active, badgeClassName: "bg-[var(--color-success)]" },
          { key: "inactive", label: "Nofaol", count: counts.inactive, badgeClassName: "bg-[var(--color-danger)]" },
        ]}
        active={tab}
        onChange={setTab}
      />

      <div className="mt-4 overflow-hidden rounded-2xl border border-[var(--color-panel-border)] dark:border-zinc-800">
        <div className="flex items-center justify-between gap-4 px-4 pt-4">
          <div className="flex w-full max-w-[400px] items-center rounded-lg border border-[var(--color-panel-border)] py-2 pl-4 pr-2 dark:border-zinc-800">
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Nomi bo'yicha qidirish"
              className="w-full bg-transparent text-sm outline-none placeholder:text-[var(--color-muted)] dark:text-zinc-50"
            />
            <Search className="size-5 shrink-0 text-[var(--color-muted)]" strokeWidth={1.75} />
          </div>
          <p className="shrink-0 text-sm text-[var(--color-muted)]">{filtered.length} ta natija</p>
        </div>

        <div className="mt-2 overflow-x-auto">
          <table className="w-full min-w-[820px] text-left text-sm">
            <thead>
              <tr className="border-b border-[var(--color-panel-border)] text-[var(--color-muted)] dark:border-zinc-800">
                <th className="px-4 py-2 font-normal">Nomi</th>
                <th className="px-4 py-2 font-normal">Xodimlar</th>
                <th className="px-4 py-2 font-normal">Bolalar</th>
                <th className="px-4 py-2 font-normal">Tarif</th>
                <th className="px-4 py-2 font-normal">Holat</th>
                <th className="px-4 py-2 font-normal">Amal</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((t) => (
                <tr
                  key={t.id}
                  className="border-b border-[var(--color-panel-border)] last:border-0 transition-colors hover:bg-zinc-50 dark:border-zinc-900 dark:hover:bg-zinc-900"
                >
                  <td className="px-4 py-3">
                    <p className="text-black dark:text-zinc-100">{t.name}</p>
                    <p className="text-xs text-[var(--color-muted)]">{t.inn ?? "—"}</p>
                  </td>
                  <td className="px-4 py-3 text-black dark:text-zinc-100">{t.staff_count}</td>
                  <td className="px-4 py-3 text-black dark:text-zinc-100">{t.children_count}</td>
                  <td className="px-4 py-3 text-black dark:text-zinc-100">{PLAN_LABELS[t.plan] ?? t.plan}</td>
                  <td className="px-4 py-3">
                    <StatusBadge active={t.status === "active"} />
                  </td>
                  <td className="px-4 py-3">
                    <RowActionsMenu
                      actions={[
                        { label: "Ko'rish", onClick: () => router.push(`/tenants/${t.id}`) },
                        {
                          label: t.status === "active" ? "Nofaol qilish" : "Faol qilish",
                          onClick: () => toggleStatus(t.id, t.status !== "active"),
                        },
                      ]}
                    />
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-[var(--color-muted)]">
                    Hozircha bog&apos;chalar yo&apos;q
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <SidePanel open={showCreate} onClose={() => setShowCreate(false)} title="Bog'cha qo'shish">
        <form onSubmit={handleCreateTenant} className="flex flex-col gap-4">
          <Field label="Bog'cha nomi" required>
            <input required value={name} onChange={(e) => setName(e.target.value)} className={inputClass} />
          </Field>
          <Field label="INN (STIR)" required>
            <input required value={inn} onChange={(e) => setInn(e.target.value)} className={inputClass} />
          </Field>
          <Field label="Litsenziya raqami" required>
            <input
              required
              value={licenseNumber}
              onChange={(e) => setLicenseNumber(e.target.value)}
              className={inputClass}
            />
          </Field>
          <Field label="Manzil" required>
            <input required value={address} onChange={(e) => setAddress(e.target.value)} className={inputClass} />
          </Field>
          <Field label="Telefon">
            <input
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className={inputClass}
            />
          </Field>
          <div className="mt-2 flex gap-2">
            <button className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110">
              Yaratish
            </button>
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              Bekor qilish
            </button>
          </div>
        </form>
      </SidePanel>
    </AppShell>
  );
}

const inputClass =
  "rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50";

function Field({ label, required, children }: { label: string; required?: boolean; children: React.ReactNode }) {
  return (
    <label className="flex flex-col gap-1.5">
      <span className="text-sm text-black dark:text-zinc-200">
        {label}
        {required && <span className="text-[var(--color-danger)]"> *</span>}
      </span>
      {children}
    </label>
  );
}
