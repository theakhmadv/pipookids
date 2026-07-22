"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import {
  ApiError,
  type AttendanceReportOut,
  type ChildOut,
  type FinanceReportOut,
  type GroupOut,
  type InvoiceDetailOut,
  type InvoiceOut,
  cancelInvoice,
  confirmManualPayment,
  getAttendanceReport,
  getFinanceReport,
  getInvoice,
  listChildren,
  listGroups,
  listInvoices,
  rejectManualPayment,
} from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

type StatusTab = "paid" | "pending" | "pending_confirmation" | "cancelled";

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

const TAB_ORDER: StatusTab[] = ["paid", "pending", "pending_confirmation", "cancelled"];

const TAB_STYLES: Record<StatusTab, { active: string; icon: string; dot: string }> = {
  paid: {
    active: "border-emerald-500 bg-emerald-50 dark:bg-emerald-950",
    icon: "text-emerald-600 dark:text-emerald-400",
    dot: "bg-emerald-500",
  },
  pending: {
    active: "border-amber-500 bg-amber-50 dark:bg-amber-950",
    icon: "text-amber-600 dark:text-amber-400",
    dot: "bg-amber-500",
  },
  pending_confirmation: {
    active: "border-sky-500 bg-sky-50 dark:bg-sky-950",
    icon: "text-sky-600 dark:text-sky-400",
    dot: "bg-sky-500",
  },
  cancelled: {
    active: "border-zinc-400 bg-zinc-100 dark:bg-zinc-800",
    icon: "text-zinc-600 dark:text-zinc-400",
    dot: "bg-zinc-400",
  },
};

