"use client";

import { useCallback, useMemo, useState } from "react";
import { DetailRow } from "@/components/DetailRow";
import { useAuth } from "@/components/AuthProvider";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { CountTabs } from "@/components/CountTabs";
import { PhoneInput } from "@/components/PhoneInput";
import { RowActionsMenu } from "@/components/RowActionsMenu";
import { SidePanel } from "@/components/SidePanel";
import { StatusBadge } from "@/components/StatusBadge";
import { SortableTh, useSort, useSorted } from "@/components/SortableTable";
import {
  EMPTY_FILTERS,
  TableFilters,
  type TableFilterState,
  matchesFilters,
} from "@/components/TableFilters";
import {
  ApiError,
  type GroupOut,
  type UserDetailOut,
  type UserOut,
  createNurse,
  createTeacher,
  deleteUser,
  getUser,
  listGroups,
  listUsers,
  updateUser,
} from "@/lib/api";
import { ROLE_LABELS } from "@/lib/roles";
import { useAutoReload } from "@/lib/useAutoReload";
import { usePanelFromQuery } from "@/lib/usePanelFromQuery";

type Tab = "all" | "active" | "inactive";
type SortKey = "name" | "role" | "phone" | "passport" | "group" | "status";

// Bu sahifada ko'rinadigan rollar. Ikkalasi ham telefon orqali kiradi va
// ikkalasini ham bog'cha admini yaratadi — farqi guruhda: tarbiyachi bitta
// guruhga biriktiriladi, hamshira esa butun bog'chani ko'radi.
type StaffRole = "teacher" | "nurse";

const EMPTY_FORM = {
  role: "teacher" as StaffRole,
  first_name: "",
  last_name: "",
  middle_name: "",
  birth_date: "",
  passport_series: "",
  pinfl: "",
  phone: "",
  group_id: "",
};

function formatDate(value: string): string {
  return new Date(value).toLocaleDateString("uz-UZ", { day: "2-digit", month: "long", year: "numeric" });
}

