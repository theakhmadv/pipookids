"use client";

import { useCallback, useMemo, useState } from "react";
import { DetailRow } from "@/components/DetailRow";
import { useAuth } from "@/components/AuthProvider";
import { Modal } from "@/components/Modal";
import { RowActionsMenu, type RowAction } from "@/components/RowActionsMenu";
import { SidePanel } from "@/components/SidePanel";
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
import { useAutoReload } from "@/lib/useAutoReload";

// Kartalar invoyslarni emas, pulni guruhlaydi: "Kutilmoqda" — yig'ilishi kerak
// bo'lgan qarz, "To'langan" — haqiqatda tushgan pul. Qisman to'langan invoys
// ikkalasiga ham o'z ulushi bilan kiradi, shuning uchun alohida tab kerak emas.
type StatusTab = "pending" | "pending_confirmation" | "paid" | "cancelled";

// "Barcha oylar" tanlanganda bir necha yillik invoyslar kelishi mumkin. Chegara
// backend'dagi maksimum bilan bir xil — unga yetib qolinsa foydalanuvchiga
// davr bo'yicha filtrlash taklif qilinadi.
const INVOICE_FETCH_LIMIT = 3000;

const SOURCE_LABELS: Record<string, string> = {
  bulk: "Oylik",
  manual: "Qo'shimcha",
};

const STATUS_LABELS: Record<string, string> = {
  pending: "Kutilmoqda",
  partially_paid: "Qisman to'langan",
  pending_confirmation: "Tasdiqlanishi kutilmoqda",
  paid: "To'langan",
  cancelled: "Bekor qilingan",
};

