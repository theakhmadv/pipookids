"use client";

import { useRouter } from "next/navigation";
import { useCallback, useMemo, useState } from "react";
import { DetailRow } from "@/components/DetailRow";
import { useAuth } from "@/components/AuthProvider";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { CountTabs } from "@/components/CountTabs";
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
  type ChildDetailOut,
  type ChildOut,
  type GroupOut,
  type InvoiceOut,
  createChild,
  deleteChild,
  getChild,
  listChildren,
  listGroups,
  listInvoices,
  updateChild,
  updateParentRelation,
} from "@/lib/api";
import { formatCertificate, normalizeCertificate } from "@/lib/format";
import { useAutoReload } from "@/lib/useAutoReload";
import { usePanelFromQuery } from "@/lib/usePanelFromQuery";

type Tab = "all" | "active" | "inactive";
type SortKey = "name" | "certificate" | "pinfl" | "group" | "status";

const STATUS_LABELS: Record<string, string> = {
  pending: "Kutilmoqda",
  pending_confirmation: "Tasdiqlanishi kutilmoqda",
  paid: "To'langan",
  cancelled: "Bekor qilingan",
};

const EMPTY_EDIT_FORM = {
  first_name: "",
  last_name: "",
  middle_name: "",
  birth_date: "",
  birth_certificate_number: "",
  pinfl: "",
  group_id: "",
};

