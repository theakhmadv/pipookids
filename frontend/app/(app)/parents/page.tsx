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
  type ChildOut,
  type GroupOut,
  type UserDetailOut,
  type UserOut,
  createParent,
  deleteUser,
  getChild,
  getUser,
  linkParent,
  listChildren,
  listGroups,
  listUsers,
  updateUser,
} from "@/lib/api";
import { useAutoReload } from "@/lib/useAutoReload";
import { usePanelFromQuery } from "@/lib/usePanelFromQuery";

type Tab = "all" | "active" | "inactive";
type SortKey = "name" | "phone" | "pinfl" | "group" | "status";

const EMPTY_EDIT_FORM = {
  first_name: "",
  last_name: "",
  middle_name: "",
  birth_date: "",
  passport_series: "",
  pinfl: "",
  phone: "",
};

function fullName(u: { first_name: string | null; last_name: string | null }): string {
  return [u.first_name, u.last_name].filter(Boolean).join(" ") || "—";
}

export default function ParentsPage() {
  const { user, token, loading } = useAuth();
  const [parents, setParents] = useState<UserOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("all");
  const [filters, setFilters] = useState<TableFilterState>(EMPTY_FILTERS);
  const { sort, toggle: toggleSort } = useSort<SortKey>();

  // Ota-ona yaratish va mavjud ota-onani yana bir farzandga bog'lash — ikkalasi
  // ham ota-ona ustidagi amal, shuning uchun shu sahifada turadi.
  const [children, setChildren] = useState<ChildOut[]>([]);
  const [groups, setGroups] = useState<GroupOut[]>([]);

  const [showCreatePanel, setShowCreatePanel] = useState(false);
  const [pFirstName, setPFirstName] = useState("");
  const [pLastName, setPLastName] = useState("");
  const [pMiddleName, setPMiddleName] = useState("");
  const [pBirthDate, setPBirthDate] = useState("");
  const [pPhone, setPPhone] = useState("");
  const [pPassportSeries, setPPassportSeries] = useState("");
  const [pPassportNumber, setPPassportNumber] = useState("");
  const [pPinfl, setPPinfl] = useState("");
  const [pChildId, setPChildId] = useState("");
  const [pRelation, setPRelation] = useState<"father" | "mother" | "">("");
  const [pChildHasFather, setPChildHasFather] = useState(false);
  const [creating, setCreating] = useState(false);

  const [showLinkPanel, setShowLinkPanel] = useState(false);
  const [linkChildId, setLinkChildId] = useState("");
  const [linkParentPinfl, setLinkParentPinfl] = useState("");
  const [linkRelation, setLinkRelation] = useState<"" | "father" | "mother">("");
  const [linking, setLinking] = useState(false);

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
      const [usersData, childrenData, groupsData] = await Promise.all([
        listUsers(token, { role: "parent", limit: 500 }),
        listChildren(token, { limit: 500 }),
        listGroups(token),
      ]);
      setParents(usersData);
      setChildren(childrenData);
      setGroups(groupsData);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token]);

  useAutoReload(reload);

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
    return list.filter((p) =>
      matchesFilters(filters, {
        firstName: p.first_name,
        middleName: p.middle_name,
        lastName: p.last_name,
        extra: [p.pinfl, p.phone],
        groups: p.group_names,
        createdAt: p.created_at,
        birthDate: p.birth_date,
      })
    );
  }, [parents, tab, filters]);

  const sorted = useSorted(filtered, sort, (p, key) => {
    // Saralash ustunda ko'rinayotgan matn bo'yicha borishi kerak. Ilgari u
    // otasining ismini ham hisobga olardi va ro'yxat ko'zga tasodifiy
    // tartibda saralangandek ko'rinardi.
    if (key === "name") return fullName(p);
    if (key === "phone") return p.phone;
    if (key === "pinfl") return p.pinfl;
    if (key === "group") return p.group_names.join(", ") || null;
    return p.is_active ? "Faol" : "Nofaol";
  });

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

  // useCallback — quyidagi effekt buni bog'liqlik sifatida oladi; oddiy
  // funksiya bo'lsa har renderda yangisi yaralib, effekt qayta ishga tushardi.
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

  // Bola kartochkasidan `/parents?id=...` bilan kelinganda o'sha ota-onaning
  // paneli darhol ochiladi.
  const clearQuery = usePanelFromQuery("/parents", openDetail, !!token);

  function closeDetail() {
    setDetailId(null);
    setDetail(null);
    setEditMode(false);
    clearQuery();
  }

  function startEdit() {
    if (!detail) return;
    setEditForm({
      first_name: detail.first_name ?? "",
      last_name: detail.last_name ?? "",
      middle_name: detail.middle_name ?? "",
      birth_date: detail.birth_date ?? "",
      passport_series: detail.passport_series ?? "",
      pinfl: detail.pinfl ?? "",
      phone: detail.phone ?? "",
    });
    setEditMode(true);
  }

  async function handleChildChange(childId: string) {
    setPChildId(childId);
    setPRelation("");
    setPChildHasFather(false);
    if (!token || !childId) return;
    try {
      const detailForChild = await getChild(token, childId);
      const hasFather = detailForChild.parents.some((p) => p.relation === "father");
      setPChildHasFather(hasFather);
      setPRelation(hasFather ? "mother" : "");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Farzand ma'lumotini yuklashda xatolik");
    }
  }

  async function handleCreateParent(e: React.FormEvent) {
    e.preventDefault();
    if (!token || creating) return;
    setError(null);
    setCreating(true);
    try {
      await createParent(token, {
        first_name: pFirstName || null,
        last_name: pLastName || null,
        middle_name: pMiddleName || null,
        birth_date: pBirthDate || null,
        phone: pPhone || null,
        // Ikkalasi ham bo'sh bo'lsa pasport umuman yuborilmaydi. Faqat biri
        // to'ldirilgan bo'lsa backend formatni tekshiradi va qaysi maydon
        // to'liq emasligini aytadi.
        passport_series: (pPassportSeries + pPassportNumber) || null,
        pinfl: pPinfl || null,
        child_id: pChildId || null,
        relation: pRelation || null,
      });
      setPFirstName("");
      setPLastName("");
      setPMiddleName("");
      setPBirthDate("");
      setPPhone("");
      setPPassportSeries("");
      setPPassportNumber("");
      setPPinfl("");
      setPChildId("");
      setPRelation("");
      setPChildHasFather(false);
      setShowCreatePanel(false);
      setNotice("Ota-ona yaratildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ota-ona yaratishda xatolik");
    } finally {
      setCreating(false);
    }
  }

  async function handleLinkParent(e: React.FormEvent) {
    e.preventDefault();
    if (!token || linking) return;
    setError(null);
    setLinking(true);
    try {
      await linkParent(token, linkChildId, linkParentPinfl, linkRelation || undefined);
      setLinkParentPinfl("");
      setLinkChildId("");
      setLinkRelation("");
      setShowLinkPanel(false);
      setNotice("Ota-ona bolaga bog'landi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Bog'lashda xatolik");
    } finally {
      setLinking(false);
    }
  }

  async function handleEditSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !detailId) return;
    setError(null);
    setSaving(true);
    try {
      const updated = await updateUser(token, detailId, {
        first_name: editForm.first_name || null,
        last_name: editForm.last_name || null,
        middle_name: editForm.middle_name || null,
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

      <div className="flex flex-wrap items-center justify-between gap-3 pb-4">
        <h1 className="text-2xl font-medium text-black dark:text-white">Ota-onalar</h1>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => setShowLinkPanel(true)}
            className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
          >
            Ota-onani bog&apos;lash
          </button>
          <button
            onClick={() => setShowCreatePanel(true)}
            className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
          >
            Ota-ona qo&apos;shish
          </button>
        </div>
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
                {/* Telefon telefonda ham qoladi: ota-ona bilan bog'lanish —
                    bu ro'yxatdan eng ko'p so'raladigan narsa. */}
                <SortableTh label="Telefon" sortKey="phone" sort={sort} onToggle={toggleSort} />
                <SortableTh
                  label="PINFIL"
                  sortKey="pinfl"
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
              {sorted.map((p) => (
                <tr
                  key={p.id}
                  className="border-b border-[var(--color-panel-border)] last:border-0 transition-colors hover:bg-zinc-50 dark:border-zinc-900 dark:hover:bg-zinc-900"
                >
                  {/* Otasining ismi ataylab yo'q. U bu yerda ism bilan familya
                      orasiga tushib, ustunni o'qishni qiyinlashtirardi —
                      "Aziz Akmalovich Karimov" da ko'z familyani darrov
                      topolmaydi. Kartochkada alohida qator bo'lib turibdi. */}
                  <td className="px-4 py-3 text-black dark:text-zinc-100">{fullName(p)}</td>
                  <td className="px-4 py-3 text-black dark:text-zinc-100">{p.phone ?? "—"}</td>
                  <td className="hidden px-4 py-3 text-black lg:table-cell dark:text-zinc-100">{p.pinfl ?? "—"}</td>
                  <td className="hidden px-4 py-3 text-black sm:table-cell dark:text-zinc-100">
                    {p.group_names.length > 0 ? p.group_names.join(", ") : "—"}
                  </td>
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
              {sorted.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-[var(--color-muted)]">
                    Hozircha ota-ona yo&apos;q
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <SidePanel open={showCreatePanel} onClose={() => setShowCreatePanel(false)} title="Ota-ona qo'shish">
        <form onSubmit={handleCreateParent} className="flex flex-col gap-4">
          <Field label="Ismi">
            <input value={pFirstName} onChange={(e) => setPFirstName(e.target.value)} className={inputClass} />
          </Field>
          <Field label="Familyasi">
            <input value={pLastName} onChange={(e) => setPLastName(e.target.value)} className={inputClass} />
          </Field>
          <Field label="Otasining ismi">
            <input value={pMiddleName} onChange={(e) => setPMiddleName(e.target.value)} className={inputClass} />
          </Field>
          <Field label="Tug'ilgan sana">
            <input
              type="date"
              value={pBirthDate}
              onChange={(e) => setPBirthDate(e.target.value)}
              className={inputClass}
            />
          </Field>
          <Field label="Telefon">
            <PhoneInput value={pPhone} onChange={setPPhone} />
          </Field>
          <p className="-mt-2 text-xs text-[var(--color-muted)]">
            Telefonsiz ota-ona tizimga kira olmaydi va Telegram xabarlarini olmaydi — raqamini keyinroq
            tahrirlashdan qo&apos;shsangiz ishlab ketadi.
          </p>
          <Field label="Pasport seriya raqami">
            <div className="flex gap-2">
              <input
                value={pPassportSeries}
                onChange={(e) => setPPassportSeries(e.target.value.toUpperCase().slice(0, 2))}
                placeholder="AD"
                maxLength={2}
                className={`w-20 ${inputClass}`}
              />
              <input
                value={pPassportNumber}
                onChange={(e) => setPPassportNumber(e.target.value.replace(/\D/g, "").slice(0, 7))}
                placeholder="1234567"
                maxLength={7}
                className={`flex-1 ${inputClass}`}
              />
            </div>
          </Field>
          <Field label="PINFIL">
            <input
              value={pPinfl}
              onChange={(e) => setPPinfl(e.target.value.replace(/\D/g, ""))}
              maxLength={14}
              className={inputClass}
            />
          </Field>
          <Field label="Farzandi">
            <select value={pChildId} onChange={(e) => handleChildChange(e.target.value)} className={inputClass}>
              <option value="">Hozircha bog&apos;lanmasin</option>
              {children.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.first_name} {c.last_name}
                </option>
              ))}
            </select>
          </Field>
          {pChildId && (
            <Field label="Qarindoshligi">
              <select
                value={pRelation}
                onChange={(e) => setPRelation(e.target.value as "father" | "mother")}
                className={inputClass}
              >
                <option value="">Ko&apos;rsatilmagan</option>
                {!pChildHasFather && <option value="father">Otasi</option>}
                <option value="mother">Onasi</option>
              </select>
            </Field>
          )}
          {pChildHasFather && (
            <p className="text-xs text-[var(--color-muted)]">
              Bu farzandga otasi allaqachon qo&apos;shilgan, shuning uchun faqat onasini qo&apos;sha olasiz.
            </p>
          )}
          <div className="mt-2 flex gap-2">
            <button
              disabled={creating}
              className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
            >
              {creating ? "Yaratilmoqda..." : "Yaratish"}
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

      <SidePanel open={showLinkPanel} onClose={() => setShowLinkPanel(false)} title="Ota-onani bolaga bog'lash">
        <p className="text-xs text-[var(--color-muted)]">
          Agar ota-ona hisobi allaqachon mavjud bo&apos;lsa, uni yana bir farzandga shu yerdan bog&apos;lashingiz
          mumkin.
        </p>
        <form onSubmit={handleLinkParent} className="mt-4 flex flex-col gap-4">
          <Field label="Bola" required>
            <select required value={linkChildId} onChange={(e) => setLinkChildId(e.target.value)} className={inputClass}>
              <option value="">Bolani tanlang</option>
              {children.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.first_name} {c.last_name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Ota-onaning PINFIL" required>
            <input
              required
              value={linkParentPinfl}
              onChange={(e) => setLinkParentPinfl(e.target.value.replace(/\D/g, "").slice(0, 14))}
              maxLength={14}
              className={inputClass}
            />
          </Field>
          <Field label="Munosabati">
            <select
              value={linkRelation}
              onChange={(e) => setLinkRelation(e.target.value as "" | "father" | "mother")}
              className={inputClass}
            >
              <option value="">Ko&apos;rsatilmagan</option>
              <option value="father">Otasi</option>
              <option value="mother">Onasi</option>
            </select>
          </Field>
          <div className="mt-2 flex gap-2">
            <button
              disabled={linking}
              className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
            >
              {linking ? "Bog'lanmoqda..." : "Bog'lash"}
            </button>
            <button
              type="button"
              disabled={linking}
              onClick={() => setShowLinkPanel(false)}
              className="rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm text-zinc-700 hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              Bekor qilish
            </button>
          </div>
        </form>
      </SidePanel>

      {/* Detail / edit panel */}
      <SidePanel open={detailId !== null} onClose={closeDetail} title={editMode ? "Ota-onani tahrirlash" : "Ota-ona ma'lumotlari"}>
        {!detail ? (
          <p className="text-sm text-[var(--color-muted)]">Yuklanmoqda...</p>
        ) : editMode ? (
          <form onSubmit={handleEditSubmit} className="flex flex-col gap-4">
            {/* Ota-onani ismsiz ham yaratish mumkin, shuning uchun bu yerda ham
                majburiy emas — aks holda ismsiz yaratilgan yozuvni umuman
                saqlab bo'lmasdi. */}
            <Field label="Ismi">
              <input
                value={editForm.first_name}
                onChange={(e) => setEditForm({ ...editForm, first_name: e.target.value })}
                className={inputClass}
              />
            </Field>
            <Field label="Familyasi">
              <input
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
              <DetailRow label="Otasining ismi" value={detail.middle_name ?? "—"} />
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

