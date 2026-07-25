"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { Modal } from "@/components/Modal";
import {
  ApiError,
  type ChildOut,
  type GroupOut,
  type InvoiceDetailOut,
  type InvoiceOut,
  cancelInvoice,
  confirmManualPayment,
  createInvoice,
  generateInvoices,
  getCheckout,
  getInvoice,
  listChildren,
  listGroups,
  listInvoices,
  rejectManualPayment,
  recordManualPayment,
  updateInvoiceAmount,
} from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

type StatusTab = "pending" | "pending_confirmation" | "paid" | "cancelled";

const STATUS_LABELS: Record<string, string> = {
  pending: "Kutilmoqda",
  pending_confirmation: "Tasdiqlanishi kutilmoqda",
  paid: "To'langan",
  cancelled: "Bekor qilingan",
};

const METHOD_LABELS: Record<string, string> = {
  payme: "Onlayn (Payme)",
  cash: "Naqd",
  bank_transfer: "Bank o'tkazmasi",
};

const TAB_ORDER: StatusTab[] = ["pending", "pending_confirmation", "paid", "cancelled"];

const TAB_STYLES: Record<StatusTab, { active: string; dot: string }> = {
  pending: { active: "border-amber-500 bg-amber-50 dark:bg-amber-950", dot: "bg-amber-500" },
  pending_confirmation: { active: "border-sky-500 bg-sky-50 dark:bg-sky-950", dot: "bg-sky-500" },
  paid: { active: "border-emerald-500 bg-emerald-50 dark:bg-emerald-950", dot: "bg-emerald-500" },
  cancelled: { active: "border-zinc-400 bg-zinc-100 dark:bg-zinc-800", dot: "bg-zinc-400" },
};

