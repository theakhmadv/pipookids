"use client";

import { Search } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { CountTabs } from "@/components/CountTabs";
import { PhoneInput } from "@/components/PhoneInput";
import { RowActionsMenu } from "@/components/RowActionsMenu";
import { SidePanel } from "@/components/SidePanel";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, type UserDetailOut, type UserOut, deleteUser, getUser, listUsers, updateUser } from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

type Tab = "all" | "active" | "inactive";

const EMPTY_EDIT_FORM = {
  first_name: "",
  last_name: "",
  birth_date: "",
  passport_series: "",
  pinfl: "",
  phone: "",
};

function fullName(u: { first_name: string | null; last_name: string | null }): string {
  return [u.first_name, u.last_name].filter(Boolean).join(" ") || "—";
}

export default function ParentsPage() {
  const { user, token, loading } = useCurrentUser();
  const [parents, setParents] = useState<UserOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("all");
  const [search, setSearch] = useState("");

  const [detailId, setDetailId] = useState<string | null>(null);
  const [detail, setDetail] = useState<UserDetailOut | null>(null);
  const [editMode, setEditMode] = useState(false);
  const [editForm, setEditForm] = useState(EMPTY_EDIT_FORM);
  const [saving, setSaving] = useState(false);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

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
      const updated = await updateUser(token, id, { is_active: nextActive });
      if (detailId === id) setDetail(updated);
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Holatni o'zgartirishda xatolik");
    }
  }

  async function handleDelete(id: string) {
    if (!token) return;
    setError(null);
    setDeleting(true);
    try {
      await deleteUser(token, id);
      setNotice("Ota-ona o'chirildi");
      if (detailId === id) closeDetail();
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "O'chirishda xatolik");
    } finally {
      setDeleting(false);
      setConfirmDeleteId(null);
    }
  }

  async function openDetail(id: string) {
    if (!token) return;
    setDetailId(id);
    setEditMode(false);
    setDetail(null);
    try {
      const d = await getUser(token, id);
      setDetail(d);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Yuklashda xatolik");
      setDetailId(null);
    }
  }

  function closeDetail() {
    setDetailId(null);
    setDetail(null);
    setEditMode(false);
  }

  function startEdit() {
    if (!detail) return;
    setEditForm({
      first_name: detail.first_name ?? "",
      last_name: detail.last_name ?? "",
      birth_date: detail.birth_date ?? "",
      passport_series: detail.passport_series ?? "",
      pinfl: detail.pinfl ?? "",
      phone: detail.phone ?? "",
    });
    setEditMode(true);
  }

  async function handleEditSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !detailId) return;
    setError(null);
    setSaving(true);
    try {
      const updated = await updateUser(token, detailId, {
        first_name: editForm.first_name,
        last_name: editForm.last_name,
        birth_date: editForm.birth_date || null,
        passport_series: editForm.passport_series || null,
        pinfl: editForm.pinfl || null,
        phone: editForm.phone || null,
      });
      setDetail(updated);
      setEditMode(false);
      setNotice("Ma'lumotlar yangilandi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Yangilashda xatolik");
    } finally {
      setSaving(false);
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
                  className="border-b border-[var(--color-panel-border)] last:border-0 transition-colors hover:bg-zinc-50 dark:border-zinc-900 dark:hover:bg-zinc-900"
                >
                  <td className="px-4 py-3 text-black dark:text-zinc-100">
                    {[p.first_name, p.middle_name, p.last_name].filter(Boolean).join(" ") || "—"}
                  </td>
                  <td className="px-4 py-3 text-black dark:text-zinc-100">{p.phone ?? "—"}</td>
                  <td className="px-4 py-3 text-black dark:text-zinc-100">{p.pinfl ?? "—"}</td>
                  <td className="px-4 py-3">
                    <StatusBadge active={p.is_active} />
                  </td>
                  <td className="px-4 py-3">
                    <RowActionsMenu
                      actions={[
                        { label: "Ko'rish", onClick: () => openDetail(p.id) },
                        {
                          label: p.is_active ? "Nofaol qilish" : "Faol qilish",
                          onClick: () => toggleActive(p.id, !p.is_active),
                        },
                        { label: "O'chirish", onClick: () => setConfirmDeleteId(p.id), danger: true },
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

      {/* Detail / edit panel */}
      <SidePanel open={detailId !== null} onClose={closeDetail} title={editMode ? "Ota-onani tahrirlash" : "Ota-ona ma'lumotlari"}>
        {!detail ? (
          <p className="text-sm text-[var(--color-muted)]">Yuklanmoqda...</p>
        ) : editMode ? (
          <form onSubmit={handleEditSubmit} className="flex flex-col gap-4">
            <Field label="Ismi" required>
              <input
                required
                value={editForm.first_name}
                onChange={(e) => setEditForm({ ...editForm, first_name: e.target.value })}
                className={inputClass}
              />
            </Field>
            <Field label="Familyasi" required>
              <input
                required
                value={editForm.last_name}
                onChange={(e) => setEditForm({ ...editForm, last_name: e.target.value })}
                className={inputClass}
              />
            </Field>
            <Field label="Tug'ilgan sana">
              <input
                type="date"
                value={editForm.birth_date}
                onChange={(e) => setEditForm({ ...editForm, birth_date: e.target.value })}
                className={inputClass}
              />
            </Field>
            <Field label="Telefon">
              <PhoneInput value={editForm.phone} onChange={(v) => setEditForm({ ...editForm, phone: v })} />
            </Field>
            <Field label="Pasport seriya raqami">
              <input
                value={editForm.passport_series}
                onChange={(e) => setEditForm({ ...editForm, passport_series: e.target.value.toUpperCase() })}
                placeholder="AD1234567"
                className={inputClass}
              />
            </Field>
            <Field label="PINFIL">
              <input
                value={editForm.pinfl}
                onChange={(e) => setEditForm({ ...editForm, pinfl: e.target.value.replace(/\D/g, "") })}
                maxLength={14}
                className={inputClass}
              />
            </Field>
            <div className="mt-2 flex gap-2">
              <button
                disabled={saving}
                className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
              >
                Saqlash
              </button>
              <button
                type="button"
                onClick={() => setEditMode(false)}
                className="rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
              >
                Bekor qilish
              </button>
            </div>
          </form>
        ) : (
          <>
            <div className="flex flex-col gap-3">
              <DetailRow label="Ism familya" value={fullName(detail)} />
              <DetailRow label="Tug'ilgan sana" value={detail.birth_date ?? "—"} />
              <DetailRow label="Email" value={detail.email ?? "—"} />
              <DetailRow label="Telefon" value={detail.phone ?? "—"} />
              <DetailRow label="Pasport seriya raqami" value={detail.passport_series ?? "—"} />
              <DetailRow label="PINFIL" value={detail.pinfl ?? "—"} />
              <DetailRow label="Holat" value={detail.is_active ? "Faol" : "Nofaol"} />
            </div>

            <div className="mt-6 border-t border-[var(--color-panel-border)] pt-4 dark:border-zinc-800">
              <h3 className="text-sm font-medium text-black dark:text-white">Farzandlari</h3>
              <ul className="mt-3 flex flex-col gap-1">
                {detail.children.map((c) => (
                  <li key={c.id} className="px-2 py-1.5 text-sm text-black dark:text-zinc-100">
                    {c.first_name} {c.last_name}
                  </li>
                ))}
                {detail.children.length === 0 && (
                  <li className="px-2 py-1.5 text-sm text-[var(--color-muted)]">Bog&apos;langan farzand yo&apos;q</li>
                )}
              </ul>
            </div>

            <div className="mt-6 flex gap-2 border-t border-[var(--color-panel-border)] pt-6 dark:border-zinc-800">
              <button
                onClick={startEdit}
                className="flex-1 rounded-lg border border-[var(--color-panel-border)] bg-[var(--color-panel)] px-4 py-2 text-sm font-medium text-[var(--color-muted)] hover:bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-900"
              >
                Tahrirlash
              </button>
              <button
                onClick={() => toggleActive(detail.id, !detail.is_active)}
                className={`flex-1 rounded-lg border px-4 py-2 text-sm font-medium ${
                  detail.is_active
                    ? "border-[var(--color-danger)] bg-[rgba(232,39,40,0.15)] text-[var(--color-danger)]"
                    : "border-[var(--color-success)] bg-[rgba(0,201,80,0.15)] text-[var(--color-success)]"
                }`}
              >
                {detail.is_active ? "Nofaol qilish" : "Faol qilish"}
              </button>
              <button
                onClick={() => setConfirmDeleteId(detail.id)}
                className="flex-1 rounded-lg bg-[var(--color-danger)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
              >
                O&apos;chirish
              </button>
            </div>
          </>
        )}
      </SidePanel>

      <ConfirmDialog
        open={confirmDeleteId !== null}
        title="Ota-onani o'chirish"
        description="Bu amalni ortga qaytarib bo'lmaydi — ota-ona va uning farzandlar bilan bog'liqligi butunlay o'chib ketadi. Rostan ham o'chirmoqchimisiz?"
        loading={deleting}
        onConfirm={() => confirmDeleteId && handleDelete(confirmDeleteId)}
        onCancel={() => setConfirmDeleteId(null)}
      />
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

function DetailRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-[var(--color-panel-border)] pb-3 dark:border-zinc-900">
      <span className="text-sm text-[var(--color-muted)]">{label}</span>
      <span className="text-sm font-semibold text-black dark:text-white">{value}</span>
    </div>
  );
}
