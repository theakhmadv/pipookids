"use client";

import { Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { CountTabs } from "@/components/CountTabs";
import { RowActionsMenu } from "@/components/RowActionsMenu";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, type UserOut, deleteUser, listUsers, updateUser } from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

type Tab = "all" | "active" | "inactive";

export default function ParentsPage() {
  const router = useRouter();
  const { user, token, loading } = useCurrentUser();
  const [parents, setParents] = useState<UserOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("all");
  const [search, setSearch] = useState("");

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      const usersData = await listUsers(token, { role: "parent", limit: 500 });
      setParents(usersData);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token]);

  useEffect(() => {
    reload();
  }, [reload]);

  const counts = useMemo(
    () => ({
      all: parents.length,
      active: parents.filter((p) => p.is_active).length,
      inactive: parents.filter((p) => !p.is_active).length,
    }),
    [parents]
  );

  const filtered = useMemo(() => {
    let list = parents;
    if (tab === "active") list = list.filter((p) => p.is_active);
    if (tab === "inactive") list = list.filter((p) => !p.is_active);
    const q = search.trim();
    if (q) list = list.filter((p) => (p.pinfl ?? "").includes(q));
    return list;
  }, [parents, tab, search]);

  async function toggleActive(id: string, nextActive: boolean) {
    if (!token) return;
    setError(null);
    try {
      await updateUser(token, id, { is_active: nextActive });
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Holatni o'zgartirishda xatolik");
    }
  }

  async function handleDelete(id: string) {
    if (!token) return;
    if (!window.confirm("Bu ota-onani o'chirishni tasdiqlaysizmi?")) return;
    setError(null);
    try {
      await deleteUser(token, id);
      setNotice("Ota-ona o'chirildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "O'chirishda xatolik");
    }
  }

  if (loading) return null;
  if (!user) return null;

  if (user.role !== "tenant_admin") {
    return (
      <AppShell active="/parents" user={user}>
        <p className="text-sm text-[var(--color-muted)]">Bu bo&apos;lim faqat bog&apos;cha admin uchun mavjud.</p>
      </AppShell>
    );
  }

  return (
    <AppShell active="/parents" user={user}>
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
        <h1 className="text-2xl font-medium text-black dark:text-white">Ota-onalar</h1>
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
              placeholder="PINFIL bo'yicha qidirish"
              className="w-full bg-transparent text-sm outline-none placeholder:text-[var(--color-muted)] dark:text-zinc-50"
            />
            <Search className="size-5 shrink-0 text-[var(--color-muted)]" strokeWidth={1.75} />
          </div>
          <p className="shrink-0 text-sm text-[var(--color-muted)]">{filtered.length} ta natija</p>
        </div>

        <div className="mt-2 overflow-x-auto">
          <table className="w-full min-w-[700px] text-left text-sm">
            <thead>
              <tr className="border-b border-[var(--color-panel-border)] text-[var(--color-muted)] dark:border-zinc-800">
                <th className="px-4 py-2 font-normal">F.I.Sh.</th>
                <th className="px-4 py-2 font-normal">Telefon</th>
                <th className="px-4 py-2 font-normal">PINFIL</th>
                <th className="px-4 py-2 font-normal">Holat</th>
                <th className="px-4 py-2 font-normal">Amal</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((p) => (
                <tr
                  key={p.id}
                  onClick={() => router.push(`/staff/${p.id}`)}
                  className="cursor-pointer border-b border-[var(--color-panel-border)] last:border-0 hover:bg-zinc-50 dark:border-zinc-900 dark:hover:bg-zinc-900"
                >
                  <td className="px-4 py-3 text-black dark:text-zinc-100">
                    {[p.first_name, p.middle_name, p.last_name].filter(Boolean).join(" ") || "—"}
                  </td>
                  <td className="px-4 py-3 text-black dark:text-zinc-100">{p.phone ?? "—"}</td>
                  <td className="px-4 py-3 text-black dark:text-zinc-100">{p.pinfl ?? "—"}</td>
                  <td className="px-4 py-3">
                    <StatusBadge active={p.is_active} />
                  </td>
                  <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                    <RowActionsMenu
                      actions={[
                        { label: "Ko'rish", onClick: () => router.push(`/staff/${p.id}`) },
                        {
                          label: p.is_active ? "Nofaol qilish" : "Faol qilish",
                          onClick: () => toggleActive(p.id, !p.is_active),
                        },
                        { label: "O'chirish", onClick: () => handleDelete(p.id), danger: true },
                      ]}
                    />
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-4 py-6 text-center text-[var(--color-muted)]">
                    Hozircha ota-ona yo&apos;q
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
