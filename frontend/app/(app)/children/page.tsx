"use client";

import { Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { CountTabs } from "@/components/CountTabs";
import { PhoneInput } from "@/components/PhoneInput";
import { RowActionsMenu } from "@/components/RowActionsMenu";
import { SidePanel } from "@/components/SidePanel";
import { StatusBadge } from "@/components/StatusBadge";
import {
  ApiError,
  type ChildDetailOut,
  type ChildOut,
  type GroupOut,
  type InvoiceOut,
  createChild,
  createGroup,
  createParent,
  deleteChild,
  getChild,
  linkParent,
  listChildren,
  listGroups,
  listInvoices,
  updateChild,
} from "@/lib/api";
import { formatCertificate, normalizeCertificate } from "@/lib/format";

type Tab = "all" | "active" | "inactive";

const STATUS_LABELS: Record<string, string> = {
  pending: "Kutilmoqda",
  pending_confirmation: "Tasdiqlanishi kutilmoqda",
  paid: "To'langan",
  cancelled: "Bekor qilingan",
};

const EMPTY_EDIT_FORM = {
  first_name: "",
  last_name: "",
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
  const [search, setSearch] = useState("");

  const [groupName, setGroupName] = useState("");
  const [groupAgeRange, setGroupAgeRange] = useState("");

  const [childFirstName, setChildFirstName] = useState("");
  const [childLastName, setChildLastName] = useState("");
  const [childMiddleName, setChildMiddleName] = useState("");
  const [childBirthDate, setChildBirthDate] = useState("");
  const [childCertSeries, setChildCertSeries] = useState("");
  const [childCertNumber, setChildCertNumber] = useState("");
  const [childPinfl, setChildPinfl] = useState("");
  const [childGroupId, setChildGroupId] = useState("");

  const [linkChildId, setLinkChildId] = useState("");
  const [linkParentPinfl, setLinkParentPinfl] = useState("");
  const [linkRelation, setLinkRelation] = useState<"" | "father" | "mother">("");
  const [linking, setLinking] = useState(false);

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

  const [showGroupPanel, setShowGroupPanel] = useState(false);
  const [showChildPanel, setShowChildPanel] = useState(false);
  const [showParentPanel, setShowParentPanel] = useState(false);
  const [showLinkPanel, setShowLinkPanel] = useState(false);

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

  useEffect(() => {
    reload();
  }, [reload]);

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
    const q = search.trim();
    if (q) list = list.filter((c) => (c.pinfl ?? "").includes(q));
    return list;
  }, [children, tab, search]);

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

  async function openDetail(id: string) {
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
  }

  function closeDetail() {
    setDetailId(null);
    setDetail(null);
    setDetailInvoices([]);
    setEditMode(false);
  }

  function startEdit() {
    if (!detail) return;
    setEditForm({
      first_name: detail.first_name,
      last_name: detail.last_name,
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

  async function handleCreateGroup(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    try {
      await createGroup(token, groupName, groupAgeRange || undefined);
      setGroupName("");
      setGroupAgeRange("");
      setShowGroupPanel(false);
      setNotice("Guruh yaratildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Guruh yaratishda xatolik");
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
        middle_name: childMiddleName,
        birth_date: childBirthDate,
        birth_certificate_number: normalizeCertificate(childCertSeries + childCertNumber),
        pinfl: childPinfl,
        group_id: childGroupId,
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

  async function handlePChildChange(childId: string) {
    setPChildId(childId);
    setPRelation("");
    setPChildHasFather(false);
    if (!token || !childId) return;
    try {
      const detail = await getChild(token, childId);
      const hasFather = detail.parents.some((p) => p.relation === "father");
      setPChildHasFather(hasFather);
      setPRelation(hasFather ? "mother" : "");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Farzand ma'lumotini yuklashda xatolik");
    }
  }

  async function handleCreateParent(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    if (!pRelation) {
      setError("Ota yoki Onasini tanlang");
      return;
    }
    setError(null);
    try {
      await createParent(token, {
        first_name: pFirstName,
        last_name: pLastName,
        middle_name: pMiddleName,
        birth_date: pBirthDate,
        phone: pPhone,
        passport_series: pPassportSeries + pPassportNumber,
        pinfl: pPinfl,
        child_id: pChildId,
        relation: pRelation,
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
      setShowParentPanel(false);
      setNotice("Ota-ona yaratildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ota-ona yaratishda xatolik");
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
              onClick={() => setShowLinkPanel(true)}
              className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
            >
              Ota-onani bog&apos;lash
            </button>
            <button
              onClick={() => setShowParentPanel(true)}
              className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
            >
              Ota-ona qo&apos;shish
            </button>
            <button
              onClick={() => setShowGroupPanel(true)}
              className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
            >
              Guruh qo&apos;shish
            </button>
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
          <table className="w-full min-w-[820px] text-left text-sm">
            <thead>
              <tr className="border-b border-[var(--color-panel-border)] text-[var(--color-muted)] dark:border-zinc-800">
                <th className="px-4 py-2 font-normal">F.I.Sh.</th>
                <th className="px-4 py-2 font-normal">Guvohnoma raqami</th>
                <th className="px-4 py-2 font-normal">PINFIL</th>
                <th className="px-4 py-2 font-normal">Guruh</th>
                <th className="px-4 py-2 font-normal">Holat</th>
                <th className="px-4 py-2 font-normal">Amal</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((c) => (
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
                  <td className="px-4 py-3 text-black dark:text-zinc-100">
                    {formatCertificate(c.birth_certificate_number) ?? "—"}
                  </td>
                  <td className="px-4 py-3 text-black dark:text-zinc-100">{c.pinfl ?? "—"}</td>
                  <td className="px-4 py-3 text-black dark:text-zinc-100">{groupNameFor(c.group_id)}</td>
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
              {filtered.length === 0 && (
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

      <SidePanel open={showGroupPanel} onClose={() => setShowGroupPanel(false)} title="Guruh qo'shish">
        <form onSubmit={handleCreateGroup} className="flex flex-col gap-4">
          <Field label="Guruh nomi" required>
            <input
              required
              value={groupName}
              onChange={(e) => setGroupName(e.target.value)}
              className={inputClass}
            />
          </Field>
          <Field label="Yosh oralig'i">
            <input
              value={groupAgeRange}
              onChange={(e) => setGroupAgeRange(e.target.value)}
              placeholder="3-4"
              className={inputClass}
            />
          </Field>
          <div className="mt-2 flex gap-2">
            <button className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110">
              Qo&apos;shish
            </button>
            <button
              type="button"
              onClick={() => setShowGroupPanel(false)}
              className="rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              Bekor qilish
            </button>
          </div>
        </form>
      </SidePanel>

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
          <Field label="Otasining ismi" required>
            <input
              required
              value={childMiddleName}
              onChange={(e) => setChildMiddleName(e.target.value)}
              className={inputClass}
            />
          </Field>
          <Field label="Tug'ilgan sana" required>
            <input
              required
              type="date"
              value={childBirthDate}
              onChange={(e) => setChildBirthDate(e.target.value)}
              className={inputClass}
            />
          </Field>
          <Field label="Guvohnoma seriya raqami" required>
            <div className="flex gap-2">
              <input
                required
                value={childCertSeries}
                onChange={(e) => setChildCertSeries(e.target.value.toUpperCase())}
                placeholder="I-SR"
                maxLength={6}
                className={`w-28 ${inputClass}`}
              />
              <input
                required
                value={childCertNumber}
                onChange={(e) => setChildCertNumber(e.target.value.replace(/\D/g, "").slice(0, 7))}
                placeholder="1234567"
                maxLength={7}
                className={`flex-1 ${inputClass}`}
              />
            </div>
          </Field>
          <Field label="PINFIL" required>
            <input
              required
              value={childPinfl}
              onChange={(e) => setChildPinfl(e.target.value.replace(/\D/g, ""))}
              maxLength={14}
              className={inputClass}
            />
          </Field>
          <Field label="Guruh" required>
            <select
              required
              value={childGroupId}
              onChange={(e) => setChildGroupId(e.target.value)}
              className={inputClass}
            >
              <option value="">Guruhni tanlang</option>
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

      <SidePanel open={showParentPanel} onClose={() => setShowParentPanel(false)} title="Ota-ona qo'shish">
        <form onSubmit={handleCreateParent} className="flex flex-col gap-4">
          <Field label="Ismi" required>
            <input required value={pFirstName} onChange={(e) => setPFirstName(e.target.value)} className={inputClass} />
          </Field>
          <Field label="Familyasi" required>
            <input required value={pLastName} onChange={(e) => setPLastName(e.target.value)} className={inputClass} />
          </Field>
          <Field label="Otasining ismi" required>
            <input required value={pMiddleName} onChange={(e) => setPMiddleName(e.target.value)} className={inputClass} />
          </Field>
          <Field label="Tug'ilgan sana" required>
            <input required type="date" value={pBirthDate} onChange={(e) => setPBirthDate(e.target.value)} className={inputClass} />
          </Field>
          <Field label="Telefon" required>
            <PhoneInput required value={pPhone} onChange={setPPhone} />
          </Field>
          <Field label="Pasport seriya raqami" required>
            <div className="flex gap-2">
              <input
                required
                value={pPassportSeries}
                onChange={(e) => setPPassportSeries(e.target.value.toUpperCase().slice(0, 2))}
                placeholder="AD"
                maxLength={2}
                className={`w-20 ${inputClass}`}
              />
              <input
                required
                value={pPassportNumber}
                onChange={(e) => setPPassportNumber(e.target.value.replace(/\D/g, "").slice(0, 7))}
                placeholder="1234567"
                maxLength={7}
                className={`flex-1 ${inputClass}`}
              />
            </div>
          </Field>
          <Field label="PINFIL" required>
            <input
              required
              value={pPinfl}
              onChange={(e) => setPPinfl(e.target.value.replace(/\D/g, ""))}
              maxLength={14}
              className={inputClass}
            />
          </Field>
          <Field label="Farzandi" required>
            <select required value={pChildId} onChange={(e) => handlePChildChange(e.target.value)} className={inputClass}>
              <option value="">Farzandni tanlang</option>
              {children.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.first_name} {c.last_name}
                </option>
              ))}
            </select>
          </Field>
          {pChildId && (
            <Field label="Qarindoshligi" required>
              <select
                required
                value={pRelation}
                onChange={(e) => setPRelation(e.target.value as "father" | "mother")}
                className={inputClass}
              >
                <option value="">Otasimi, onasimi?</option>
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
            <button className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110">
              Yaratish
            </button>
            <button
              type="button"
              onClick={() => setShowParentPanel(false)}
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
        <form onSubmit={handleLinkParent} className="flex flex-col gap-4">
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
                placeholder="I-SR 1234567"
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
              <DetailRow label="F.I.Sh." value={`${detail.first_name} ${detail.last_name}`} />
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
                    onClick={isAdmin ? () => router.push(`/staff/${p.id}`) : undefined}
                    className={`flex justify-between rounded-lg px-2 py-1.5 text-sm transition-colors ${
                      isAdmin ? "cursor-pointer hover:bg-zinc-50 dark:hover:bg-zinc-900" : ""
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

function DetailRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-[var(--color-panel-border)] pb-3 dark:border-zinc-900">
      <span className="text-sm text-[var(--color-muted)]">{label}</span>
      <span className="text-sm font-semibold text-black dark:text-white">{value}</span>
    </div>
  );
}