export default function StaffPage() {
  const { user, token, loading } = useAuth();
  const [staff, setStaff] = useState<UserOut[]>([]);
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("all");
  const [filters, setFilters] = useState<TableFilterState>(EMPTY_FILTERS);
  const { sort, toggle: toggleSort } = useSort<SortKey>();

  const [showCreate, setShowCreate] = useState(false);
  const [createForm, setCreateForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);

  const [detailId, setDetailId] = useState<string | null>(null);
  const [detail, setDetail] = useState<UserDetailOut | null>(null);
  const [editMode, setEditMode] = useState(false);
  const [editForm, setEditForm] = useState(EMPTY_FORM);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      // Rol bo'yicha filtr serverda bitta qiymat qabul qiladi, shuning uchun
      // ikki so'rov. Filtrsiz so'rash adminlar va ota-onalarni ham tortib
      // kelardi — ular bu sahifaga tegishli emas.
      const [teachersData, nursesData, groupsData] = await Promise.all([
        listUsers(token, { role: "teacher", limit: 500 }),
        listUsers(token, { role: "nurse", limit: 500 }),
        listGroups(token),
      ]);
      setStaff([...teachersData, ...nursesData]);
      setGroups(groupsData);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token]);

  useAutoReload(reload);

  const counts = useMemo(
    () => ({
      all: staff.length,
      active: staff.filter((t) => t.is_active).length,
      inactive: staff.filter((t) => !t.is_active).length,
    }),
    [staff]
  );

  const filtered = useMemo(() => {
    let list = staff;
    if (tab === "active") list = list.filter((t) => t.is_active);
    if (tab === "inactive") list = list.filter((t) => !t.is_active);
    return list.filter((t) =>
      matchesFilters(filters, {
        firstName: t.first_name,
        middleName: t.middle_name,
        lastName: t.last_name,
        extra: [t.pinfl, t.phone],
        groups: t.group_names,
        createdAt: t.created_at,
        birthDate: t.birth_date,
      })
    );
  }, [staff, tab, filters]);

  function groupNameFor(userId: string): string {
    return groups.find((g) => g.teacher_id === userId)?.name ?? "—";
  }

  const sorted = useSorted(filtered, sort, (t, key) => {
    if (key === "name") return [t.first_name, t.last_name].filter(Boolean).join(" ");
    if (key === "role") return ROLE_LABELS[t.role] ?? t.role;
    if (key === "phone") return t.phone;
    if (key === "passport") return t.passport_series;
    if (key === "group") return t.group_names.join(", ") || null;
    return t.is_active ? "Faol" : "Nofaol";
  });

  function fullName(u: { first_name: string | null; last_name: string | null }): string {
    return [u.first_name, u.last_name].filter(Boolean).join(" ") || "—";
  }

  // useCallback — usePanelFromQuery buni bog'liqlik sifatida oladi.
  const openDetail = useCallback(
    async (id: string) => {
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
    },
    [token],
  );

  // Boshqa bo'limdan `/staff?id=...` bilan kelinganda panel darhol ochiladi.
  const clearQuery = usePanelFromQuery("/staff", openDetail, !!token);

  function closeDetail() {
    setDetailId(null);
    setDetail(null);
    setEditMode(false);
    clearQuery();
  }

  function startEdit() {
    if (!detail) return;
    setEditForm({
      role: detail.role as StaffRole,
      first_name: detail.first_name ?? "",
      last_name: detail.last_name ?? "",
      middle_name: detail.middle_name ?? "",
      birth_date: detail.birth_date ?? "",
      passport_series: detail.passport_series ?? "",
      pinfl: detail.pinfl ?? "",
      phone: detail.phone ?? "",
      group_id: detail.group_id ?? "",
    });
    setEditMode(true);
  }

  async function handleCreateSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    setSaving(true);
    try {
      const common = {
        first_name: createForm.first_name,
        last_name: createForm.last_name,
        birth_date: createForm.birth_date || undefined,
        passport_series: createForm.passport_series || undefined,
        pinfl: createForm.pinfl || undefined,
        phone: createForm.phone,
      };
      // Hamshirada guruh yo'q — u butun bog'chani ko'radi, shuning uchun
      // alohida endpoint.
      if (createForm.role === "nurse") {
        await createNurse(token, common);
      } else {
        await createTeacher(token, { ...common, group_id: createForm.group_id || undefined });
      }
      setCreateForm(EMPTY_FORM);
      setShowCreate(false);
      setNotice("Xodim yaratildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Xodim yaratishda xatolik");
    } finally {
      setSaving(false);
    }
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
        middle_name: editForm.middle_name || null,
        birth_date: editForm.birth_date || null,
        passport_series: editForm.passport_series || null,
        pinfl: editForm.pinfl || null,
        phone: editForm.phone || null,
        // Hamshirada guruh tushunchasi yo'q — maydonni yubormaymiz, aks holda
        // backend uni tarbiyachi guruhini bo'shatish deb o'qishi mumkin edi.
        ...(editForm.role === "nurse" ? {} : { group_id: editForm.group_id || null }),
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
      setNotice("Xodim o'chirildi");
      if (detailId === id) closeDetail();
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "O'chirishda xatolik");
    } finally {
      setDeleting(false);
      setConfirmDeleteId(null);
    }
  }

  if (loading) return null;
  if (!user) return null;

  if (user.role !== "tenant_admin") {
    return <p className="text-sm text-[var(--color-muted)]">Bu bo&apos;lim faqat bog&apos;cha admin uchun mavjud.</p>;
  }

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

      <div className="flex items-center justify-between pb-4">
        <h1 className="text-2xl font-medium text-black dark:text-white">Xodimlar</h1>
        <button
          onClick={() => setShowCreate(true)}
          className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
        >
          Xodim qo&apos;shish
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
        <TableFilters
          filters={filters}
          onChange={setFilters}
          groupNames={groups.map((g) => g.name)}
          resultCount={filtered.length}
          searchPlaceholder="Ism, familya yoki PINFIL bo'yicha qidirish"
        />

        <div className="mt-2 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-[var(--color-panel-border)] text-[var(--color-muted)] dark:border-zinc-800">
                <SortableTh label="Ism familya" sortKey="name" sort={sort} onToggle={toggleSort} />
                <SortableTh label="Rol" sortKey="role" sort={sort} onToggle={toggleSort} />
                <SortableTh label="Telefon" sortKey="phone" sort={sort} onToggle={toggleSort} />
                <SortableTh
                  label="Hujjat seriyasi"
                  sortKey="passport"
                  sort={sort}
                  onToggle={toggleSort}
                  className="hidden lg:table-cell"
                />
                <SortableTh
                  label="Guruh"
                  sortKey="group"
                  sort={sort}
                  onToggle={toggleSort}
                  className="hidden sm:table-cell"
                />
                <SortableTh label="Holat" sortKey="status" sort={sort} onToggle={toggleSort} />
                <SortableTh label="Amal" sort={sort} onToggle={toggleSort} />
              </tr>
            </thead>
            <tbody>
              {sorted.map((t) => (
                <tr
                  key={t.id}
                  className="border-b border-[var(--color-panel-border)] last:border-0 transition-colors hover:bg-zinc-50 dark:border-zinc-900 dark:hover:bg-zinc-900"
                >
                  <td className="px-4 py-3">
                    <p className="text-black dark:text-zinc-100">{fullName(t)}</p>
                  </td>
                  <td className="px-4 py-3 text-black dark:text-zinc-100">
                    {ROLE_LABELS[t.role] ?? t.role}
                  </td>
                  <td className="px-4 py-3 text-black dark:text-zinc-100">{t.phone ?? "—"}</td>
                  <td className="hidden px-4 py-3 text-black lg:table-cell dark:text-zinc-100">
                    {t.passport_series ?? "—"}
                  </td>
                  <td className="hidden px-4 py-3 text-black sm:table-cell dark:text-zinc-100">
                    {groupNameFor(t.id)}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge active={t.is_active} />
                  </td>
                  <td className="px-4 py-3">
                    <RowActionsMenu
                      actions={[
                        { label: "Ko'rish", onClick: () => openDetail(t.id) },
                        {
                          label: t.is_active ? "Nofaol qilish" : "Faol qilish",
                          onClick: () => toggleActive(t.id, !t.is_active),
                        },
                        { label: "O'chirish", onClick: () => setConfirmDeleteId(t.id), danger: true },
                      ]}
                    />
                  </td>
                </tr>
              ))}
              {sorted.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-6 text-center text-[var(--color-muted)]">
                    Hozircha xodim yo&apos;q
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Create panel */}
      <SidePanel open={showCreate} onClose={() => setShowCreate(false)} title="Yangi xodim qo'shish">
        <form onSubmit={handleCreateSubmit} className="flex flex-col gap-4">
          {/* Rol birinchi maydon: undan keyingi forma shunga qarab o'zgaradi
              (hamshirada guruh yo'q), ya'ni oxirida tanlansa admin allaqachon
              to'ldirgan maydon g'oyib bo'lardi. */}
          <Field label="Roli" required>
            <select
              value={createForm.role}
              onChange={(e) => setCreateForm({ ...createForm, role: e.target.value as StaffRole })}
              className={inputClass}
            >
              <option value="teacher">Tarbiyachi</option>
              <option value="nurse">Hamshira</option>
            </select>
          </Field>
          <Field label="Ismi" required>
            <input
              required
              value={createForm.first_name}
              onChange={(e) => setCreateForm({ ...createForm, first_name: e.target.value })}
              className={inputClass}
            />
          </Field>
          <Field label="Familyasi" required>
            <input
              required
              value={createForm.last_name}
              onChange={(e) => setCreateForm({ ...createForm, last_name: e.target.value })}
              className={inputClass}
            />
          </Field>
          <Field label="Tug'ilgan sana">
            <input
              type="date"
              value={createForm.birth_date}
              onChange={(e) => setCreateForm({ ...createForm, birth_date: e.target.value })}
              className={inputClass}
            />
          </Field>
          <Field label="Telefon" required>
            <PhoneInput required value={createForm.phone} onChange={(v) => setCreateForm({ ...createForm, phone: v })} />
          </Field>
          <Field label="Pasport seriya raqami">
            <input
              value={createForm.passport_series}
              onChange={(e) => setCreateForm({ ...createForm, passport_series: e.target.value })}
              placeholder="AD1234567"
              className={inputClass}
            />
          </Field>
          <Field label="PINFIL">
            <input
              value={createForm.pinfl}
              onChange={(e) => setCreateForm({ ...createForm, pinfl: e.target.value })}
              maxLength={14}
              className={inputClass}
            />
          </Field>
          {createForm.role === "teacher" && (
            <Field label="Guruh">
              <select
                value={createForm.group_id}
                onChange={(e) => setCreateForm({ ...createForm, group_id: e.target.value })}
                className={inputClass}
              >
                <option value="">Guruh tayinlanmagan</option>
                {groups.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.name}
                  </option>
                ))}
              </select>
            </Field>
          )}

          <div className="mt-2 flex gap-2">
            <button
              disabled={saving}
              className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
            >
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

      {/* Detail / edit panel */}
      <SidePanel open={detailId !== null} onClose={closeDetail} title={editMode ? "Xodimni tahrirlash" : "Xodim ma'lumotlari"}>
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
            <Field label="Otasining ismi">
              <input
                value={editForm.middle_name}
                onChange={(e) => setEditForm({ ...editForm, middle_name: e.target.value })}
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
            <Field label="Telefon" required>
              <PhoneInput required value={editForm.phone} onChange={(v) => setEditForm({ ...editForm, phone: v })} />
            </Field>
            <Field label="Pasport seriya raqami">
              <input
                value={editForm.passport_series}
                onChange={(e) => setEditForm({ ...editForm, passport_series: e.target.value })}
                className={inputClass}
              />
            </Field>
            <Field label="PINFIL">
              <input
                value={editForm.pinfl}
                onChange={(e) => setEditForm({ ...editForm, pinfl: e.target.value })}
                maxLength={14}
                className={inputClass}
              />
            </Field>
            {editForm.role === "teacher" && (
              <Field label="Guruh">
                <select
                  value={editForm.group_id}
                  onChange={(e) => setEditForm({ ...editForm, group_id: e.target.value })}
                  className={inputClass}
                >
                  <option value="">Guruh tayinlanmagan</option>
                  {groups.map((g) => (
                    <option key={g.id} value={g.id}>
                      {g.name}
                    </option>
                  ))}
                </select>
              </Field>
            )}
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
              <DetailRow label="Roli" value={ROLE_LABELS[detail.role] ?? detail.role} />
              <DetailRow label="Otasining ismi" value={detail.middle_name ?? "—"} />
              <DetailRow label="Tug'ilgan sana" value={detail.birth_date ? formatDate(detail.birth_date) : "—"} />
              <DetailRow label="PINFIL" value={detail.pinfl ?? "—"} />
              <DetailRow label="Pasport seriya raqami" value={detail.passport_series ?? "—"} />
              <DetailRow label="Telefon" value={detail.phone ?? "—"} />
              {detail.role === "teacher" && <DetailRow label="Guruh" value={detail.group_name ?? "—"} />}
              <DetailRow label="Holat" value={detail.is_active ? "Faol" : "Nofaol"} />
            </div>

            <div className="flex gap-2 border-t border-[var(--color-panel-border)] pt-6 dark:border-zinc-800">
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
        title="Xodimni o'chirish"
        description="Bu amalni ortga qaytarib bo'lmaydi — xodim va u bilan bog'liq yozuvlar butunlay o'chib ketadi. Rostan ham o'chirmoqchimisiz?"
        loading={deleting}
        onConfirm={() => confirmDeleteId && handleDelete(confirmDeleteId)}
        onCancel={() => setConfirmDeleteId(null)}
      />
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