const PAYMENT_STATUS_LABELS: Record<string, string> = {
  paid: "Qabul qilindi",
  pending: "Kutilmoqda",
  pending_review: "Tasdiqlanishi kutilmoqda",
  rejected: "Rad etildi",
  cancelled: "Bekor qilindi",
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

/** Invoys bo'yicha to'lanishi qolgan summa. */
function remainingOf(inv: { amount: string; paid_amount: string }): number {
  return Number(inv.amount) - Number(inv.paid_amount);
}

/** Qoldiqning tasdiqlanishini kutayotgan qismi.
 *
 * Kvitansiya qarzning bir qismiga kelgan bo'lishi mumkin: 412 000 lik hisobga
 * 206 000. Qolgani hamon oddiy qarz, shuning uchun bitta hisob ikkala
 * kartochkada ham turishi mumkin. */
function awaitingOf(inv: { amount: string; paid_amount: string; pending_amount: string }): number {
  return Math.min(Number(inv.pending_amount), remainingOf(inv));
}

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
  const { user, token, loading } = useAuth();
  const [invoices, setInvoices] = useState<InvoiceOut[]>([]);
  const [children, setChildren] = useState<ChildOut[]>([]);
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Bo'sh qiymat — "Barcha oylar"
  const [period, setPeriod] = useState(currentPeriod());
  const [truncated, setTruncated] = useState(false);
  const [groupId, setGroupId] = useState("");
  const [childQuery, setChildQuery] = useState("");
  const [activeTab, setActiveTab] = useState<StatusTab>("pending");

  const [invChildId, setInvChildId] = useState("");
  const [invPeriod, setInvPeriod] = useState("");
  const [invAmount, setInvAmount] = useState("");
  const [invComment, setInvComment] = useState("");

  const [genPeriod, setGenPeriod] = useState("");
  const [genAmount, setGenAmount] = useState("");
  const [genGroupId, setGenGroupId] = useState("");
  const [genComment, setGenComment] = useState("");
  const [generating, setGenerating] = useState(false);

  const [showCreatePanel, setShowCreatePanel] = useState(false);
  const [showGeneratePanel, setShowGeneratePanel] = useState(false);

  const [detailId, setDetailId] = useState<string | null>(null);
  const [detail, setDetail] = useState<InvoiceDetailOut | null>(null);

  const [payLoadingId, setPayLoadingId] = useState<string | null>(null);
  const [partialTarget, setPartialTarget] = useState<InvoiceOut | null>(null);
  const [partialAmount, setPartialAmount] = useState("");
  const [partialError, setPartialError] = useState<string | null>(null);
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
  const [recordAmount, setRecordAmount] = useState("");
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
      // period bo'sh bo'lsa — barcha oylar. Bunda ancha ko'p qator kelishi mumkin
      // (150 bola × 12 oy ≈ 1800), shuning uchun chegara baland olinadi va unga
      // yetib qolinsa foydalanuvchi ogohlantiriladi.
      const tasks: Promise<unknown>[] = [
        listInvoices(token, { period: period || undefined, limit: INVOICE_FETCH_LIMIT }),
        listChildren(token, { limit: 500 }),
      ];
      if (isAdmin) {
        tasks.push(listGroups(token));
      }
      const results = await Promise.all(tasks);
      const loaded = results[0] as InvoiceOut[];
      setInvoices(loaded);
      setTruncated(loaded.length >= INVOICE_FETCH_LIMIT);
      setChildren(results[1] as ChildOut[]);
      if (isAdmin) {
        setGroups(results[2] as GroupOut[]);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, isAdmin, period]);

  useAutoReload(reload);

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
    const q = childQuery.trim().toLowerCase();
    return invoices.filter((inv) => {
      // period bo'sh — barcha oylar ko'rsatiladi
      if (period && inv.period !== period) return false;
      const child = childMap.get(inv.child_id);
      if (isAdmin && groupId && child?.group_id !== groupId) return false;
      if (q) {
        const fullName = child ? `${child.first_name} ${child.last_name}`.toLowerCase() : "";
        const pinfl = child?.pinfl ?? "";
        if (!fullName.includes(q) && !pinfl.includes(q)) return false;
      }
      return true;
    });
  }, [invoices, period, groupId, childQuery, isAdmin, childMap]);

  const tabTotals = useMemo(() => {
    const totals: Record<StatusTab, { amount: number; count: number }> = {
      pending: { amount: 0, count: 0 },
      pending_confirmation: { amount: 0, count: 0 },
      paid: { amount: 0, count: 0 },
      cancelled: { amount: 0, count: 0 },
    };
    // Kartalar pul haqida, invoyslar soni haqida emas. Shuning uchun bitta invoys
    // ikkita kartaga tushishi mumkin: 1 000 000 lik invoysdan 400 000 to'langan
    // bo'lsa, "To'langan"ga 400 000, "Kutilmoqda"ga 600 000 qo'shiladi. Shu tarzda
    // ikkala karta yig'indisi chiqarilgan hisoblarga teng bo'ladi.
    for (const inv of periodInvoices) {
      if (inv.status === "cancelled") {
        totals.cancelled.amount += Number(inv.amount);
        totals.cancelled.count += 1;
        continue;
      }

      const paid = Number(inv.paid_amount);
      const remaining = remainingOf(inv);
      const awaiting = awaitingOf(inv);

      if (paid > 0) {
        totals.paid.amount += paid;
        totals.paid.count += 1;
      }

      if (awaiting > 0) {
        totals.pending_confirmation.amount += awaiting;
        totals.pending_confirmation.count += 1;
      }

      if (remaining - awaiting > 0) {
        totals.pending.amount += remaining - awaiting;
        totals.pending.count += 1;
      }
    }
    return totals;
  }, [periodInvoices]);

  const detailInvoices = useMemo(() => {
    return periodInvoices
      .filter((inv) => {
        // Ro'yxat kartaga mos kelishi kerak: "To'langan"da puli tushgan
        // invoyslar, "Kutilmoqda"da qarzi qolganlar.
        if (inv.status === "cancelled") return activeTab === "cancelled";
        if (activeTab === "paid") return Number(inv.paid_amount) > 0;
        // Kartochkalar kabi: kutayotgan qismi bo'lsa — "tasdiqlanishi
        // kutilmoqda"da, undan qolgan qarzi bo'lsa — "kutilmoqda"da. Qisman
        // kvitansiya kelgan hisob ikkalasida ham turadi, chunki ikkala son ham
        // uniki.
        if (activeTab === "pending_confirmation") return awaitingOf(inv) > 0;
        if (activeTab === "pending") return remainingOf(inv) - awaitingOf(inv) > 0;
        return false;
      })
      .sort((a, b) => {
        // Barcha oylar ko'rinishida avval davr bo'yicha guruhlanadi (yangisi tepada),
        // davr ichida esa yaratilish vaqti bo'yicha.
        if (a.period !== b.period) return a.period < b.period ? 1 : -1;
        return new Date(b.created_at).getTime() - new Date(a.created_at).getTime();
      });
  }, [periodInvoices, activeTab]);

  async function openDetail(invoiceId: string) {
    if (!token) return;
    setDetailId(invoiceId);
    setDetail(null);
    try {
      const d = await getInvoice(token, invoiceId);
      setDetail(d);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Yuklashda xatolik");
      setDetailId(null);
    }
  }

  function closeDetail() {
    setDetailId(null);
    setDetail(null);
  }

  async function handlePay(invoiceId: string, amount?: string) {
    if (!token) return;
    setError(null);
    setPayLoadingId(invoiceId);
    try {
      const { checkout_url } = await getCheckout(token, invoiceId, amount);
      window.open(checkout_url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "To'lov havolasini olishda xatolik");
    } finally {
      setPayLoadingId(null);
    }
  }

  function openPartial(inv: InvoiceOut) {
    setPartialTarget(inv);
    setPartialAmount("");
    setPartialError(null);
  }

  async function submitPartial(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !partialTarget) return;

    const value = Number(partialAmount);
    const remaining = remainingOf(partialTarget);
    if (!Number.isFinite(value) || value <= 0) {
      setPartialError("Summani kiriting");
      return;
    }
    if (value > remaining) {
      setPartialError(`Summa qolgan qarzdan (${formatSom(String(remaining))}) katta bo'lishi mumkin emas`);
      return;
    }

    setPartialError(null);
    await handlePay(partialTarget.id, partialAmount);
    setPartialTarget(null);
  }

  function openCancel(inv: InvoiceOut) {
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
      if (detailId === cancelTarget.id) closeDetail();
      await reload();
    } catch (err) {
      setCancelError(err instanceof ApiError ? err.message : "Bekor qilishda xatolik");
    } finally {
      setCancelSaving(false);
    }
  }

  function openEdit(inv: InvoiceOut) {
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
      if (detailId === editTarget.id) await openDetail(editTarget.id);
      await reload();
    } catch (err) {
      setEditError(err instanceof ApiError ? err.message : "Summani o'zgartirishda xatolik");
    } finally {
      setEditSaving(false);
    }
  }

  function openRecord(inv: InvoiceOut) {
    setRecordTarget(inv);
    setRecordMethod("cash");
    setRecordNote("");
    setRecordPaidDate(toISODate(new Date()));
    // Standart holatda qolgan qarzning hammasi. Ota-ona kamroq keltirsa,
    // admin summani o'zgartiradi.
    setRecordAmount(String(remainingOf(inv)));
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
        amount: recordAmount || undefined,
      });
      setRecordTarget(null);
      setRecordNote("");
      if (detailId === recordTarget.id) await openDetail(recordTarget.id);
      await reload();
    } catch (err) {
      setRecordError(err instanceof ApiError ? err.message : "Qayd etishda xatolik");
    } finally {
      setRecordSaving(false);
    }
  }

  async function handleConfirm(invoiceId: string) {
    if (!token) return;
    setError(null);
    setConfirmLoadingId(invoiceId);
    try {
      await confirmManualPayment(token, invoiceId);
      if (detailId === invoiceId) await openDetail(invoiceId);
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Tasdiqlashda xatolik");
    } finally {
      setConfirmLoadingId(null);
    }
  }

  function openReject(inv: InvoiceOut) {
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
      if (detailId === rejectTarget.id) await openDetail(rejectTarget.id);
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
      setShowCreatePanel(false);
      setNotice("Invoys yaratildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Invoys yaratishda xatolik");
    }
  }

  async function handleGenerate(e: React.FormEvent) {
    e.preventDefault();
    if (!token || generating) return;
    setError(null);
    setGenerating(true);
    try {
      const { created, skipped } = await generateInvoices(token, {
        period: genPeriod,
        amount: genAmount,
        group_id: genGroupId || undefined,
        comment: genComment || undefined,
      });
      setGenPeriod("");
      setGenAmount("");
      setGenGroupId("");
      setGenComment("");
      setShowGeneratePanel(false);
      setNotice(
        skipped > 0
          ? `${created.length} ta invoys yaratildi. ${skipped} ta bola o'tkazib yuborildi — ` +
            "ular uchun bu davrga invoys allaqachon mavjud."
          : `${created.length} ta invoys yaratildi. Ota-onalarga xabar fon rejimida yuborilmoqda.`
      );
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Invoyslarni generatsiya qilishda xatolik");
    } finally {
      setGenerating(false);
    }
  }

  function getActions(inv: InvoiceOut): RowAction[] {
    const actions: RowAction[] = [{ label: "Ko'rish", onClick: () => openDetail(inv.id) }];

    const unpaid = inv.status === "pending" || inv.status === "partially_paid";

    if (isParent && unpaid) {
      actions.push({
        label: payLoadingId === inv.id ? "..." : "To'lash",
        onClick: () => handlePay(inv.id),
      });
      actions.push({ label: "Bo'lib to'lash", onClick: () => openPartial(inv) });
    }
    if ((isAdmin || isTeacher) && unpaid) {
      actions.push({ label: "Naqd/bank qayd etish", onClick: () => openRecord(inv) });
    }
    if (isAdmin && inv.status === "pending_confirmation") {
      actions.push({
        // Summa tugmada turadi: admin nimani tasdiqlayotganini bilib bossin.
        label:
          confirmLoadingId === inv.id
            ? "..."
            : Number(inv.pending_amount) > 0
              ? `${formatSom(inv.pending_amount)}ni tasdiqlash`
              : "Tasdiqlash",
        onClick: () => handleConfirm(inv.id),
      });
      actions.push({ label: "Rad etish", onClick: () => openReject(inv), danger: true });
    }
    if (isAdmin && unpaid) {
      actions.push({ label: "Tahrirlash", onClick: () => openEdit(inv) });
      // Qisman to'langan invoysni bekor qilib bo'lmaydi — puli qaytarilishi kerak.
      if (Number(inv.paid_amount) === 0) {
        actions.push({ label: "Bekor qilish", onClick: () => openCancel(inv), danger: true });
      }
    }
    return actions;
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
    <>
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

      <div className="flex flex-wrap items-center justify-between gap-3 pb-4">
        <div>
          <h1 className="text-2xl font-medium text-black dark:text-white">To&apos;lovlar</h1>
          <p className="mt-1 text-sm text-[var(--color-muted)]">{subtitle}</p>
        </div>
        {isAdmin && (
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => setShowCreatePanel(true)}
              className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
            >
              + Invoys yaratish
            </button>
            <button
              onClick={() => setShowGeneratePanel(true)}
              className="rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              + Oylik generatsiya
            </button>
          </div>
        )}
      </div>

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <input
          type="month"
          value={period}
          disabled={period === ""}
          onChange={(e) => setPeriod(e.target.value)}
          className="min-w-0 rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] disabled:opacity-40 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
        />
        <button
          type="button"
          onClick={() => setPeriod(period === "" ? currentPeriod() : "")}
          aria-pressed={period === ""}
          className={`rounded-lg border px-3 py-1.5 text-sm font-medium transition-colors ${
            period === ""
              ? "border-[var(--color-brand-border)] bg-[var(--color-brand)] text-white"
              : "border-[var(--color-panel-border)] text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
          }`}
        >
          Barcha oylar
        </button>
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
        <input
          type="text"
          value={childQuery}
          onChange={(e) => setChildQuery(e.target.value)}
          placeholder="Bola ismi yoki PINFIL"
          className="min-w-0 flex-1 rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
        />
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
              <p className="mt-0.5 text-xs text-[var(--color-muted)]">{totals.count} ta invoys</p>
            </button>
          );
        })}
      </div>

      {truncated && (
        <p className="mt-4 rounded-lg bg-amber-50 px-4 py-2 text-sm text-amber-800 dark:bg-amber-950 dark:text-amber-300">
          Invoyslar soni ko&apos;rsatish chegarasiga yetdi — eng yangi {INVOICE_FETCH_LIMIT} tasi
          ko&apos;rsatilmoqda. To&apos;liq ro&apos;yxat uchun davr bo&apos;yicha filtrlang.
        </p>
      )}

      <div className="mt-4 overflow-hidden rounded-2xl border border-[var(--color-panel-border)] dark:border-zinc-800">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-[var(--color-panel-border)] text-[var(--color-muted)] dark:border-zinc-800">
                <th className="hidden lg:table-cell px-4 py-2 font-normal">№</th>
                <th className="px-4 py-2 font-normal">Bola</th>
                <th className="hidden sm:table-cell px-4 py-2 font-normal">Davr</th>
                <th className="hidden lg:table-cell px-4 py-2 font-normal">Turi</th>
                <th className="hidden md:table-cell px-4 py-2 font-normal">Summa</th>
                <th className="hidden lg:table-cell px-4 py-2 font-normal">To&apos;langan</th>
                <th className="px-4 py-2 font-normal">Qoldiq</th>
                <th className="hidden xl:table-cell px-4 py-2 font-normal">Yaratilgan</th>
                <th className="px-4 py-2 font-normal">Amal</th>
              </tr>
            </thead>
            <tbody>
              {detailInvoices.map((inv) => (
                <tr
                  key={inv.id}
                  className="border-b border-[var(--color-panel-border)] last:border-0 transition-colors hover:bg-zinc-50 dark:border-zinc-900 dark:hover:bg-zinc-900"
                >
                  <td className="hidden px-4 py-3 font-mono text-xs text-[var(--color-muted)] lg:table-cell">
                    {inv.id.slice(0, 8).toUpperCase()}
                  </td>
                  <td className="px-4 py-3 text-black dark:text-zinc-100">{childName(inv.child_id)}</td>
                  <td className="hidden px-4 py-3 text-black sm:table-cell dark:text-zinc-100">{inv.period}</td>
                  <td className="hidden px-4 py-3 lg:table-cell">
                    <span
                      className={`rounded-md px-2 py-0.5 text-xs ${
                        inv.source === "bulk"
                          ? "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300"
                          : "bg-amber-50 text-amber-700 dark:bg-amber-950 dark:text-amber-400"
                      }`}
                    >
                      {SOURCE_LABELS[inv.source] ?? inv.source}
                    </span>
                  </td>
                  <td className="hidden px-4 py-3 text-black md:table-cell dark:text-zinc-100">{formatSom(inv.amount)}</td>
                  <td className="hidden px-4 py-3 lg:table-cell">
                    {Number(inv.paid_amount) > 0 ? (
                      <span className="font-medium text-emerald-700 dark:text-emerald-400">
                        {formatSom(inv.paid_amount)}
                      </span>
                    ) : (
                      <span className="text-[var(--color-muted)]">—</span>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    {remainingOf(inv) > 0 && inv.status !== "cancelled" ? (
                      <>
                        <span className="font-medium text-amber-700 dark:text-amber-400">
                          {formatSom(String(remainingOf(inv)))}
                        </span>
                        {/* Kutayotgan summa qoldiqdan kam bo'lishi mumkin: kvitansiya
                            qarzning bir qismiga kelgan bo'ladi. Buni aytmasa, admin
                            nimani tasdiqlayotganini bilmaydi. */}
                        {Number(inv.pending_amount) > 0 && (
                          <span className="block text-xs text-sky-600 dark:text-sky-400">
                            {formatSom(inv.pending_amount)} tasdiqlanishini kutmoqda
                          </span>
                        )}
                      </>
                    ) : (
                      <span className="text-[var(--color-muted)]">—</span>
                    )}
                  </td>
                  <td className="hidden px-4 py-3 text-[var(--color-muted)] xl:table-cell">{formatDate(inv.created_at)}</td>
                  <td className="px-4 py-3">
                    <RowActionsMenu actions={getActions(inv)} />
                  </td>
                </tr>
              ))}
              {detailInvoices.length === 0 && (
                <tr>
                  <td colSpan={9} className="px-4 py-6 text-center text-[var(--color-muted)]">
                    Bu holatda invoys yo&apos;q
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Create panel */}
      <SidePanel open={showCreatePanel} onClose={() => setShowCreatePanel(false)} title="Invoys yaratish">
        <form onSubmit={handleCreateInvoice} className="flex flex-col gap-4">
          <Field label="Bola" required>
            <select
              required
              value={invChildId}
              onChange={(e) => setInvChildId(e.target.value)}
              className={inputClass}
            >
              <option value="">Bolani tanlang</option>
              {children.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.first_name} {c.last_name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Davr" required>
            <input
              required
              type="month"
              value={invPeriod}
              onChange={(e) => setInvPeriod(e.target.value)}
              className={inputClass}
            />
          </Field>
          <Field label="Summa (so'm)" required>
            <input
              required
              type="number"
              min="1"
              step="0.01"
              value={invAmount}
              onChange={(e) => setInvAmount(e.target.value)}
              className={inputClass}
            />
          </Field>
          <Field label="Izoh">
            <textarea
              value={invComment}
              onChange={(e) => setInvComment(e.target.value)}
              placeholder="Izoh (ixtiyoriy)"
              rows={2}
              className={inputClass}
            />
          </Field>
          <div className="mt-2 flex gap-2">
            <button className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110">
              Yaratish
            </button>
            <button
              type="button"
              onClick={() => setShowCreatePanel(false)}
              className="rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              Bekor qilish
            </button>
          </div>
        </form>
      </SidePanel>

      {/* Generate panel */}
      <SidePanel open={showGeneratePanel} onClose={() => setShowGeneratePanel(false)} title="Oylik generatsiya">
        <p className="text-xs text-[var(--color-muted)]">
          Guruh tanlansa faqat o&apos;sha guruh, aks holda barcha bolalar uchun invoys yaratiladi.
        </p>
        <form onSubmit={handleGenerate} className="flex flex-col gap-4">
          <Field label="Davr" required>
            <input
              required
              type="month"
              value={genPeriod}
              onChange={(e) => setGenPeriod(e.target.value)}
              className={inputClass}
            />
          </Field>
          <Field label="Summa (so'm)" required>
            <input
              required
              type="number"
              min="1"
              step="0.01"
              value={genAmount}
              onChange={(e) => setGenAmount(e.target.value)}
              className={inputClass}
            />
          </Field>
          <Field label="Guruh">
            <select value={genGroupId} onChange={(e) => setGenGroupId(e.target.value)} className={inputClass}>
              <option value="">Barcha guruhlar</option>
              {groups.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Izoh">
            <textarea
              value={genComment}
              onChange={(e) => setGenComment(e.target.value)}
              placeholder="Izoh (ixtiyoriy)"
              rows={2}
              className={inputClass}
            />
          </Field>
          <div className="mt-2 flex gap-2">
            <button
              disabled={generating}
              className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
            >
              {generating ? "Generatsiya qilinmoqda..." : "Generatsiya qilish"}
            </button>
            <button
              type="button"
              disabled={generating}
              onClick={() => setShowGeneratePanel(false)}
              className="rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm text-zinc-700 hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              Bekor qilish
            </button>
          </div>
        </form>
      </SidePanel>

      {/* Detail panel */}
      <SidePanel open={detailId !== null} onClose={closeDetail} title="Invoys ma'lumotlari">
        {!detail ? (
          <p className="text-sm text-[var(--color-muted)]">Yuklanmoqda...</p>
        ) : (
          <>
            <div id="receipt-printable" className="flex flex-col gap-3">
              <DetailRow label="Farzand" value={`${detail.child_first_name} ${detail.child_last_name}`} />
              <DetailRow label="Davr" value={detail.period} />
              <DetailRow label="Summa" value={formatSom(detail.amount)} />
              {Number(detail.paid_amount) > 0 && (
                <DetailRow label="To'langan" value={formatSom(detail.paid_amount)} />
              )}
              {remainingOf(detail) > 0 && detail.status !== "cancelled" && (
                <DetailRow label="Qolgan qarz" value={formatSom(String(remainingOf(detail)))} />
              )}
              {Number(detail.pending_amount) > 0 && (
                <DetailRow
                  label="Tasdiqlanishini kutmoqda"
                  value={formatSom(detail.pending_amount)}
                />
              )}
              <DetailRow label="Holat" value={STATUS_LABELS[detail.status] ?? detail.status} />
              <DetailRow label="Yaratilgan" value={formatDateTime(detail.created_at)} />
              {detail.paid_at && <DetailRow label="To'langan" value={formatDateTime(detail.paid_at)} />}
              {detail.comment && <DetailRow label="Izoh" value={detail.comment} />}
              {detail.cancel_comment && <DetailRow label="Bekor qilish sababi" value={detail.cancel_comment} />}
              {(() => {
                const p = detail.payments.find((x) => x.status === "paid" || x.status === "pending_review");
                if (!p) return null;
                return (
                  <>
                    <DetailRow label="To'lov usuli" value={METHOD_LABELS[p.gateway] ?? p.gateway} />
                    {p.recorded_by_name && <DetailRow label="Kim kiritdi" value={p.recorded_by_name} />}
                    {p.note && <DetailRow label="To'lov izohi" value={p.note} />}
                  </>
                );
              })()}
              <DetailRow label="№" value={detail.id.slice(0, 8).toUpperCase()} />
            </div>

            {detail.payments.length > 0 && (
              <div className="mt-6 border-t border-[var(--color-panel-border)] pt-4 dark:border-zinc-800">
                <h3 className="text-sm font-medium text-black dark:text-white">To&apos;lovlar tarixi</h3>
                <ul className="mt-3 flex flex-col gap-2">
                  {detail.payments.map((p) => (
                    <li
                      key={p.id}
                      className="flex items-start justify-between gap-3 rounded-lg bg-[var(--color-panel)] px-3 py-2 text-sm dark:bg-zinc-900"
                    >
                      <div className="min-w-0">
                        <p className="font-medium text-black dark:text-zinc-100">{formatSom(p.amount)}</p>
                        <p className="text-xs text-[var(--color-muted)]">
                          {METHOD_LABELS[p.gateway] ?? p.gateway} · {formatDateTime(p.created_at)}
                          {p.recorded_by_name ? ` · ${p.recorded_by_name}` : ""}
                        </p>
                        {p.note && <p className="mt-0.5 text-xs text-[var(--color-muted)]">{p.note}</p>}
                        {p.review_comment && (
                          <p className="mt-0.5 text-xs text-red-600 dark:text-red-400">{p.review_comment}</p>
                        )}
                      </div>
                      <span className="shrink-0 text-xs text-[var(--color-muted)]">
                        {PAYMENT_STATUS_LABELS[p.status] ?? p.status}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div className="mt-6 flex flex-wrap gap-2 border-t border-[var(--color-panel-border)] pt-6 dark:border-zinc-800">
              {isParent && (detail.status === "pending" || detail.status === "partially_paid") && (
                <>
                  <button
                    onClick={() => handlePay(detail.id)}
                    disabled={payLoadingId === detail.id}
                    className="flex-1 rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
                  >
                    {payLoadingId === detail.id ? "..." : "To'lash"}
                  </button>
                  <button
                    onClick={() => openPartial(detail)}
                    disabled={payLoadingId === detail.id}
                    className="flex-1 rounded-lg border border-[var(--color-panel-border)] bg-[var(--color-panel)] px-4 py-2 text-sm font-medium text-[var(--color-muted)] hover:bg-zinc-100 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900"
                  >
                    Bo&apos;lib to&apos;lash
                  </button>
                </>
              )}
              {(isAdmin || isTeacher) &&
                (detail.status === "pending" || detail.status === "partially_paid") && (
                  <button
                    onClick={() => openRecord(detail)}
                    className="flex-1 rounded-lg border border-[var(--color-panel-border)] bg-[var(--color-panel)] px-4 py-2 text-sm font-medium text-[var(--color-muted)] hover:bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-900"
                  >
                    Naqd/bank qayd etish
                  </button>
                )}
              {isAdmin && detail.status === "pending_confirmation" && (
                <>
                  <button
                    onClick={() => handleConfirm(detail.id)}
                    disabled={confirmLoadingId === detail.id}
                    className="flex-1 rounded-lg border border-[var(--color-success)] bg-[rgba(0,201,80,0.15)] px-4 py-2 text-sm font-medium text-[var(--color-success)] disabled:opacity-50"
                  >
                    {confirmLoadingId === detail.id
                      ? "..."
                      : Number(detail.pending_amount) > 0
                        ? `${formatSom(detail.pending_amount)}ni tasdiqlash`
                        : "Tasdiqlash"}
                  </button>
                  <button
                    onClick={() => openReject(detail)}
                    className="flex-1 rounded-lg border border-[var(--color-danger)] bg-[rgba(232,39,40,0.15)] px-4 py-2 text-sm font-medium text-[var(--color-danger)]"
                  >
                    Rad etish
                  </button>
                </>
              )}
              {/* Qisman to'langan invoysning ham summasini tuzatish mumkin — faqat
                  allaqachon to'langan miqdordan pastga tushira olmaydi (backend
                  tekshiradi). */}
              {isAdmin && (detail.status === "pending" || detail.status === "partially_paid") && (
                <button
                  onClick={() => openEdit(detail)}
                  className="flex-1 rounded-lg border border-[var(--color-panel-border)] bg-[var(--color-panel)] px-4 py-2 text-sm font-medium text-[var(--color-muted)] hover:bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-900"
                >
                  Tahrirlash
                </button>
              )}
              {/* Puli tushgan invoysni bekor qilib bo'lmaydi — pul qaytarilishi kerak */}
              {isAdmin && detail.status === "pending" && Number(detail.paid_amount) === 0 && (
                <button
                  onClick={() => openCancel(detail)}
                  className="flex-1 rounded-lg bg-[var(--color-danger)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
                >
                  Bekor qilish
                </button>
              )}
              <button
                onClick={() => window.print()}
                className="flex-1 rounded-lg border border-[var(--color-panel-border)] bg-[var(--color-panel)] px-4 py-2 text-sm font-medium text-[var(--color-muted)] hover:bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-900"
              >
                Yuklab olish
              </button>
            </div>
          </>
        )}
      </SidePanel>

      <Modal open={cancelTarget !== null} onClose={() => setCancelTarget(null)}>
        <h3 className="text-sm font-medium text-black dark:text-white">Invoysni bekor qilish</h3>
        <form onSubmit={submitCancel} className="mt-4 flex flex-col gap-2">
          <label className="text-sm font-medium text-black dark:text-zinc-200">Bekor qilish sababi</label>
          <textarea
            required
            value={cancelComment}
            onChange={(e) => setCancelComment(e.target.value)}
            placeholder="Nima uchun bekor qilinmoqda?"
            rows={2}
            className={inputClass}
          />
          {cancelError && <p className="text-sm text-[var(--color-danger)]">{cancelError}</p>}
          <div className="mt-2 flex gap-2">
            <button
              type="submit"
              disabled={cancelSaving}
              className="rounded-lg bg-[var(--color-danger)] px-3 py-1.5 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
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
      </Modal>

      <Modal open={editTarget !== null} onClose={() => setEditTarget(null)}>
        <h3 className="text-sm font-medium text-black dark:text-white">Summani tahrirlash</h3>
        <form onSubmit={submitEdit} className="mt-4 flex flex-col gap-2">
          <label className="text-sm font-medium text-black dark:text-zinc-200">Yangi summa (so&apos;m)</label>
          <input
            required
            type="number"
            min="1"
            step="0.01"
            value={editAmount}
            onChange={(e) => setEditAmount(e.target.value)}
            className={inputClass}
          />
          {editError && <p className="text-sm text-[var(--color-danger)]">{editError}</p>}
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
      </Modal>

      <Modal open={partialTarget !== null} onClose={() => setPartialTarget(null)}>
        <h3 className="text-sm font-medium text-black dark:text-white">Bo&apos;lib to&apos;lash</h3>
        {partialTarget && (
          <>
            <p className="mt-1 text-xs text-[var(--color-muted)]">
              Qolgan qarz: <b>{formatSom(String(remainingOf(partialTarget)))}</b>. Hozir qancha
              to&apos;lay olsangiz, shu summani kiriting — qolgani keyinroq to&apos;lanadi.
            </p>
            <form onSubmit={submitPartial} className="mt-4 flex flex-col gap-2">
              <input
                type="number"
                required
                autoFocus
                min="1"
                max={remainingOf(partialTarget)}
                step="1"
                value={partialAmount}
                onChange={(e) => setPartialAmount(e.target.value)}
                placeholder="Masalan: 1000000"
                className={inputClass}
              />
              {partialError && (
                <p className="text-xs text-red-600 dark:text-red-400">{partialError}</p>
              )}
              <div className="mt-2 flex gap-2">
                <button
                  type="submit"
                  disabled={payLoadingId === partialTarget.id}
                  className="flex-1 rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
                >
                  {payLoadingId === partialTarget.id ? "..." : "To'lovga o'tish"}
                </button>
                <button
                  type="button"
                  onClick={() => setPartialTarget(null)}
                  className="rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
                >
                  Bekor qilish
                </button>
              </div>
            </form>
          </>
        )}
      </Modal>

      <Modal open={recordTarget !== null} onClose={() => setRecordTarget(null)}>
        <h3 className="text-sm font-medium text-black dark:text-white">To&apos;lovni qayd etish</h3>
        <p className="mt-1 text-xs text-[var(--color-muted)]">
          {isAdmin
            ? "Tasdiqlagach invoys darhol \"to'landi\" holatiga o'tadi."
            : "Admin tasdiqlagach invoys \"to'landi\" holatiga o'tadi."}
        </p>
        <form onSubmit={submitRecord} className="mt-4 flex flex-col gap-2">
          {recordTarget && (
            <>
              <label className="text-sm font-medium text-black dark:text-zinc-200">
                To&apos;lanayotgan summa
              </label>
              <input
                type="number"
                required
                min="1"
                max={remainingOf(recordTarget)}
                step="1"
                value={recordAmount}
                onChange={(e) => setRecordAmount(e.target.value)}
                className={inputClass}
              />
              <p className="-mt-1 text-xs text-[var(--color-muted)]">
                Qolgan qarz: {formatSom(String(remainingOf(recordTarget)))}. Kamroq kiritsangiz,
                invoys &quot;qisman to&apos;langan&quot; bo&apos;lib qoladi.
              </p>
            </>
          )}
          <label className="text-sm font-medium text-black dark:text-zinc-200">To&apos;lov usuli</label>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setRecordMethod("cash")}
              className={`flex-1 rounded-lg border px-3 py-1.5 text-sm ${
                recordMethod === "cash"
                  ? "border-[var(--color-brand-border)] bg-[var(--color-brand)] text-white"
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
                  ? "border-[var(--color-brand-border)] bg-[var(--color-brand)] text-white"
                  : "border-[var(--color-panel-border)] text-zinc-700 dark:border-zinc-700 dark:text-zinc-300"
              }`}
            >
              Bank o&apos;tkazmasi
            </button>
          </div>
          {recordMethod === "bank_transfer" && (
            <>
              <label className="text-sm font-medium text-black dark:text-zinc-200">
                Kvitansiyadagi to&apos;langan sana
              </label>
              <input
                type="date"
                required
                value={recordPaidDate}
                onChange={(e) => setRecordPaidDate(e.target.value)}
                className={inputClass}
              />
            </>
          )}
          <textarea
            value={recordNote}
            onChange={(e) => setRecordNote(e.target.value)}
            placeholder="Izoh (ixtiyoriy)"
            rows={2}
            className={inputClass}
          />
          {recordError && <p className="text-sm text-[var(--color-danger)]">{recordError}</p>}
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
      </Modal>

      <Modal open={rejectTarget !== null} onClose={() => setRejectTarget(null)}>
        <h3 className="text-sm font-medium text-black dark:text-white">To&apos;lovni rad etish</h3>
        <form onSubmit={submitReject} className="mt-4 flex flex-col gap-2">
          <label className="text-sm font-medium text-black dark:text-zinc-200">Rad etish sababi</label>
          <textarea
            required
            value={rejectComment}
            onChange={(e) => setRejectComment(e.target.value)}
            placeholder="Nima uchun rad etilmoqda?"
            rows={2}
            className={inputClass}
          />
          {rejectError && <p className="text-sm text-[var(--color-danger)]">{rejectError}</p>}
          <div className="mt-2 flex gap-2">
            <button
              type="submit"
              disabled={rejectSaving}
              className="rounded-lg bg-[var(--color-danger)] px-3 py-1.5 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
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
      </Modal>
    </>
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