export default function ChildrenPage() {
  const router = useRouter();
  const { user, token, loading } = useAuth();
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [children, setChildren] = useState<ChildOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("all");
  const [filters, setFilters] = useState<TableFilterState>(EMPTY_FILTERS);
  const { sort, toggle: toggleSort } = useSort<SortKey>();

  const [childFirstName, setChildFirstName] = useState("");
  const [childLastName, setChildLastName] = useState("");
  const [childMiddleName, setChildMiddleName] = useState("");
  const [childBirthDate, setChildBirthDate] = useState("");
  const [childCertSeries, setChildCertSeries] = useState("");
  const [childCertNumber, setChildCertNumber] = useState("");
  const [childPinfl, setChildPinfl] = useState("");
  const [childGroupId, setChildGroupId] = useState("");

  const [showChildPanel, setShowChildPanel] = useState(false);

  const [detailId, setDetailId] = useState<string | null>(null);
  const [detail, setDetail] = useState<ChildDetailOut | null>(null);
  const [detailInvoices, setDetailInvoices] = useState<InvoiceOut[]>([]);
  const [editMode, setEditMode] = useState(false);
  const [editForm, setEditForm] = useState(EMPTY_EDIT_FORM);
  const [saving, setSaving] = useState(false);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  const isAdmin = user?.role === "tenant_admin";

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      const [groupsData, childrenData] = await Promise.all([
        listGroups(token),
        listChildren(token, { limit: 500 }),
      ]);
      setGroups(groupsData);
      setChildren(childrenData);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token]);

  useAutoReload(reload);

  function groupNameFor(groupId: string | null) {
    return groups.find((g) => g.id === groupId)?.name ?? "—";
  }

  const counts = useMemo(
    () => ({
      all: children.length,
      active: children.filter((c) => c.is_active).length,
      inactive: children.filter((c) => !c.is_active).length,
    }),
    [children]
  );

  const filtered = useMemo(() => {
    let list = children;
    if (tab === "active") list = list.filter((c) => c.is_active);
    if (tab === "inactive") list = list.filter((c) => !c.is_active);
    return list.filter((c) =>
      matchesFilters(filters, {
        firstName: c.first_name,
        middleName: c.middle_name,
        lastName: c.last_name,
        extra: [c.pinfl, c.birth_certificate_number],
        groups: [groupNameFor(c.group_id)],
        createdAt: c.created_at,
        birthDate: c.birth_date,
      })
    );
    // groupNameFor `groups` ga tayanadi, shuning uchun u ham bog'liqlikda turadi.
  }, [children, tab, filters, groups]); // eslint-disable-line react-hooks/exhaustive-deps

  const sorted = useSorted(filtered, sort, (c, key) => {
    if (key === "name") return `${c.first_name} ${c.last_name}`;
    if (key === "certificate") return c.birth_certificate_number;
    if (key === "pinfl") return c.pinfl;
    if (key === "group") return groupNameFor(c.group_id) === "—" ? null : groupNameFor(c.group_id);
    return c.is_active ? "Faol" : "Nofaol";
  });

  async function toggleActive(id: string, nextActive: boolean) {
    if (!token) return;
    setError(null);
    try {
      const updated = await updateChild(token, id, { is_active: nextActive });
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
      await deleteChild(token, id);
      setNotice("Bola o'chirildi");
      if (detailId === id) closeDetail();
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "O'chirishda xatolik");
    } finally {
      setDeleting(false);
      setConfirmDeleteId(null);
    }
  }

  // useCallback — usePanelFromQuery buni bog'liqlik sifatida oladi.
  const openDetail = useCallback(
    async (id: string) => {
      if (!token) return;
      setDetailId(id);
      setEditMode(false);
      setDetail(null);
      setDetailInvoices([]);
      try {
        const [childData, invoicesData] = await Promise.all([
          getChild(token, id),
          listInvoices(token, { childId: id }),
        ]);
        setDetail(childData);
        setDetailInvoices(invoicesData);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Yuklashda xatolik");
        setDetailId(null);
      }
    },
    [token],
  );

  // Boshqa bo'limdan `/children?id=...` bilan kelinganda panel darhol ochiladi.
  const clearQuery = usePanelFromQuery("/children", openDetail, !!token);

  async function handleRelationChange(parentId: string, relation: string) {
    if (!token || !detailId) return;
    setError(null);
    try {
      await updateParentRelation(
        token,
        detailId,
        parentId,
        relation === "" ? null : (relation as "father" | "mother"),
      );
      // Panelni qayta yuklaymiz — bir bolada ikkita ota bo'lolmaydi, ya'ni
      // server so'rovni rad etgan bo'lishi mumkin va ekran haqiqatga mos
      // qolishi kerak.
      setDetail(await getChild(token, detailId));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Munosabatni o'zgartirishda xatolik");
      setDetail(await getChild(token, detailId));
    }
  }

  function closeDetail() {
    setDetailId(null);
    setDetail(null);
    setDetailInvoices([]);
    setEditMode(false);
    clearQuery();
  }

  function startEdit() {
    if (!detail) return;
    setEditForm({
      first_name: detail.first_name,
      last_name: detail.last_name,
      middle_name: detail.middle_name ?? "",
      birth_date: detail.birth_date ?? "",
      birth_certificate_number: formatCertificate(detail.birth_certificate_number) ?? "",
      pinfl: detail.pinfl ?? "",
      group_id: detail.group_id ?? "",
    });
    setEditMode(true);
  }

  async function handleEditSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !detailId) return;
    setError(null);
    setSaving(true);
    try {
      const updated = await updateChild(token, detailId, {
        first_name: editForm.first_name,
        last_name: editForm.last_name,
        middle_name: editForm.middle_name || null,
        birth_date: editForm.birth_date || null,
        birth_certificate_number: normalizeCertificate(editForm.birth_certificate_number) || null,
        pinfl: editForm.pinfl || null,
        group_id: editForm.group_id || null,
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


  async function handleCreateChild(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    try {
      await createChild(token, {
        first_name: childFirstName,
        last_name: childLastName,
        middle_name: childMiddleName || null,
        birth_date: childBirthDate || null,
        birth_certificate_number: normalizeCertificate(childCertSeries + childCertNumber) || null,
        pinfl: childPinfl || null,
        group_id: childGroupId || null,
      });
      setChildFirstName("");
      setChildLastName("");
      setChildMiddleName("");
      setChildBirthDate("");
      setChildCertSeries("");
      setChildCertNumber("");
      setChildPinfl("");
      setChildGroupId("");
      setShowChildPanel(false);
      setNotice("Bola qo'shildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Bola qo'shishda xatolik");
    }
  }




  if (loading) return null;
  if (!user) return null;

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
        <h1 className="text-2xl font-medium text-black dark:text-white">
          {user.role === "parent" ? "Farzandlarim" : "Bolalar"}
        </h1>
        {isAdmin && (
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => setShowChildPanel(true)}
              className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
            >
              Bola qo&apos;shish
            </button>
          </div>
        )}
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

        {/* `min-w` faqat md dan boshlab. Telefonda u jadvalni ekrandan
            kengaytirib, gorizontal surishga majbur qilardi — hujjat ustunlari
            esa quyida allaqachon yashiringan, ya'ni kenglik kerak emas. */}
        <div className="mt-2 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-[var(--color-panel-border)] text-[var(--color-muted)] dark:border-zinc-800">
                <SortableTh label="Ism familya" sortKey="name" sort={sort} onToggle={toggleSort} />
                {/* Hujjat raqamlari telefonda ko'rinmaydi: ular qidiruvda va
                    kartochkada bor, ro'yxatda esa faqat joy egallaydi. */}
                <SortableTh
                  label="Guvohnoma raqami"
                  sortKey="certificate"
                  sort={sort}
                  onToggle={toggleSort}
                  className="hidden lg:table-cell"
                />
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
              {sorted.map((c) => (
                <tr
                  key={c.id}
                  className="border-b border-[var(--color-panel-border)] last:border-0 transition-colors hover:bg-zinc-50 dark:border-zinc-900 dark:hover:bg-zinc-900"
                >
                  <td className="px-4 py-3">
                    <p className="text-black dark:text-zinc-100">
                      {c.first_name} {c.last_name}
                    </p>
                    <p className="text-xs text-[var(--color-muted)]">{c.birth_date ?? "—"}</p>
                  </td>
                  <td className="hidden px-4 py-3 text-black lg:table-cell dark:text-zinc-100">
                    {formatCertificate(c.birth_certificate_number) ?? "—"}
                  </td>
                  <td className="hidden px-4 py-3 text-black lg:table-cell dark:text-zinc-100">{c.pinfl ?? "—"}</td>
                  <td className="hidden px-4 py-3 text-black sm:table-cell dark:text-zinc-100">
                    {groupNameFor(c.group_id)}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge active={c.is_active} />
                  </td>
                  <td className="px-4 py-3">
                    {isAdmin ? (
                      <RowActionsMenu
                        actions={[
                          { label: "Ko'rish", onClick: () => openDetail(c.id) },
                          {
                            label: c.is_active ? "Nofaol qilish" : "Faol qilish",
                            onClick: () => toggleActive(c.id, !c.is_active),
                          },
                          { label: "O'chirish", onClick: () => setConfirmDeleteId(c.id), danger: true },
                        ]}
                      />
                    ) : (
                      <RowActionsMenu actions={[{ label: "Ko'rish", onClick: () => openDetail(c.id) }]} />
                    )}
                  </td>
                </tr>
              ))}
              {sorted.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-[var(--color-muted)]">
                    Hozircha bolalar yo&apos;q
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>


      <SidePanel open={showChildPanel} onClose={() => setShowChildPanel(false)} title="Yangi bola qo'shish">
        <form onSubmit={handleCreateChild} className="flex flex-col gap-4">
          <Field label="Ismi" required>
            <input
              required
              value={childFirstName}
              onChange={(e) => setChildFirstName(e.target.value)}
              className={inputClass}
            />
          </Field>
          <Field label="Familyasi" required>
            <input
              required
              value={childLastName}
              onChange={(e) => setChildLastName(e.target.value)}
              className={inputClass}
            />
          </Field>
          <Field label="Otasining ismi">
            <input
              value={childMiddleName}
              onChange={(e) => setChildMiddleName(e.target.value)}
              className={inputClass}
            />
          </Field>
          <Field label="Tug'ilgan sana">
            <input
              type="date"
              value={childBirthDate}
              onChange={(e) => setChildBirthDate(e.target.value)}
              className={inputClass}
            />
          </Field>
          {/* Raqamda uzunlik cheklovi ataylab yo'q. Ilgari u 7 xonaga
              cheklangan edi, hozirgi `T` seriyasining raqami esa 8 xonali —
              ya'ni eng ko'p uchraydigan guvohnomani kiritib bo'lmasdi. */}
          <Field label="Guvohnoma seriya raqami">
            <div className="flex gap-2">
              <input
                value={childCertSeries}
                onChange={(e) => setChildCertSeries(e.target.value.toUpperCase())}
                placeholder="T"
                className={`w-28 ${inputClass}`}
              />
              <input
                value={childCertNumber}
                onChange={(e) => setChildCertNumber(e.target.value.replace(/\D/g, ""))}
                placeholder="45689115"
                className={`flex-1 ${inputClass}`}
              />
            </div>
          </Field>
          <Field label="PINFIL">
            <input
              value={childPinfl}
              onChange={(e) => setChildPinfl(e.target.value.replace(/\D/g, ""))}
              maxLength={14}
              className={inputClass}
            />
          </Field>
          <Field label="Guruh">
            <select
              value={childGroupId}
              onChange={(e) => setChildGroupId(e.target.value)}
              className={inputClass}
            >
              <option value="">Guruhsiz</option>
              {groups.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name}
                </option>
              ))}
            </select>
          </Field>
          <div className="mt-2 flex gap-2">
            <button className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110">
              Qo&apos;shish
            </button>
            <button
              type="button"
              onClick={() => setShowChildPanel(false)}
              className="rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              Bekor qilish
            </button>
          </div>
        </form>
      </SidePanel>

      {/* Detail / edit panel */}
      <SidePanel open={detailId !== null} onClose={closeDetail} title={editMode ? "Bolani tahrirlash" : "Bola ma'lumotlari"}>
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
            <Field label="Guvohnoma raqami">
              <input
                value={editForm.birth_certificate_number}
                onChange={(e) => setEditForm({ ...editForm, birth_certificate_number: e.target.value.toUpperCase() })}
                placeholder="T 45689115"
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
            <Field label="Guruh">
              <select
                value={editForm.group_id}
                onChange={(e) => setEditForm({ ...editForm, group_id: e.target.value })}
                className={inputClass}
              >
                <option value="">Guruhsiz</option>
                {groups.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.name}
                  </option>
                ))}
              </select>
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
              <DetailRow label="Ism familya" value={`${detail.first_name} ${detail.last_name}`} />
              <DetailRow label="Otasining ismi" value={detail.middle_name ?? "—"} />
              <DetailRow label="Tug'ilgan sana" value={detail.birth_date ?? "—"} />
              <DetailRow label="Guruh" value={detail.group_name ?? "—"} />
              <DetailRow
                label="Guvohnoma raqami"
                value={formatCertificate(detail.birth_certificate_number) ?? "—"}
              />
              <DetailRow label="PINFIL" value={detail.pinfl ?? "—"} />
              <DetailRow label="Holat" value={detail.is_active ? "Faol" : "Nofaol"} />
            </div>

            <div className="mt-6 border-t border-[var(--color-panel-border)] pt-4 dark:border-zinc-800">
              <h3 className="text-sm font-medium text-black dark:text-white">Ota-onalar</h3>
              <ul className="mt-3 flex flex-col gap-1">
                {detail.parents.map((p) => (
                  <li
                    key={p.id}
                    // Ota-ona o'z bo'limida ochiladi — xodimlar sahifasida emas.
                    onClick={isAdmin ? () => router.push(`/parents?id=${p.id}`) : undefined}
                    className={`flex justify-between rounded-lg px-2 py-1.5 text-sm transition-colors ${
                      isAdmin ? "cursor-pointer hover:bg-zinc-50 dark:hover:bg-zinc-900" : ""
                    }`}
                  >
                    <span className="text-black dark:text-zinc-100">
                      {p.first_name} {p.last_name}
                    </span>
                    {isAdmin ? (
                      // Munosabatni shu yerdan tuzatish mumkin. Ilgari u faqat
                      // bog'lash paytida o'rnatilardi va keyin o'zgartirib
                      // bo'lmasdi — bbit importida u avtomatik aniqlangani
                      // uchun xato bo'lishi ehtimoli bor.
                      <select
                        value={p.relation ?? ""}
                        onClick={(e) => e.stopPropagation()}
                        onChange={(e) => handleRelationChange(p.id, e.target.value)}
                        className="rounded-lg border border-[var(--color-panel-border)] bg-transparent px-2 py-1 text-xs text-[var(--color-muted)] outline-none focus:border-[var(--color-brand)] dark:border-zinc-700"
                      >
                        <option value="">Ko&apos;rsatilmagan</option>
                        <option value="father">Otasi</option>
                        <option value="mother">Onasi</option>
                      </select>
                    ) : (
                      <span className="text-[var(--color-muted)]">
                        {p.relation === "father" ? "Otasi" : p.relation === "mother" ? "Onasi" : "—"}
                      </span>
                    )}
                  </li>
                ))}
                {detail.parents.length === 0 && (
                  <li className="px-2 py-1.5 text-sm text-[var(--color-muted)]">Bog&apos;langan ota-ona yo&apos;q</li>
                )}
              </ul>
            </div>

            <div className="mt-6 border-t border-[var(--color-panel-border)] pt-4 dark:border-zinc-800">
              <h3 className="text-sm font-medium text-black dark:text-white">To&apos;lov tarixi</h3>
              <table className="mt-3 w-full text-left text-sm">
                <thead>
                  <tr className="text-[var(--color-muted)]">
                    <th className="pb-2 font-normal">Davr</th>
                    <th className="pb-2 font-normal">Summa</th>
                    <th className="pb-2 font-normal">Holati</th>
                  </tr>
                </thead>
                <tbody>
                  {detailInvoices.map((inv) => (
                    <tr key={inv.id} className="border-t border-[var(--color-panel-border)] dark:border-zinc-900">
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
                  {detailInvoices.length === 0 && (
                    <tr>
                      <td colSpan={3} className="py-4 text-center text-[var(--color-muted)]">
                        To&apos;lov tarixi yo&apos;q
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            {isAdmin && (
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
            )}
          </>
        )}
      </SidePanel>

      <ConfirmDialog
        open={confirmDeleteId !== null}
        title="Bolani o'chirish"
        description="Bu amalni ortga qaytarib bo'lmaydi — bola va u bilan bog'liq to'lov hamda davomat yozuvlari butunlay o'chib ketadi. Rostan ham o'chirmoqchimisiz?"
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