function currentPeriod(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

function toISODate(d: Date): string {
  const year = d.getFullYear();
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function formatSom(value: string): string {
  return `${Number(value).toLocaleString("uz-UZ")} so'm`;
}

function formatDate(value: string): string {
  return new Date(value).toLocaleDateString("uz-UZ", { day: "2-digit", month: "2-digit", year: "numeric" });
}

function formatDateTime(value: string): string {
  return new Date(value).toLocaleString("uz-UZ", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function InvoicesPage() {
  const { user, token, loading } = useCurrentUser();
  const [invoices, setInvoices] = useState<InvoiceOut[]>([]);
  const [children, setChildren] = useState<ChildOut[]>([]);
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [period, setPeriod] = useState(currentPeriod());
  const [groupId, setGroupId] = useState("");
  const [activeTab, setActiveTab] = useState<StatusTab>("pending");

  const [invChildId, setInvChildId] = useState("");
  const [invPeriod, setInvPeriod] = useState("");
  const [invAmount, setInvAmount] = useState("");
  const [invComment, setInvComment] = useState("");

  const [genPeriod, setGenPeriod] = useState("");
  const [genAmount, setGenAmount] = useState("");
  const [genGroupId, setGenGroupId] = useState("");
  const [genComment, setGenComment] = useState("");

  const [showCreateModal, setShowCreateModal] = useState(false);
  const [showGenerateModal, setShowGenerateModal] = useState(false);

  const [receipt, setReceipt] = useState<InvoiceDetailOut | null>(null);
  const [receiptLoading, setReceiptLoading] = useState(false);

  const [payLoadingId, setPayLoadingId] = useState<string | null>(null);
  const [cancelTarget, setCancelTarget] = useState<InvoiceOut | null>(null);
  const [cancelComment, setCancelComment] = useState("");
  const [cancelSaving, setCancelSaving] = useState(false);
  const [cancelError, setCancelError] = useState<string | null>(null);

  const [editTarget, setEditTarget] = useState<InvoiceOut | null>(null);
  const [editAmount, setEditAmount] = useState("");
  const [editSaving, setEditSaving] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);

  const [recordTarget, setRecordTarget] = useState<InvoiceOut | null>(null);
  const [recordMethod, setRecordMethod] = useState<"cash" | "bank_transfer">("cash");
  const [recordNote, setRecordNote] = useState("");
  const [recordPaidDate, setRecordPaidDate] = useState("");
  const [recordSaving, setRecordSaving] = useState(false);
  const [recordError, setRecordError] = useState<string | null>(null);

  const [rejectTarget, setRejectTarget] = useState<InvoiceOut | null>(null);
  const [rejectComment, setRejectComment] = useState("");
  const [rejectSaving, setRejectSaving] = useState(false);
  const [rejectError, setRejectError] = useState<string | null>(null);
  const [confirmLoadingId, setConfirmLoadingId] = useState<string | null>(null);

  const isAdmin = user?.role === "tenant_admin";
  const isTeacher = user?.role === "teacher";
  const isParent = user?.role === "parent";

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      const tasks: Promise<unknown>[] = [listInvoices(token), listChildren(token)];
      if (isAdmin) {
        tasks.push(listGroups(token));
      }
      const results = await Promise.all(tasks);
      setInvoices(results[0] as InvoiceOut[]);
      setChildren(results[1] as ChildOut[]);
      if (isAdmin) {
        setGroups(results[2] as GroupOut[]);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, isAdmin]);

  useEffect(() => {
    reload();
  }, [reload]);

  const childMap = useMemo(() => {
    const map = new Map<string, ChildOut>();
    for (const c of children) map.set(c.id, c);
    return map;
  }, [children]);

  function childName(childId: string) {
    const c = childMap.get(childId);
    return c ? `${c.first_name} ${c.last_name}` : "—";
  }

  const periodInvoices = useMemo(() => {
    return invoices.filter((inv) => {
      if (inv.period !== period) return false;
      if (isAdmin && groupId) {
        const child = childMap.get(inv.child_id);
        return child?.group_id === groupId;
      }
      return true;
    });
  }, [invoices, period, groupId, isAdmin, childMap]);

  const tabTotals = useMemo(() => {
    const totals: Record<StatusTab, { amount: number; count: number }> = {
      pending: { amount: 0, count: 0 },
      pending_confirmation: { amount: 0, count: 0 },
      paid: { amount: 0, count: 0 },
      cancelled: { amount: 0, count: 0 },
    };
    for (const inv of periodInvoices) {
      const bucket = totals[inv.status as StatusTab];
      if (!bucket) continue;
      bucket.amount += Number(inv.amount);
      bucket.count += 1;
    }
    return totals;
  }, [periodInvoices]);

  const detailInvoices = useMemo(() => {
    return periodInvoices
      .filter((inv) => inv.status === activeTab)
      .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
  }, [periodInvoices, activeTab]);

  async function openReceipt(e: React.MouseEvent, invoiceId: string) {
    e.stopPropagation();
    if (!token) return;
    setReceiptLoading(true);
    try {
      const detail = await getInvoice(token, invoiceId);
      setReceipt(detail);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Chekni yuklashda xatolik");
    } finally {
      setReceiptLoading(false);
    }
  }

  async function handlePay(e: React.MouseEvent, invoiceId: string) {
    e.stopPropagation();
    if (!token) return;
    setError(null);
    setPayLoadingId(invoiceId);
    try {
      const { checkout_url } = await getCheckout(token, invoiceId);
      window.open(checkout_url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "To'lov havolasini olishda xatolik");
    } finally {
      setPayLoadingId(null);
    }
  }

  function openCancel(e: React.MouseEvent, inv: InvoiceOut) {
    e.stopPropagation();
    setCancelTarget(inv);
    setCancelComment("");
    setCancelError(null);
  }

  async function submitCancel(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !cancelTarget) return;
    setCancelSaving(true);
    setCancelError(null);
    try {
      await cancelInvoice(token, cancelTarget.id, cancelComment);
      setCancelTarget(null);
      setCancelComment("");
      await reload();
    } catch (err) {
      setCancelError(err instanceof ApiError ? err.message : "Bekor qilishda xatolik");
    } finally {
      setCancelSaving(false);
    }
  }

  function openEdit(e: React.MouseEvent, inv: InvoiceOut) {
    e.stopPropagation();
    setEditTarget(inv);
    setEditAmount(inv.amount);
    setEditError(null);
  }

  async function submitEdit(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !editTarget) return;
    setEditSaving(true);
    setEditError(null);
    try {
      await updateInvoiceAmount(token, editTarget.id, editAmount);
      setEditTarget(null);
      setEditAmount("");
      await reload();
    } catch (err) {
      setEditError(err instanceof ApiError ? err.message : "Summani o'zgartirishda xatolik");
    } finally {
      setEditSaving(false);
    }
  }

  function openRecord(e: React.MouseEvent, inv: InvoiceOut) {
    e.stopPropagation();
    setRecordTarget(inv);
    setRecordMethod("cash");
    setRecordNote("");
    setRecordPaidDate(toISODate(new Date()));
    setRecordError(null);
  }

  async function submitRecord(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !recordTarget) return;
    setRecordSaving(true);
    setRecordError(null);
    try {
      await recordManualPayment(token, recordTarget.id, {
        method: recordMethod,
        note: recordNote || undefined,
        paid_date: recordMethod === "bank_transfer" ? recordPaidDate || undefined : undefined,
      });
      setRecordTarget(null);
      setRecordNote("");
      await reload();
    } catch (err) {
      setRecordError(err instanceof ApiError ? err.message : "Qayd etishda xatolik");
    } finally {
      setRecordSaving(false);
    }
  }

  async function handleConfirm(e: React.MouseEvent, invoiceId: string) {
    e.stopPropagation();
    if (!token) return;
    setError(null);
    setConfirmLoadingId(invoiceId);
    try {
      await confirmManualPayment(token, invoiceId);
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Tasdiqlashda xatolik");
    } finally {
      setConfirmLoadingId(null);
    }
  }

  function openReject(e: React.MouseEvent, inv: InvoiceOut) {
    e.stopPropagation();
    setRejectTarget(inv);
    setRejectComment("");
    setRejectError(null);
  }

  async function submitReject(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !rejectTarget) return;
    setRejectSaving(true);
    setRejectError(null);
    try {
      await rejectManualPayment(token, rejectTarget.id, rejectComment);
      setRejectTarget(null);
      setRejectComment("");
      await reload();
    } catch (err) {
      setRejectError(err instanceof ApiError ? err.message : "Rad etishda xatolik");
    } finally {
      setRejectSaving(false);
    }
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
      setShowCreateModal(false);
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
      setShowGenerateModal(false);
      setNotice(`${created.length} ta invoys yaratildi`);
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Invoyslarni generatsiya qilishda xatolik");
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

  const subtitle = isAdmin
    ? "Barcha bolalar bo'yicha to'lovlar"
    : isTeacher
      ? "Guruhim to'lovlari"
      : "Mening to'lovlarim";

  return (
    <AppShell active="/invoices" user={user}>
      <div className="mx-auto max-w-4xl">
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
          <div className="mb-8 flex flex-wrap gap-3">
            <button
              onClick={() => setShowCreateModal(true)}
              className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
            >
              + Invoys yaratish
            </button>
            <button
              onClick={() => setShowGenerateModal(true)}
              className="rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              + Oylik generatsiya
            </button>
          </div>
        )}

        <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h1 className="text-xl font-semibold text-black dark:text-white">To&apos;lovlar</h1>
            <p className="mt-1 text-sm text-[var(--color-muted)]">{subtitle}</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="month"
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
              className="min-w-0 rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
            />
            {isAdmin && (
              <select
                value={groupId}
                onChange={(e) => setGroupId(e.target.value)}
                className="min-w-0 rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              >
                <option value="">Barcha guruhlar</option>
                {groups.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.name}
                  </option>
                ))}
              </select>
            )}
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {TAB_ORDER.map((tab) => {
            const style = TAB_STYLES[tab];
            const totals = tabTotals[tab];
            const active = activeTab === tab;
            return (
              <button
                key={tab}
                onClick={() => setActiveTab(tab)}
                className={`rounded-2xl border p-4 text-left transition-colors ${
                  active
                    ? style.active + " border-2"
                    : "border-[var(--color-panel-border)] bg-white hover:bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-950 dark:hover:bg-zinc-900"
                }`}
              >
                <div className="flex items-center gap-1.5">
                  <span className={`h-2 w-2 rounded-full ${style.dot}`} />
                  <p className="text-xs text-[var(--color-muted)]">{STATUS_LABELS[tab]}</p>
                </div>
                <p className="mt-2 text-base font-semibold text-black dark:text-white">
                  {formatSom(String(totals.amount))}
                </p>
                <p className="mt-0.5 text-xs text-zinc-400">{totals.count} ta invoys</p>
              </button>
            );
          })}
        </div>

        <section className="mt-4 overflow-x-auto rounded-2xl border border-[var(--color-panel-border)] bg-white dark:border-zinc-800 dark:bg-zinc-950">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead>
              <tr className="text-[var(--color-muted)]">
                <th className="px-4 pb-2 pt-4 font-medium">Bola</th>
                <th className="px-4 pb-2 pt-4 font-medium">Davr</th>
                <th className="px-4 pb-2 pt-4 font-medium">Summa</th>
                <th className="px-4 pb-2 pt-4 font-medium">Yaratilgan</th>
                <th className="px-4 pb-2 pt-4 font-medium"></th>
              </tr>
            </thead>
            <tbody>
              {detailInvoices.map((inv) => (
                <tr key={inv.id} className="border-t border-zinc-100 dark:border-zinc-900">
                  <td className="px-4 py-2.5 text-black dark:text-zinc-100">{childName(inv.child_id)}</td>
                  <td className="px-4 py-2.5 text-black dark:text-zinc-100">{inv.period}</td>
                  <td className="px-4 py-2.5 text-black dark:text-zinc-100">{formatSom(inv.amount)}</td>
                  <td className="px-4 py-2.5 text-[var(--color-muted)]">{formatDate(inv.created_at)}</td>
                  <td className="px-4 py-2.5">
                    <div className="flex items-center justify-end gap-2">
                      {isParent && inv.status === "pending" && (
                        <button
                          onClick={(e) => handlePay(e, inv.id)}
                          disabled={payLoadingId === inv.id}
                          className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-3 py-1 text-xs font-medium text-white hover:brightness-110 disabled:opacity-50"
                        >
                          {payLoadingId === inv.id ? "..." : "To'lash"}
                        </button>
                      )}
                      {(isAdmin || isTeacher) && inv.status === "pending" && (
                        <button
                          onClick={(e) => openRecord(e, inv)}
                          className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1 text-xs font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
                        >
                          Naqd/bank qayd etish
                        </button>
                      )}
                      {isAdmin && inv.status === "pending_confirmation" && (
                        <>
                          <button
                            onClick={(e) => handleConfirm(e, inv.id)}
                            disabled={confirmLoadingId === inv.id}
                            className="rounded-lg bg-emerald-600 px-3 py-1 text-xs font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
                          >
                            {confirmLoadingId === inv.id ? "..." : "Tasdiqlash"}
                          </button>
                          <button
                            onClick={(e) => openReject(e, inv)}
                            className="rounded-lg border border-red-300 px-3 py-1 text-xs font-medium text-red-600 hover:bg-red-50 dark:border-red-800 dark:text-red-400 dark:hover:bg-red-950"
                          >
                            Rad etish
                          </button>
                        </>
                      )}
                      {isAdmin && inv.status === "pending" && (
                        <button
                          onClick={(e) => openEdit(e, inv)}
                          className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1 text-xs font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
                        >
                          Tahrirlash
                        </button>
                      )}
                      {isAdmin && inv.status === "pending" && (
                        <button
                          onClick={(e) => openCancel(e, inv)}
                          className="rounded-lg border border-red-300 px-3 py-1 text-xs font-medium text-red-600 hover:bg-red-50 dark:border-red-800 dark:text-red-400 dark:hover:bg-red-950"
                        >
                          Bekor qilish
                        </button>
                      )}
                      <button
                        onClick={(e) => openReceipt(e, inv.id)}
                        disabled={receiptLoading}
                        title="Chekni ko'rish"
                        className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700 disabled:opacity-50 dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
                      >
                        <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2">
                          <path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7Z" strokeLinecap="round" strokeLinejoin="round" />
                          <circle cx="12" cy="12" r="3" strokeLinecap="round" strokeLinejoin="round" />
                        </svg>
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {detailInvoices.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-4 py-6 text-center text-zinc-400">
                    Bu holatda invoys yo&apos;q
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </section>
      </div>

      <Modal open={showCreateModal} onClose={() => setShowCreateModal(false)}>
        <h3 className="text-sm font-medium text-black dark:text-white">Invoys yaratish</h3>
        <form onSubmit={handleCreateInvoice} className="mt-4 flex flex-col gap-2">
          <select
            required
            value={invChildId}
            onChange={(e) => setInvChildId(e.target.value)}
            className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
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
            type="month"
            value={invPeriod}
            onChange={(e) => setInvPeriod(e.target.value)}
            className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          />
          <input
            required
            type="number"
            min="1"
            step="0.01"
            value={invAmount}
            onChange={(e) => setInvAmount(e.target.value)}
            placeholder="Summa (so'm)"
            className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          />
          <textarea
            value={invComment}
            onChange={(e) => setInvComment(e.target.value)}
            placeholder="Izoh (ixtiyoriy)"
            rows={2}
            className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          />
          <div className="mt-2 flex gap-2">
            <button className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-3 py-1.5 text-sm font-medium text-white hover:brightness-110">
              Yaratish
            </button>
            <button
              type="button"
              onClick={() => setShowCreateModal(false)}
              className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              Bekor
            </button>
          </div>
        </form>
      </Modal>

      <Modal open={showGenerateModal} onClose={() => setShowGenerateModal(false)}>
        <h3 className="text-sm font-medium text-black dark:text-white">Oylik generatsiya</h3>
        <p className="mt-1 text-xs text-[var(--color-muted)]">
          Guruh tanlansa faqat o&apos;sha guruh, aks holda barcha bolalar uchun invoys yaratiladi.
        </p>
        <form onSubmit={handleGenerate} className="mt-4 flex flex-col gap-2">
          <input
            required
            type="month"
            value={genPeriod}
            onChange={(e) => setGenPeriod(e.target.value)}
            className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          />
          <input
            required
            type="number"
            min="1"
            step="0.01"
            value={genAmount}
            onChange={(e) => setGenAmount(e.target.value)}
            placeholder="Summa (so'm)"
            className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          />
          <select
            value={genGroupId}
            onChange={(e) => setGenGroupId(e.target.value)}
            className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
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
            className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          />
          <div className="mt-2 flex gap-2">
            <button className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-3 py-1.5 text-sm font-medium text-white hover:brightness-110">
              Generatsiya qilish
            </button>
            <button
              type="button"
              onClick={() => setShowGenerateModal(false)}
              className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              Bekor
            </button>
          </div>
        </form>
      </Modal>

      {receipt && (
        <div
          onClick={() => setReceipt(null)}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4"
        >
          <div
            id="receipt-printable"
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-sm rounded-2xl bg-white p-6 font-mono shadow-xl dark:bg-zinc-950"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold tracking-wide text-black dark:text-white">
                TO&apos;LOV CHEKI
              </h3>
              <div className="flex items-center gap-2 print:hidden">
                <button
                  onClick={() => window.print()}
                  title="Yuklab olish"
                  className="text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200"
                >
                  <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2">
                    <path
                      d="M12 3v12m0 0-4-4m4 4 4-4M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                </button>
                <button
                  onClick={() => setReceipt(null)}
                  className="text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200"
                >
                  ✕
                </button>
              </div>
            </div>

            <div className="mt-4 border-t border-dashed border-[var(--color-panel-border)] pt-4 dark:border-zinc-700" />

            <dl className="flex flex-col gap-2 text-sm">
              <div className="flex justify-between gap-4">
                <dt className="text-[var(--color-muted)]">Farzand</dt>
                <dd className="text-right text-black dark:text-zinc-100">
                  {receipt.child_first_name} {receipt.child_last_name}
                </dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-[var(--color-muted)]">Davr</dt>
                <dd className="text-right text-black dark:text-zinc-100">{receipt.period}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-[var(--color-muted)]">Summa</dt>
                <dd className="text-right text-black dark:text-zinc-100">{formatSom(receipt.amount)}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-[var(--color-muted)]">Holati</dt>
                <dd className="text-right text-black dark:text-zinc-100">
                  {STATUS_LABELS[receipt.status] ?? receipt.status}
                </dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-[var(--color-muted)]">Yaratilgan</dt>
                <dd className="text-right text-black dark:text-zinc-100">
                  {formatDateTime(receipt.created_at)}
                </dd>
              </div>
              {receipt.paid_at && (
                <div className="flex justify-between gap-4">
                  <dt className="text-[var(--color-muted)]">To&apos;langan</dt>
                  <dd className="text-right text-black dark:text-zinc-100">
                    {formatDateTime(receipt.paid_at)}
                  </dd>
                </div>
              )}
              {receipt.comment && (
                <div className="flex justify-between gap-4">
                  <dt className="text-[var(--color-muted)]">Izoh</dt>
                  <dd className="text-right text-black dark:text-zinc-100">{receipt.comment}</dd>
                </div>
              )}
              {receipt.cancel_comment && (
                <div className="flex justify-between gap-4">
                  <dt className="text-[var(--color-muted)]">Bekor qilish sababi</dt>
                  <dd className="text-right text-black dark:text-zinc-100">{receipt.cancel_comment}</dd>
                </div>
              )}
              {(() => {
                const p = receipt.payments.find((x) => x.status === "paid" || x.status === "pending_review");
                if (!p) return null;
                return (
                  <>
                    <div className="flex justify-between gap-4">
                      <dt className="text-[var(--color-muted)]">To&apos;lov usuli</dt>
                      <dd className="text-right text-black dark:text-zinc-100">
                        {METHOD_LABELS[p.gateway] ?? p.gateway}
                      </dd>
                    </div>
                    {p.recorded_by_name && (
                      <div className="flex justify-between gap-4">
                        <dt className="text-[var(--color-muted)]">Kim kiritdi</dt>
                        <dd className="text-right text-black dark:text-zinc-100">{p.recorded_by_name}</dd>
                      </div>
                    )}
                    {p.note && (
                      <div className="flex justify-between gap-4">
                        <dt className="text-[var(--color-muted)]">To&apos;lov izohi</dt>
                        <dd className="text-right text-black dark:text-zinc-100">{p.note}</dd>
                      </div>
                    )}
                  </>
                );
              })()}
            </dl>

            <div className="mt-4 border-t border-dashed border-[var(--color-panel-border)] pt-3 dark:border-zinc-700">
              <p className="text-center text-xs text-zinc-400">№ {receipt.id.slice(0, 8).toUpperCase()}</p>
            </div>
          </div>
        </div>
      )}

      {cancelTarget && (
        <div
          onClick={() => setCancelTarget(null)}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl dark:bg-zinc-950"
          >
            <h3 className="text-sm font-medium text-black dark:text-white">Invoysni bekor qilish</h3>
            <form onSubmit={submitCancel} className="mt-4 flex flex-col gap-2">
              <label className="text-sm font-medium text-zinc-700 dark:text-zinc-300">
                Bekor qilish sababi
              </label>
              <textarea
                required
                value={cancelComment}
                onChange={(e) => setCancelComment(e.target.value)}
                placeholder="Nima uchun bekor qilinmoqda?"
                rows={2}
                className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              {cancelError && <p className="text-sm text-red-600 dark:text-red-400">{cancelError}</p>}
              <div className="mt-2 flex gap-2">
                <button
                  type="submit"
                  disabled={cancelSaving}
                  className="rounded-lg bg-red-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-red-700 disabled:opacity-50"
                >
                  {cancelSaving ? "Saqlanmoqda..." : "Tasdiqlash"}
                </button>
                <button
                  type="button"
                  onClick={() => setCancelTarget(null)}
                  className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
                >
                  Bekor
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {editTarget && (
        <div
          onClick={() => setEditTarget(null)}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl dark:bg-zinc-950"
          >
            <h3 className="text-sm font-medium text-black dark:text-white">Summani tahrirlash</h3>
            <form onSubmit={submitEdit} className="mt-4 flex flex-col gap-2">
              <label className="text-sm font-medium text-zinc-700 dark:text-zinc-300">Yangi summa (so&apos;m)</label>
              <input
                required
                type="number"
                min="1"
                step="0.01"
                value={editAmount}
                onChange={(e) => setEditAmount(e.target.value)}
                className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              {editError && <p className="text-sm text-red-600 dark:text-red-400">{editError}</p>}
              <div className="mt-2 flex gap-2">
                <button
                  type="submit"
                  disabled={editSaving}
                  className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-3 py-1.5 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
                >
                  {editSaving ? "Saqlanmoqda..." : "Saqlash"}
                </button>
                <button
                  type="button"
                  onClick={() => setEditTarget(null)}
                  className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
                >
                  Bekor
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {recordTarget && (
        <div
          onClick={() => setRecordTarget(null)}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl dark:bg-zinc-950"
          >
            <h3 className="text-sm font-medium text-black dark:text-white">To&apos;lovni qayd etish</h3>
            <p className="mt-1 text-xs text-[var(--color-muted)]">
              {isAdmin
                ? "Tasdiqlagach invoys darhol \"to'landi\" holatiga o'tadi."
                : "Admin tasdiqlagach invoys \"to'landi\" holatiga o'tadi."}
            </p>
            <form onSubmit={submitRecord} className="mt-4 flex flex-col gap-2">
              <label className="text-sm font-medium text-zinc-700 dark:text-zinc-300">To&apos;lov usuli</label>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setRecordMethod("cash")}
                  className={`flex-1 rounded-lg border px-3 py-1.5 text-sm ${
                    recordMethod === "cash"
                      ? "border-[var(--color-brand-border)] bg-[var(--color-brand)] text-white dark:border-[var(--color-brand-border)] dark:bg-[var(--color-brand)] dark:text-white"
                      : "border-[var(--color-panel-border)] text-zinc-700 dark:border-zinc-700 dark:text-zinc-300"
                  }`}
                >
                  Naqd
                </button>
                <button
                  type="button"
                  onClick={() => setRecordMethod("bank_transfer")}
                  className={`flex-1 rounded-lg border px-3 py-1.5 text-sm ${
                    recordMethod === "bank_transfer"
                      ? "border-[var(--color-brand-border)] bg-[var(--color-brand)] text-white dark:border-[var(--color-brand-border)] dark:bg-[var(--color-brand)] dark:text-white"
                      : "border-[var(--color-panel-border)] text-zinc-700 dark:border-zinc-700 dark:text-zinc-300"
                  }`}
                >
                  Bank o&apos;tkazmasi
                </button>
              </div>
              {recordMethod === "bank_transfer" && (
                <>
                  <label className="text-sm font-medium text-zinc-700 dark:text-zinc-300">
                    Kvitansiyadagi to&apos;langan sana
                  </label>
                  <input
                    type="date"
                    required
                    value={recordPaidDate}
                    onChange={(e) => setRecordPaidDate(e.target.value)}
                    className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                  />
                </>
              )}
              <textarea
                value={recordNote}
                onChange={(e) => setRecordNote(e.target.value)}
                placeholder="Izoh (ixtiyoriy)"
                rows={2}
                className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              {recordError && <p className="text-sm text-red-600 dark:text-red-400">{recordError}</p>}
              <div className="mt-2 flex gap-2">
                <button
                  type="submit"
                  disabled={recordSaving}
                  className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-3 py-1.5 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
                >
                  {recordSaving ? "Saqlanmoqda..." : "Qayd etish"}
                </button>
                <button
                  type="button"
                  onClick={() => setRecordTarget(null)}
                  className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
                >
                  Bekor
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {rejectTarget && (
        <div
          onClick={() => setRejectTarget(null)}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl dark:bg-zinc-950"
          >
            <h3 className="text-sm font-medium text-black dark:text-white">To&apos;lovni rad etish</h3>
            <form onSubmit={submitReject} className="mt-4 flex flex-col gap-2">
              <label className="text-sm font-medium text-zinc-700 dark:text-zinc-300">Rad etish sababi</label>
              <textarea
                required
                value={rejectComment}
                onChange={(e) => setRejectComment(e.target.value)}
                placeholder="Nima uchun rad etilmoqda?"
                rows={2}
                className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              {rejectError && <p className="text-sm text-red-600 dark:text-red-400">{rejectError}</p>}
              <div className="mt-2 flex gap-2">
                <button
                  type="submit"
                  disabled={rejectSaving}
                  className="rounded-lg bg-red-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-red-700 disabled:opacity-50"
                >
                  {rejectSaving ? "Saqlanmoqda..." : "Tasdiqlash"}
                </button>
                <button
                  type="button"
                  onClick={() => setRejectTarget(null)}
                  className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
                >
                  Bekor
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AppShell>
  );
}
