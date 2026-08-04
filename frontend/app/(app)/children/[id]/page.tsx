"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { StatusBadge } from "@/components/StatusBadge";
import {
  ApiError,
  type ChildDetailOut,
  type GroupOut,
  type InvoiceOut,
  deleteChild,
  getChild,
  listGroups,
  listInvoices,
  updateChild,
} from "@/lib/api";
import { formatCertificate, normalizeCertificate } from "@/lib/format";
import { useAutoReload } from "@/lib/useAutoReload";

const STATUS_LABELS: Record<string, string> = {
  pending: "Kutilmoqda",
  pending_confirmation: "Tasdiqlanishi kutilmoqda",
  paid: "To'langan",
  cancelled: "Bekor qilingan",
};

export default function ChildDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user, token, loading } = useAuth();
  const [child, setChild] = useState<ChildDetailOut | null>(null);
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [invoices, setInvoices] = useState<InvoiceOut[]>([]);
  const [error, setError] = useState<string | null>(null);

  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [birthDate, setBirthDate] = useState("");
  const [certificate, setCertificate] = useState("");
  const [pinfl, setPinfl] = useState("");
  const [groupId, setGroupId] = useState("");

  const isAdmin = user?.role === "tenant_admin";

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      const tasks: Promise<unknown>[] = [getChild(token, id), listInvoices(token, { childId: id })];
      if (isAdmin) tasks.push(listGroups(token));
      const results = await Promise.all(tasks);
      setChild(results[0] as ChildDetailOut);
      setInvoices(results[1] as InvoiceOut[]);
      if (isAdmin) setGroups(results[2] as GroupOut[]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, id, isAdmin]);

  useAutoReload(reload);

  function startEdit() {
    if (!child) return;
    setFirstName(child.first_name);
    setLastName(child.last_name);
    setBirthDate(child.birth_date ?? "");
    setCertificate(formatCertificate(child.birth_certificate_number) ?? "");
    setPinfl(child.pinfl ?? "");
    setGroupId(child.group_id ?? "");
    setEditing(true);
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    setSaving(true);
    try {
      await updateChild(token, id, {
        first_name: firstName,
        last_name: lastName,
        birth_date: birthDate || null,
        birth_certificate_number: normalizeCertificate(certificate) || null,
        pinfl: pinfl || null,
        group_id: groupId || null,
      });
      setEditing(false);
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Saqlashda xatolik");
    } finally {
      setSaving(false);
    }
  }

  async function toggleActive() {
    if (!token || !child) return;
    setError(null);
    try {
      await updateChild(token, id, { is_active: !child.is_active });
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Holatni o'zgartirishda xatolik");
    }
  }

  async function handleDelete() {
    if (!token) return;
    setError(null);
    setDeleting(true);
    try {
      await deleteChild(token, id);
      router.push("/children");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "O'chirishda xatolik");
      setDeleting(false);
    } finally {
      setConfirmDelete(false);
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
    <>
      <div className="mx-auto max-w-2xl">
        <button
          onClick={() => router.push("/children")}
          className="mb-4 text-sm text-[var(--color-muted)] hover:text-black dark:hover:text-zinc-50"
        >
          ← Bolalar ro&apos;yxatiga qaytish
        </button>

        {error && (
          <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
            {error}
          </p>
        )}

        {child && !editing && (
          <>
            <section className="rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <h2 className="text-base font-medium text-black dark:text-white">
                    {child.first_name} {child.last_name}
                  </h2>
                  <StatusBadge active={child.is_active} />
                </div>
                {isAdmin && (
                  <div className="flex gap-3">
                    <button
                      onClick={startEdit}
                      className="text-sm font-medium text-[var(--color-muted)] hover:text-black dark:hover:text-zinc-50"
                    >
                      Tahrirlash
                    </button>
                    <button
                      onClick={toggleActive}
                      className="text-sm font-medium text-[var(--color-muted)] hover:text-black dark:hover:text-zinc-50"
                    >
                      {child.is_active ? "Nofaol qilish" : "Faol qilish"}
                    </button>
                    <button
                      onClick={() => setConfirmDelete(true)}
                      disabled={deleting}
                      className="text-sm font-medium text-red-600 hover:text-red-700 disabled:opacity-60 dark:text-red-400 dark:hover:text-red-300"
                    >
                      {deleting ? "O'chirilmoqda..." : "O'chirish"}
                    </button>
                  </div>
                )}
              </div>
              <dl className="mt-4 grid grid-cols-2 gap-y-3 text-sm">
                <dt className="text-[var(--color-muted)]">Otasining ismi</dt>
                <dd className="text-black dark:text-zinc-100">{child.middle_name ?? "—"}</dd>

                <dt className="text-[var(--color-muted)]">Tug&apos;ilgan sana</dt>
                <dd className="text-black dark:text-zinc-100">{child.birth_date ?? "—"}</dd>

                <dt className="text-[var(--color-muted)]">Guruh</dt>
                <dd className="text-black dark:text-zinc-100">{child.group_name ?? "—"}</dd>

                <dt className="text-[var(--color-muted)]">Guvohnoma raqami</dt>
                <dd className="text-black dark:text-zinc-100">
                  {formatCertificate(child.birth_certificate_number) ?? "—"}
                </dd>

                <dt className="text-[var(--color-muted)]">PINFL</dt>
                <dd className="text-black dark:text-zinc-100">{child.pinfl ?? "—"}</dd>
              </dl>
            </section>

            <section className="mt-6 rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
              <h2 className="text-base font-medium text-black dark:text-white">Ota-onalar</h2>
              <ul className="mt-3 flex flex-col gap-2">
                {child.parents.map((p) => (
                  <li
                    key={p.id}
                    // Ota-ona o'z bo'limida ochiladi. Ilgari `/staff/<id>` ga
                    // o'tilardi — ota-onaning ma'lumoti xodimlar sahifasida,
                    // boshqacha ko'rinishda chiqar va yon menyu "Xodimlar" ni
                    // yoqib turardi.
                    onClick={isAdmin ? () => router.push(`/parents?id=${p.id}`) : undefined}
                    className={`flex justify-between text-sm ${
                      isAdmin
                        ? "cursor-pointer rounded-lg px-2 py-1 hover:bg-zinc-50 dark:hover:bg-zinc-900"
                        : ""
                    }`}
                  >
                    <span className="text-black dark:text-zinc-100">
                      {p.first_name} {p.last_name}
                      {p.relation && (
                        <span className="ml-2 text-xs text-[var(--color-muted)]">
                          ({p.relation === "father" ? "Otasi" : "Onasi"})
                        </span>
                      )}
                    </span>
                    <span className="text-[var(--color-muted)]">{p.phone ?? "—"}</span>
                  </li>
                ))}
                {child.parents.length === 0 && (
                  <li className="text-sm text-zinc-400">Bog&apos;langan ota-ona yo&apos;q</li>
                )}
              </ul>
            </section>

            <section className="mt-6 rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
              <h2 className="text-base font-medium text-black dark:text-white">To&apos;lov tarixi</h2>
              <table className="mt-3 w-full text-left text-sm">
                <thead>
                  <tr className="text-[var(--color-muted)]">
                    <th className="pb-2 font-medium">Davr</th>
                    <th className="pb-2 font-medium">Summa</th>
                    <th className="pb-2 font-medium">Holati</th>
                  </tr>
                </thead>
                <tbody>
                  {invoices.map((inv) => (
                    <tr key={inv.id} className="border-t border-zinc-100 dark:border-zinc-900">
                      <td className="py-2 text-black dark:text-zinc-100">{inv.period}</td>
                      <td className="py-2 text-black dark:text-zinc-100">
                        {Number(inv.amount).toLocaleString("uz-UZ")} so&apos;m
                      </td>
                      <td className="py-2">
                        <span
                          className={
                            inv.status === "paid"
                              ? "rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700 dark:bg-emerald-950 dark:text-emerald-400"
                              : inv.status === "cancelled"
                                ? "rounded-full bg-zinc-100 px-2 py-0.5 text-xs font-medium text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400"
                                : inv.status === "pending_confirmation"
                                  ? "rounded-full bg-sky-50 px-2 py-0.5 text-xs font-medium text-sky-700 dark:bg-sky-950 dark:text-sky-400"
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
                      <td colSpan={3} className="py-4 text-center text-zinc-400">
                        To&apos;lov tarixi yo&apos;q
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </section>

            {user.role === "tenant_admin" && (
              <p className="mt-4 text-sm text-[var(--color-muted)]">
                Ota-onani bog&apos;lash uchun{" "}
                <Link href="/children" className="underline">
                  Bolalar
                </Link>{" "}
                sahifasidagi formadan foydalaning.
              </p>
            )}
          </>
        )}

        {child && editing && (
          <section className="rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
            <h2 className="text-base font-medium text-black dark:text-white">Bolani tahrirlash</h2>
            <form onSubmit={handleSave} className="mt-4 flex flex-col gap-2">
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
                type="date"
                value={birthDate}
                onChange={(e) => setBirthDate(e.target.value)}
                className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <input
                value={certificate}
                onChange={(e) => setCertificate(e.target.value.toUpperCase())}
                placeholder="Guvohnoma raqami (masalan I-SR1234567)"
                className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <input
                value={pinfl}
                onChange={(e) => setPinfl(e.target.value)}
                placeholder="PINFL (14 ta raqam)"
                maxLength={14}
                className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <select
                value={groupId}
                onChange={(e) => setGroupId(e.target.value)}
                className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              >
                <option value="">Guruhsiz</option>
                {groups.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.name}
                  </option>
                ))}
              </select>
              <div className="mt-2 flex gap-2">
                <button
                  type="submit"
                  disabled={saving}
                  className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-3 py-1.5 text-sm font-medium text-white hover:brightness-110 disabled:opacity-60"
                >
                  {saving ? "Saqlanmoqda..." : "Saqlash"}
                </button>
                <button
                  type="button"
                  onClick={() => setEditing(false)}
                  className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
                >
                  Bekor qilish
                </button>
              </div>
            </form>
          </section>
        )}
      </div>

      <ConfirmDialog
        open={confirmDelete}
        title="Bolani o'chirish"
        description="Bu amalni ortga qaytarib bo'lmaydi — bola va u bilan bog'liq to'lov hamda davomat yozuvlari butunlay o'chib ketadi. Rostan ham o'chirmoqchimisiz?"
        loading={deleting}
        onConfirm={handleDelete}
        onCancel={() => setConfirmDelete(false)}
      />
    </>
  );
}