function currentPeriod(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

function formatSom(value: string): string {
  return `${Number(value).toLocaleString("uz-UZ")} so'm`;
}

function formatDate(value: string): string {
  return new Date(value).toLocaleDateString("uz-UZ", { day: "2-digit", month: "2-digit", year: "numeric" });
}

export default function ReportsPage() {
  const { user, token, loading } = useCurrentUser();
  const [period, setPeriod] = useState(currentPeriod());
  const [groupId, setGroupId] = useState("");
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [children, setChildren] = useState<ChildOut[]>([]);
  const [invoices, setInvoices] = useState<InvoiceOut[]>([]);
  const [finance, setFinance] = useState<FinanceReportOut | null>(null);
  const [attendance, setAttendance] = useState<AttendanceReportOut | null>(null);
  const [activeTab, setActiveTab] = useState<StatusTab>("paid");
  const [error, setError] = useState<string | null>(null);

  const [receipt, setReceipt] = useState<InvoiceDetailOut | null>(null);
  const [receiptLoading, setReceiptLoading] = useState(false);

  const [cancelTarget, setCancelTarget] = useState<InvoiceOut | null>(null);
  const [cancelComment, setCancelComment] = useState("");
  const [cancelSaving, setCancelSaving] = useState(false);
  const [cancelError, setCancelError] = useState<string | null>(null);

  const [rejectTarget, setRejectTarget] = useState<InvoiceOut | null>(null);
  const [rejectComment, setRejectComment] = useState("");
  const [rejectSaving, setRejectSaving] = useState(false);
  const [rejectError, setRejectError] = useState<string | null>(null);
  const [confirmLoadingId, setConfirmLoadingId] = useState<string | null>(null);

  const reload = useCallback(async () => {
    if (!token) return;
    setError(null);
    try {
      const [groupsData, childrenData, invoicesData, financeData, attendanceData] = await Promise.all([
        listGroups(token),
        listChildren(token),
        listInvoices(token),
        getFinanceReport(token, period, groupId || undefined),
        getAttendanceReport(token, period, groupId || undefined),
      ]);
      setGroups(groupsData);
      setChildren(childrenData);
      setInvoices(invoicesData);
      setFinance(financeData);
      setAttendance(attendanceData);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Hisobotni yuklashda xatolik");
    }
  }, [token, period, groupId]);

  useEffect(() => {
    reload();
  }, [reload]);

  const childMap = useMemo(() => {
    const map = new Map<string, ChildOut>();
    for (const c of children) map.set(c.id, c);
    return map;
  }, [children]);

  const detailInvoices = useMemo(() => {
    return invoices
      .filter((inv) => inv.period === period && inv.status === activeTab)
      .filter((inv) => {
        if (!groupId) return true;
        const child = childMap.get(inv.child_id);
        return child?.group_id === groupId;
      })
      .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
  }, [invoices, period, activeTab, groupId, childMap]);

  async function openReceipt(invoiceId: string) {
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

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-zinc-50 dark:bg-black">
        <p className="text-sm text-zinc-500 dark:text-zinc-400">Yuklanmoqda...</p>
      </div>
    );
  }
  if (!user) return null;

  if (user.role !== "tenant_admin") {
    return (
      <div className="min-h-screen bg-zinc-50 dark:bg-black">
        <AppHeader active="/reports" role={user.role} />
        <main className="mx-auto max-w-2xl px-6 py-10">
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            Bu bo&apos;lim faqat bog&apos;cha admin uchun mavjud.
          </p>
        </main>
      </div>
    );
  }

  const tabTotals: Record<StatusTab, { amount: string; count: number }> = {
    paid: { amount: finance?.total_paid ?? "0", count: finance?.breakdown.find((b) => b.status === "paid")?.count ?? 0 },
    pending: {
      amount: finance?.total_pending ?? "0",
      count: finance?.breakdown.find((b) => b.status === "pending")?.count ?? 0,
    },
    pending_confirmation: {
      amount: finance?.total_pending_confirmation ?? "0",
      count: finance?.breakdown.find((b) => b.status === "pending_confirmation")?.count ?? 0,
    },
    cancelled: {
      amount: finance?.total_cancelled ?? "0",
      count: finance?.breakdown.find((b) => b.status === "cancelled")?.count ?? 0,
    },
  };

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-black">
      <AppHeader active="/reports" role={user.role} />

      <main className="mx-auto max-w-4xl px-6 py-10">
        <div className="mb-6 flex items-end justify-between gap-4">
          <div>
            <h1 className="text-xl font-semibold text-zinc-950 dark:text-zinc-50">Hisobotlar</h1>
            <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">Moliya va davomat bo&apos;yicha umumiy ko&apos;rinish</p>
          </div>
          <div className="flex items-center gap-2">
            <input
              type="month"
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
              className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
            />
            <select
              value={groupId}
              onChange={(e) => setGroupId(e.target.value)}
              className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
            >
              <option value="">Barcha guruhlar</option>
              {groups.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name}
                </option>
              ))}
            </select>
          </div>
        </div>

        {error && (
          <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
            {error}
          </p>
        )}

        <section>
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Moliya</h2>
            {finance && (
              <p className="text-xs text-zinc-500 dark:text-zinc-400">
                Jami hisoblangan: <span className="font-medium text-zinc-700 dark:text-zinc-300">{formatSom(finance.total_invoiced)}</span>
              </p>
            )}
          </div>

          <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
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
                      : "border-zinc-200 bg-white hover:bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-950 dark:hover:bg-zinc-900"
                  }`}
                >
                  <div className="flex items-center gap-1.5">
                    <span className={`h-2 w-2 rounded-full ${style.dot}`} />
                    <p className="text-xs text-zinc-500 dark:text-zinc-400">{STATUS_LABELS[tab]}</p>
                  </div>
                  <p className="mt-2 text-base font-semibold text-zinc-950 dark:text-zinc-50">
                    {formatSom(totals.amount)}
                  </p>
                  <p className="mt-0.5 text-xs text-zinc-400">{totals.count} ta invoys</p>
                </button>
              );
            })}
          </div>

          <div className="mt-4 rounded-2xl border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-950">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="text-zinc-500 dark:text-zinc-400">
                  <th className="px-4 pb-2 pt-4 font-medium">Bola</th>
                  <th className="px-4 pb-2 pt-4 font-medium">Davr</th>
                  <th className="px-4 pb-2 pt-4 font-medium">Summa</th>
                  <th className="px-4 pb-2 pt-4 font-medium">Yaratilgan</th>
                  <th className="px-4 pb-2 pt-4 font-medium"></th>
                </tr>
              </thead>
              <tbody>
                {detailInvoices.map((inv) => {
                  const child = childMap.get(inv.child_id);
                  return (
                    <tr key={inv.id} className="border-t border-zinc-100 dark:border-zinc-900">
                      <td className="px-4 py-2.5 text-zinc-900 dark:text-zinc-100">
                        {child ? `${child.first_name} ${child.last_name}` : "—"}
                      </td>
                      <td className="px-4 py-2.5 text-zinc-900 dark:text-zinc-100">{inv.period}</td>
                      <td className="px-4 py-2.5 text-zinc-900 dark:text-zinc-100">
                        {formatSom(inv.amount)}
                      </td>
                      <td className="px-4 py-2.5 text-zinc-500 dark:text-zinc-400">{formatDate(inv.created_at)}</td>
                      <td className="px-4 py-2.5">
                        <div className="flex items-center justify-end gap-2">
                          {activeTab === "pending" && (
                            <button
                              onClick={(e) => openCancel(e, inv)}
                              className="rounded-lg border border-red-300 px-3 py-1 text-xs font-medium text-red-600 hover:bg-red-50 dark:border-red-800 dark:text-red-400 dark:hover:bg-red-950"
                            >
                              Bekor qilish
                            </button>
                          )}
                          {activeTab === "pending_confirmation" && (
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
                          <button
                            onClick={() => openReceipt(inv.id)}
                            disabled={receiptLoading}
                            title="Tafsilotni ko'rish"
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
                  );
                })}
                {detailInvoices.length === 0 && (
                  <tr>
                    <td colSpan={5} className="px-4 py-6 text-center text-zinc-400">
                      Bu holatda invoys yo&apos;q
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        <section className="mt-8">
          <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Davomat</h2>
          <div className="mt-3 rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
            <div className="flex flex-col gap-4">
              {attendance?.groups.map((g) => (
                <div key={g.group_id ?? "no-group"}>
                  <div className="flex items-center justify-between text-sm">
                    <span className="font-medium text-zinc-900 dark:text-zinc-100">{g.group_name}</span>
                    <span className="text-zinc-500 dark:text-zinc-400">
                      {g.present_count}/{g.total_marks} keldi &middot;{" "}
                      <span className="font-medium text-zinc-700 dark:text-zinc-300">{g.present_rate}%</span>
                    </span>
                  </div>
                  <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
                    <div
                      className="h-full rounded-full bg-emerald-500"
                      style={{ width: `${Math.min(100, g.present_rate)}%` }}
                    />
                  </div>
                </div>
              ))}
              {attendance && attendance.groups.length === 0 && (
                <p className="py-4 text-center text-sm text-zinc-400">Bu davrda davomat belgilanmagan</p>
              )}
            </div>
          </div>
        </section>
      </main>

      {receipt && (
        <div
          onClick={() => setReceipt(null)}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-sm rounded-2xl bg-white p-6 font-mono shadow-xl dark:bg-zinc-950"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold tracking-wide text-zinc-950 dark:text-zinc-50">
                INVOYS TAFSILOTI
              </h3>
              <button
                onClick={() => setReceipt(null)}
                className="text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200"
              >
                ✕
              </button>
            </div>

            <div className="mt-4 border-t border-dashed border-zinc-300 pt-4 dark:border-zinc-700" />

            <dl className="flex flex-col gap-2 text-sm">
              <div className="flex justify-between gap-4">
                <dt className="text-zinc-500 dark:text-zinc-400">Farzand</dt>
                <dd className="text-right text-zinc-900 dark:text-zinc-100">
                  {receipt.child_first_name} {receipt.child_last_name}
                </dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-zinc-500 dark:text-zinc-400">Davr</dt>
                <dd className="text-right text-zinc-900 dark:text-zinc-100">{receipt.period}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-zinc-500 dark:text-zinc-400">Summa</dt>
                <dd className="text-right text-zinc-900 dark:text-zinc-100">{formatSom(receipt.amount)}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-zinc-500 dark:text-zinc-400">Holati</dt>
                <dd className="text-right text-zinc-900 dark:text-zinc-100">
                  {STATUS_LABELS[receipt.status] ?? receipt.status}
                </dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-zinc-500 dark:text-zinc-400">Yaratilgan</dt>
                <dd className="text-right text-zinc-900 dark:text-zinc-100">{formatDate(receipt.created_at)}</dd>
              </div>
              {receipt.paid_at && (
                <div className="flex justify-between gap-4">
                  <dt className="text-zinc-500 dark:text-zinc-400">To&apos;langan</dt>
                  <dd className="text-right text-zinc-900 dark:text-zinc-100">{formatDate(receipt.paid_at)}</dd>
                </div>
              )}
              {receipt.comment && (
                <div className="flex justify-between gap-4">
                  <dt className="text-zinc-500 dark:text-zinc-400">Izoh</dt>
                  <dd className="text-right text-zinc-900 dark:text-zinc-100">{receipt.comment}</dd>
                </div>
              )}
              {receipt.cancel_comment && (
                <div className="flex justify-between gap-4">
                  <dt className="text-zinc-500 dark:text-zinc-400">Bekor qilish sababi</dt>
                  <dd className="text-right text-zinc-900 dark:text-zinc-100">{receipt.cancel_comment}</dd>
                </div>
              )}
              {(() => {
                const p = receipt.payments.find((x) => x.status === "paid" || x.status === "pending_review");
                if (!p) return null;
                return (
                  <>
                    <div className="flex justify-between gap-4">
                      <dt className="text-zinc-500 dark:text-zinc-400">To&apos;lov usuli</dt>
                      <dd className="text-right text-zinc-900 dark:text-zinc-100">
                        {METHOD_LABELS[p.gateway] ?? p.gateway}
                      </dd>
                    </div>
                    {p.recorded_by_name && (
                      <div className="flex justify-between gap-4">
                        <dt className="text-zinc-500 dark:text-zinc-400">Kim kiritdi</dt>
                        <dd className="text-right text-zinc-900 dark:text-zinc-100">{p.recorded_by_name}</dd>
                      </div>
                    )}
                  </>
                );
              })()}
            </dl>

            <div className="mt-4 border-t border-dashed border-zinc-300 pt-3 dark:border-zinc-700">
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
            <h3 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Invoysni bekor qilish</h3>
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
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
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
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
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
            <h3 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">To&apos;lovni rad etish</h3>
            <form onSubmit={submitReject} className="mt-4 flex flex-col gap-2">
              <label className="text-sm font-medium text-zinc-700 dark:text-zinc-300">Rad etish sababi</label>
              <textarea
                required
                value={rejectComment}
                onChange={(e) => setRejectComment(e.target.value)}
                placeholder="Nima uchun rad etilmoqda?"
                rows={2}
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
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
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
                >
                  Bekor
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
