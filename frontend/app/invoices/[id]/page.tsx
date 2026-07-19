"use client";

import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { ApiError, type InvoiceDetailOut, cancelInvoice, getCheckout, getInvoice } from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

const STATUS_LABELS: Record<string, string> = {
  pending: "Kutilmoqda",
  paid: "To'langan",
  cancelled: "Bekor qilingan",
};

const PAYMENT_STATUS_LABELS: Record<string, string> = {
  pending: "Kutilmoqda",
  paid: "To'landi",
  cancelled: "Bekor qilindi",
};

function statusBadgeClass(status: string) {
  if (status === "paid") {
    return "rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700 dark:bg-emerald-950 dark:text-emerald-400";
  }
  if (status === "cancelled") {
    return "rounded-full bg-zinc-100 px-2 py-0.5 text-xs font-medium text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400";
  }
  return "rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-700 dark:bg-amber-950 dark:text-amber-400";
}

export default function InvoiceDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user, token, loading } = useCurrentUser();
  const [invoice, setInvoice] = useState<InvoiceDetailOut | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [payLoading, setPayLoading] = useState(false);

  const [cancelling, setCancelling] = useState(false);
  const [cancelComment, setCancelComment] = useState("");
  const [cancelSaving, setCancelSaving] = useState(false);

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      setInvoice(await getInvoice(token, id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, id]);

  useEffect(() => {
    reload();
  }, [reload]);

  async function handlePay() {
    if (!token) return;
    setError(null);
    setPayLoading(true);
    try {
      const { checkout_url } = await getCheckout(token, id);
      window.open(checkout_url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "To'lov havolasini olishda xatolik");
    } finally {
      setPayLoading(false);
    }
  }

  async function handleCancel(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    setCancelSaving(true);
    try {
      await cancelInvoice(token, id, cancelComment);
      setCancelling(false);
      setCancelComment("");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Bekor qilishda xatolik");
    } finally {
      setCancelSaving(false);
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

      <main className="mx-auto max-w-2xl px-6 py-10">
        <button
          onClick={() => router.push("/invoices")}
          className="mb-4 text-sm text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-50"
        >
          ← To&apos;lovlar ro&apos;yxatiga qaytish
        </button>

        {error && (
          <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
            {error}
          </p>
        )}

        {invoice && (
          <>
            <section className="rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-medium text-zinc-950 dark:text-zinc-50">
                  {invoice.child_first_name} {invoice.child_last_name}
                </h2>
                <span className={statusBadgeClass(invoice.status)}>
                  {STATUS_LABELS[invoice.status] ?? invoice.status}
                </span>
              </div>
              <dl className="mt-4 grid grid-cols-2 gap-y-3 text-sm">
                <dt className="text-zinc-500 dark:text-zinc-400">Davr</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">{invoice.period}</dd>

                <dt className="text-zinc-500 dark:text-zinc-400">Summa</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">
                  {Number(invoice.amount).toLocaleString("uz-UZ")} so&apos;m
                </dd>

                <dt className="text-zinc-500 dark:text-zinc-400">Yaratilgan sana</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">
                  {new Date(invoice.created_at).toLocaleDateString("uz-UZ")}
                </dd>

                {invoice.comment && (
                  <>
                    <dt className="text-zinc-500 dark:text-zinc-400">Izoh</dt>
                    <dd className="text-zinc-900 dark:text-zinc-100">{invoice.comment}</dd>
                  </>
                )}

                {invoice.cancel_comment && (
                  <>
                    <dt className="text-zinc-500 dark:text-zinc-400">Bekor qilish sababi</dt>
                    <dd className="text-zinc-900 dark:text-zinc-100">{invoice.cancel_comment}</dd>
                  </>
                )}
              </dl>

              <div className="mt-5 flex gap-2">
                {invoice.status !== "paid" && user.role === "parent" && (
                  <button
                    onClick={handlePay}
                    disabled={payLoading}
                    className="rounded-lg bg-zinc-950 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800 disabled:opacity-60 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200"
                  >
                    {payLoading ? "Yuklanmoqda..." : "To'lash"}
                  </button>
                )}

                {invoice.status === "pending" && user.role === "tenant_admin" && !cancelling && (
                  <button
                    onClick={() => setCancelling(true)}
                    className="rounded-lg border border-red-300 px-4 py-2 text-sm font-medium text-red-600 hover:bg-red-50 dark:border-red-800 dark:text-red-400 dark:hover:bg-red-950"
                  >
                    Bekor qilish
                  </button>
                )}
              </div>

              {cancelling && (
                <form onSubmit={handleCancel} className="mt-4 flex flex-col gap-2 border-t border-zinc-100 pt-4 dark:border-zinc-900">
                  <label className="text-sm font-medium text-zinc-950 dark:text-zinc-50">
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
                  <div className="flex gap-2">
                    <button
                      type="submit"
                      disabled={cancelSaving}
                      className="rounded-lg bg-red-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-red-700 disabled:opacity-60"
                    >
                      {cancelSaving ? "Bekor qilinmoqda..." : "Tasdiqlash"}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setCancelling(false);
                        setCancelComment("");
                      }}
                      className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
                    >
                      Yopish
                    </button>
                  </div>
                </form>
              )}
            </section>

            <section className="mt-6 rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
              <h2 className="text-base font-medium text-zinc-950 dark:text-zinc-50">To&apos;lovlar tarixi</h2>
              <ul className="mt-3 flex flex-col gap-2">
                {invoice.payments.map((p) => (
                  <li key={p.id} className="flex justify-between text-sm">
                    <span className="text-zinc-900 dark:text-zinc-100">
                      {p.gateway} {p.external_id ? `(${p.external_id})` : ""}
                    </span>
                    <span className="text-zinc-500 dark:text-zinc-400">
                      {PAYMENT_STATUS_LABELS[p.status] ?? p.status}
                    </span>
                  </li>
                ))}
                {invoice.payments.length === 0 && (
                  <li className="text-sm text-zinc-400">Hozircha to&apos;lovlar yo&apos;q</li>
                )}
              </ul>
            </section>
          </>
        )}
      </main>
    </div>
  );
}
