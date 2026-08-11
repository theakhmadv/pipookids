"use client";

import { useCallback, useMemo, useState } from "react";
import { DetailRow } from "@/components/DetailRow";
import { useAuth } from "@/components/AuthProvider";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { RowActionsMenu } from "@/components/RowActionsMenu";
import { SidePanel } from "@/components/SidePanel";
import { SortableTh, useSort, useSorted } from "@/components/SortableTable";
import {
  ApiError,
  type ChildOut,
  type GroupOut,
  type UserOut,
  createGroup,
  deleteGroup,
  listChildren,
  listGroups,
  listUsers,
  updateGroup,
} from "@/lib/api";
import { useAutoReload } from "@/lib/useAutoReload";

type SortKey = "name" | "age" | "children" | "teacher";

type GroupForm = { name: string; age_range: string; teacher_ids: string[] };

const EMPTY_FORM: GroupForm = { name: "", age_range: "", teacher_ids: [] };

function teacherLabel(t: UserOut): string {
  return [t.first_name, t.last_name].filter(Boolean).join(" ");
}

export default function GroupsPage() {
  const { user, token, loading } = useAuth();
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [teachers, setTeachers] = useState<UserOut[]>([]);
  const [children, setChildren] = useState<ChildOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const { sort, toggle: toggleSort } = useSort<SortKey>("name");

  const [showCreate, setShowCreate] = useState(false);
  const [createForm, setCreateForm] = useState(EMPTY_FORM);
  const [creating, setCreating] = useState(false);

  const [detailId, setDetailId] = useState<string | null>(null);
  const [editMode, setEditMode] = useState(false);
  const [editForm, setEditForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);

  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      const [groupsData, teachersData, childrenData] = await Promise.all([
        listGroups(token),
        listUsers(token, { role: "teacher", limit: 500 }),
        listChildren(token, { limit: 500 }),
      ]);
      setGroups(groupsData);
      setTeachers(teachersData);
      setChildren(childrenData);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token]);

  useAutoReload(reload);

  const sorted = useSorted(groups, sort, (g, key) => {
    if (key === "name") return g.name;
    if (key === "age") return g.age_range;
    if (key === "children") return g.children_count;
    return g.teacher_names.join(", ") || null;
  });

  const detail = useMemo(() => groups.find((g) => g.id === detailId) ?? null, [groups, detailId]);
  const detailChildren = useMemo(
    () => children.filter((c) => c.group_id === detailId),
    [children, detailId]
  );

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!token || creating) return;
    setError(null);
    setCreating(true);
    try {
      const created = await createGroup(token, createForm.name, createForm.age_range || undefined);
      // Tarbiyachilar alohida so'rov bilan biriktiriladi — POST /groups faqat
      // nom va yosh oralig'ini qabul qiladi.
      if (createForm.teacher_ids.length > 0) {
        await updateGroup(token, created.id, { teacher_ids: createForm.teacher_ids });
      }
      setCreateForm(EMPTY_FORM);
      setShowCreate(false);
      setNotice("Guruh yaratildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Guruh yaratishda xatolik");
    } finally {
      setCreating(false);
    }
  }

  function startEdit() {
    if (!detail) return;
    setEditForm({
      name: detail.name,
      age_range: detail.age_range ?? "",
      teacher_ids: detail.teacher_ids,
    });
    setEditMode(true);
  }

  async function handleEdit(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !detailId || saving) return;
    setError(null);
    setSaving(true);
    try {
      await updateGroup(token, detailId, {
        name: editForm.name,
        age_range: editForm.age_range || null,
        teacher_ids: editForm.teacher_ids,
      });
      setEditMode(false);
      setNotice("Guruh yangilandi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Yangilashda xatolik");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(id: string) {
    if (!token) return;
    setError(null);
    setDeleting(true);
    try {
      await deleteGroup(token, id);
      setNotice("Guruh o'chirildi");
      if (detailId === id) closeDetail();
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "O'chirishda xatolik");
    } finally {
      setDeleting(false);
      setConfirmDeleteId(null);
    }
  }

  function closeDetail() {
    setDetailId(null);
    setEditMode(false);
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
        <h1 className="text-2xl font-medium text-black dark:text-white">Guruhlar</h1>
        <button
          onClick={() => setShowCreate(true)}
          className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
        >
          Guruh qo&apos;shish
        </button>
      </div>

      <div className="overflow-hidden rounded-2xl border border-[var(--color-panel-border)] dark:border-zinc-800">
        <div className="flex items-center justify-end px-4 pt-4">
          <p className="text-sm text-[var(--color-muted)]">{groups.length} ta guruh</p>
        </div>

        <div className="mt-2 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-[var(--color-panel-border)] text-[var(--color-muted)] dark:border-zinc-800">
                <SortableTh label="Guruh nomi" sortKey="name" sort={sort} onToggle={toggleSort} />
                <SortableTh
                  label="Yosh oralig'i"
                  sortKey="age"
                  sort={sort}
                  onToggle={toggleSort}
                  className="hidden lg:table-cell"
                />
                <SortableTh label="Bolalar soni" sortKey="children" sort={sort} onToggle={toggleSort} />
                <SortableTh
                  label="Tarbiyachi"
                  sortKey="teacher"
                  sort={sort}
                  onToggle={toggleSort}
                  className="hidden sm:table-cell"
                />
                <SortableTh label="Amal" sort={sort} onToggle={toggleSort} />
              </tr>
            </thead>
            <tbody>
              {sorted.map((g) => (
                <tr
                  key={g.id}
                  className="border-b border-[var(--color-panel-border)] last:border-0 transition-colors hover:bg-zinc-50 dark:border-zinc-900 dark:hover:bg-zinc-900"
                >
                  <td className="px-4 py-3 text-black dark:text-zinc-100">{g.name}</td>
                  <td className="hidden px-4 py-3 text-black lg:table-cell dark:text-zinc-100">
                    {g.age_range ?? "—"}
                  </td>
                  <td className="px-4 py-3 text-black dark:text-zinc-100">{g.children_count}</td>
                  <td className="hidden px-4 py-3 text-black sm:table-cell dark:text-zinc-100">
                    {g.teacher_names.join(", ") || "—"}
                  </td>
                  <td className="px-4 py-3">
                    <RowActionsMenu
                      actions={[
                        { label: "Ko'rish", onClick: () => setDetailId(g.id) },
                        {
                          label: "Tahrirlash",
                          onClick: () => {
                            setDetailId(g.id);
                            setEditForm({
                              name: g.name,
                              age_range: g.age_range ?? "",
                              teacher_ids: g.teacher_ids,
                            });
                            setEditMode(true);
                          },
                        },
                        { label: "O'chirish", onClick: () => setConfirmDeleteId(g.id), danger: true },
                      ]}
                    />
                  </td>
                </tr>
              ))}
              {groups.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-4 py-6 text-center text-[var(--color-muted)]">
                    Hozircha guruh yo&apos;q
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <SidePanel open={showCreate} onClose={() => setShowCreate(false)} title="Guruh qo'shish">
        <form onSubmit={handleCreate} className="flex flex-col gap-4">
          <Field label="Guruh nomi" required>
            <input
              required
              value={createForm.name}
              onChange={(e) => setCreateForm({ ...createForm, name: e.target.value })}
              placeholder="Quyoshcha"
              className={inputClass}
            />
          </Field>
          <Field label="Yosh oralig'i">
            <input
              value={createForm.age_range}
              onChange={(e) => setCreateForm({ ...createForm, age_range: e.target.value })}
              placeholder="3-4"
              className={inputClass}
            />
          </Field>
          <TeacherPicker
            teachers={teachers}
            selected={createForm.teacher_ids}
            onChange={(teacher_ids) => setCreateForm({ ...createForm, teacher_ids })}
          />
          <div className="mt-2 flex gap-2">
            <button
              disabled={creating}
              className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
            >
              {creating ? "Yaratilmoqda..." : "Yaratish"}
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

      <SidePanel
        open={detailId !== null}
        onClose={closeDetail}
        title={editMode ? "Guruhni tahrirlash" : "Guruh ma'lumotlari"}
      >
        {!detail ? (
          <p className="text-sm text-[var(--color-muted)]">Yuklanmoqda...</p>
        ) : editMode ? (
          <form onSubmit={handleEdit} className="flex flex-col gap-4">
            <Field label="Guruh nomi" required>
              <input
                required
                value={editForm.name}
                onChange={(e) => setEditForm({ ...editForm, name: e.target.value })}
                className={inputClass}
              />
            </Field>
            <Field label="Yosh oralig'i">
              <input
                value={editForm.age_range}
                onChange={(e) => setEditForm({ ...editForm, age_range: e.target.value })}
                placeholder="3-4"
                className={inputClass}
              />
            </Field>
            <TeacherPicker
              teachers={teachers}
              selected={editForm.teacher_ids}
              onChange={(teacher_ids) => setEditForm({ ...editForm, teacher_ids })}
            />
            <div className="mt-2 flex gap-2">
              <button
                disabled={saving}
                className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
              >
                {saving ? "Saqlanmoqda..." : "Saqlash"}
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
              <DetailRow label="Guruh nomi" value={detail.name} />
              <DetailRow label="Yosh oralig'i" value={detail.age_range ?? "—"} />
              <DetailRow label="Bolalar soni" value={String(detail.children_count)} />
              <DetailRow
                label={detail.teacher_names.length > 1 ? "Tarbiyachilar" : "Tarbiyachi"}
                value={detail.teacher_names.join(", ") || "—"}
              />
            </div>

            <div className="mt-6 border-t border-[var(--color-panel-border)] pt-4 dark:border-zinc-800">
              <h3 className="text-sm font-medium text-black dark:text-white">Guruhdagi bolalar</h3>
              <ul className="mt-3 flex flex-col gap-1">
                {detailChildren.map((c) => (
                  <li
                    key={c.id}
                    className="flex items-center justify-between px-2 py-1.5 text-sm text-black dark:text-zinc-100"
                  >
                    <span>
                      {c.first_name} {c.last_name}
                    </span>
                    {!c.is_active && <span className="text-xs text-[var(--color-muted)]">nofaol</span>}
                  </li>
                ))}
                {detailChildren.length === 0 && (
                  <li className="px-2 py-1.5 text-sm text-[var(--color-muted)]">Bu guruhda bola yo&apos;q</li>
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
        title="Guruhni o'chirish"
        description="Guruh o'chiriladi. Bolasi bor guruhni o'chirib bo'lmaydi — avval bolalarni boshqa guruhga o'tkazing."
        loading={deleting}
        onConfirm={() => confirmDeleteId && handleDelete(confirmDeleteId)}
        onCancel={() => setConfirmDeleteId(null)}
      />
    </>
  );
}

const inputClass =
  "rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50";

/** Guruhning tarbiyachilari — belgilab tanlanadi.
 *
 * Ilgari bu bitta tanlov ro'yxati edi va guruhga bitta tarbiyachi sig'ardi:
 * ikkinchisini tanlash birinchisini jimgina almashtirardi. Bog'chada esa bir
 * guruhda ikki smena, yordamchi va o'rinbosar bo'ladi.
 *
 * `Field` ishlatilmaydi: u bolalarini `<label>` ichiga o'raydi, bu yerdagi har
 * bir katakchaning esa o'z yorlig'i bor va ichma-ich `<label>` noto'g'ri.
 */
function TeacherPicker({
  teachers,
  selected,
  onChange,
}: {
  teachers: UserOut[];
  selected: string[];
  onChange: (ids: string[]) => void;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <span className="text-sm text-black dark:text-zinc-200">Tarbiyachilar</span>
      {teachers.length === 0 ? (
        <p className="text-sm text-[var(--color-muted)]">
          Hozircha tarbiyachi yo&apos;q — avval «Xodimlar» bo&apos;limidan qo&apos;shing.
        </p>
      ) : (
        <div className="flex max-h-56 flex-col overflow-y-auto rounded-lg border border-[var(--color-panel-border)] p-1 dark:border-zinc-700">
          {teachers.map((t) => {
            const checked = selected.includes(t.id);
            return (
              <label
                key={t.id}
                className="flex items-center gap-2.5 rounded-md px-3 py-2 text-sm text-black hover:bg-zinc-50 dark:text-zinc-100 dark:hover:bg-zinc-900"
              >
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() =>
                    onChange(checked ? selected.filter((id) => id !== t.id) : [...selected, t.id])
                  }
                  className="size-4 accent-[var(--color-brand)]"
                />
                <span>{teacherLabel(t)}</span>
              </label>
            );
          })}
        </div>
      )}
      <p className="text-xs text-[var(--color-muted)]">
        Bir guruhga bir nechta tarbiyachi biriktirsa bo&apos;ladi. Boshqa guruhda turgani shu
        guruhga o&apos;tkaziladi.
      </p>
    </div>
  );
}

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

