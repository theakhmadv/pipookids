"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import {
  ApiError,
  type ChildOut,
  type GroupOut,
  type InvoiceOut,
  createInvoice,
  generateInvoices,
  listChildren,
  listGroups,
  listInvoices,
} from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

const STATUS_LABELS: Record<string, string> = {
  pending: "Kutilmoqda",
  paid: "To'langan",
  cancelled: "Bekor qilingan",
};

export default function InvoicesPage() {
  const router = useRouter();
  const { user, token, loading } = useCurrentUser();
  const [invoices, setInvoices] = useState<InvoiceOut[]>([]);
  const [children, setChildren] = useState<ChildOut[]>([]);
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [invChildId, setInvChildId] = useState("");
  const [invPeriod, setInvPeriod] = useState("");
  const [invAmount, setInvAmount] = useState("");
  const [invComment, setInvComment] = useState("");

  const [genPeriod, setGenPeriod] = useState("");
  const [genAmount, setGenAmount] = useState("");
  const [genGroupId, setGenGroupId] = useState("");
  const [genComment, setGenComment] = useState("");

  const isAdmin = user?.role === "tenant_admin";

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      const tasks: Promise<unknown>[] = [listInvoices(token)];
      if (isAdmin) {
        tasks.push(listChildren(token), listGroups(token));
      }
      const results = await Promise.all(tasks);
      setInvoices(results[0] as InvoiceOut[]);
      if (isAdmin) {
        setChildren(results[1] as ChildOut[]);
        setGroups(results[2] as GroupOut[]);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, isAdmin]);

  useEffect(() => {
    reload();
  }, [reload]);

  function childName(childId: string) {
    const c = children.find((c) => c.id === childId);
    return c ? `${c.first_name} ${c.last_name}` : "—";
  }

  async function handleCreateInvoice(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    try {
      await createInvoice(token, {
        child_id: invChildId,
        period: invPeriod,
        amount: invAmount,
        comment: invComment || undefined,
      });
      setInvChildId("");
      setInvPeriod("");
      setInvAmount("");
      setInvComment("");
      setNotice("Invoys yaratildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Invoys yaratishda xatolik");
    }
  }

  async function handleGenerate(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    try {
      const created = await generateInvoices(token, {
        period: genPeriod,
        amount: genAmount,
        group_id: genGroupId || undefined,
        comment: genComment || undefined,
      });
      setGenPeriod("");
      setGenAmount("");
      setGenGroupId("");
      setGenComment("");
      setNotice(`${created.length} ta invoys yaratildi`);
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Invoyslarni generatsiya qilishda xatolik");
    }
  }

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
      <AppHeader active="/invoices" role={user.role} />

      <main className="mx-auto max-w-3xl px-6 py-10">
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

        {isAdmin && (
          <div className="mb-8 grid gap-6 sm:grid-cols-2">
            <section className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
              <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Invoys yaratish</h2>
              <form onSubmit={handleCreateInvoice} className="mt-3 flex flex-col gap-2">
                <select
                  required
                  value={invChildId}
                  onChange={(e) => setInvChildId(e.target.value)}
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                >
                  <option value="">Bolani tanlang</option>
                  {children.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.first_name} {c.last_name}
                    </option>
                  ))}
                </select>
                <input
                  required
                  value={invPeriod}
                  onChange={(e) => setInvPeriod(e.target.value)}
                  placeholder="Davr (YYYY-MM)"
                  pattern="\d{4}-\d{2}"
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                />
                <input
                  required
                  type="number"
                  min="1"
                  step="0.01"
                  value={invAmount}
                  onChange={(e) => setInvAmount(e.target.value)}
                  placeholder="Summa (so'm)"
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                />
                <textarea
                  value={invComment}
                  onChange={(e) => setInvComment(e.target.value)}
                  placeholder="Izoh (ixtiyoriy)"
                  rows={2}
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                />
                <button className="mt-1 rounded-lg bg-zinc-950 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200">
                  Yaratish
                </button>
              </form>
            </section>

            <section className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
              <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Oylik generatsiya</h2>
              <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
                Guruh tanlansa faqat o&apos;sha guruh, aks holda barcha bolalar uchun invoys yaratiladi.
              </p>
              <form onSubmit={handleGenerate} className="mt-3 flex flex-col gap-2">
                <input
                  required
                  value={genPeriod}
                  onChange={(e) => setGenPeriod(e.target.value)}
                  placeholder="Davr (YYYY-MM)"
                  pattern="\d{4}-\d{2}"
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                />
                <input
                  required
                  type="number"
                  min="1"
                  step="0.01"
                  value={genAmount}
                  onChange={(e) => setGenAmount(e.target.value)}
                  placeholder="Summa (so'm)"
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                />
                <select
                  value={genGroupId}
                  onChange={(e) => setGenGroupId(e.target.value)}
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                >
                  <option value="">Barcha guruhlar</option>
                  {groups.map((g) => (
                    <option key={g.id} value={g.id}>
                      {g.name}
                    </option>
                  ))}
                </select>
                <textarea
                  value={genComment}
                  onChange={(e) => setGenComment(e.target.value)}
                  placeholder="Izoh (ixtiyoriy)"
                  rows={2}
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                />
                <button className="mt-1 rounded-lg bg-zinc-950 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200">
                  Generatsiya qilish
                </button>
              </form>
            </section>
          </div>
        )}

        <section className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">
            {isAdmin ? "Barcha invoyslar" : "To'lovlarim"}
          </h2>
          <table className="mt-3 w-full text-left text-sm">
            <thead>
              <tr className="text-zinc-500 dark:text-zinc-400">
                {isAdmin && <th className="pb-2 font-medium">Bola</th>}
                <th className="pb-2 font-medium">Davr</th>
                <th className="pb-2 font-medium">Summa</th>
                <th className="pb-2 font-medium">Holati</th>
              </tr>
            </thead>
            <tbody>
              {invoices.map((inv) => (
                <tr
                  key={inv.id}
                  onClick={() => router.push(`/invoices/${inv.id}`)}
                  className="cursor-pointer border-t border-zinc-100 hover:bg-zinc-50 dark:border-zinc-900 dark:hover:bg-zinc-900"
                >
                  {isAdmin && (
                    <td className="py-2 text-zinc-900 dark:text-zinc-100">{childName(inv.child_id)}</td>
                  )}
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">{inv.period}</td>
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">
                    {`${Number(inv.amount).toLocaleString("uz-UZ")} so'm`}
                  </td>
                  <td className="py-2">
                    <span
                      className={
                        inv.status === "paid"
                          ? "rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700 dark:bg-emerald-950 dark:text-emerald-400"
                          : inv.status === "cancelled"
                            ? "rounded-full bg-zinc-100 px-2 py-0.5 text-xs font-medium text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400"
                            : "rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-700 dark:bg-amber-950 dark:text-amber-400"
                      }
                    >
                      {STATUS_LABELS[inv.status] ?? inv.status}
                    </span>
                  </td>
                </tr>
              ))}
              {invoices.length === 0 && (
                <tr>
                  <td colSpan={isAdmin ? 4 : 3} className="py-4 text-center text-zinc-400">
                    Hozircha invoyslar yo&apos;q
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </section>
      </main>
    </div>
  );
}
