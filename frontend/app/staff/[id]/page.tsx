"use client";

import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { PhoneInput } from "@/components/PhoneInput";
import { StatusBadge } from "@/components/StatusBadge";
import {
  ApiError,
  type GroupOut,
  type UserDetailOut,
  deleteUser,
  getUser,
  listGroups,
  updateUser,
} from "@/lib/api";
import { ROLE_LABELS } from "@/lib/roles";
import { useCurrentUser } from "@/lib/useCurrentUser";

export default function StaffDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user, token, loading } = useCurrentUser();
  const [person, setPerson] = useState<UserDetailOut | null>(null);
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [error, setError] = useState<string | null>(null);

  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [birthDate, setBirthDate] = useState("");
  const [phone, setPhone] = useState("");
  const [passport, setPassport] = useState("");
  const [pinfl, setPinfl] = useState("");
  const [groupId, setGroupId] = useState("");

  const isAdmin = user?.role === "tenant_admin";

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      const tasks: Promise<unknown>[] = [getUser(token, id)];
      if (isAdmin) tasks.push(listGroups(token));
      const results = await Promise.all(tasks);
      setPerson(results[0] as UserDetailOut);
      if (isAdmin) setGroups(results[1] as GroupOut[]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, id, isAdmin]);

  useEffect(() => {
    reload();
  }, [reload]);

  function startEdit() {
    if (!person) return;
    setFirstName(person.first_name ?? "");
    setLastName(person.last_name ?? "");
    setBirthDate(person.birth_date ?? "");
    setPhone(person.phone ?? "");
    setPassport(person.passport_series ?? "");
    setPinfl(person.pinfl ?? "");
    setGroupId(person.group_id ?? "");
    setEditing(true);
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !person) return;
    setError(null);
    setSaving(true);
    try {
      const payload: Parameters<typeof updateUser>[2] = {
        first_name: firstName,
        last_name: lastName,
        birth_date: birthDate || null,
        passport_series: passport || null,
        pinfl: pinfl || null,
      };
      if (person.role === "teacher") {
        payload.phone = phone || null;
        payload.group_id = groupId || null;
      } else if (person.role === "parent") {
        payload.phone = phone || null;
      }
      await updateUser(token, id, payload);
      setEditing(false);
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Saqlashda xatolik");
    } finally {
      setSaving(false);
    }
  }

  const listPath = person?.role === "parent" ? "/parents" : "/staff";
  const listLabel = person?.role === "parent" ? "Ota-onalar" : "Xodimlar";

  async function toggleActive() {
    if (!token || !person) return;
    setError(null);
    try {
      await updateUser(token, id, { is_active: !person.is_active });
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
      await deleteUser(token, id);
      router.push(listPath);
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

  if (user.role !== "tenant_admin") {
    return (
      <AppShell active="/staff" user={user}>
        <p className="text-sm text-[var(--color-muted)]">Bu bo&apos;lim faqat bog&apos;cha admin uchun mavjud.</p>
      </AppShell>
    );
  }

  return (
    <AppShell active={listPath} user={user}>
      <div className="mx-auto max-w-2xl">
        <button
          onClick={() => router.push(listPath)}
          className="mb-4 text-sm text-[var(--color-muted)] hover:text-black dark:hover:text-zinc-50"
        >
          {`← ${listLabel} ro'yxatiga qaytish`}
        </button>

        {error && (
          <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
            {error}
          </p>
        )}

        {person && !editing && (
          <>
            <section className="rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <h2 className="text-base font-medium text-black dark:text-white">
                    {person.first_name} {person.last_name}
                  </h2>
                  <StatusBadge active={person.is_active} />
                </div>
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
                    {person.is_active ? "Nofaol qilish" : "Faol qilish"}
                  </button>
                  <button
                    onClick={() => setConfirmDelete(true)}
                    disabled={deleting}
                    className="text-sm font-medium text-red-600 hover:text-red-700 disabled:opacity-60 dark:text-red-400 dark:hover:text-red-300"
                  >
                    {deleting ? "O'chirilmoqda..." : "O'chirish"}
                  </button>
                </div>
              </div>
              <dl className="mt-4 grid grid-cols-2 gap-y-3 text-sm">
                <dt className="text-[var(--color-muted)]">Rol</dt>
                <dd className="text-black dark:text-zinc-100">{ROLE_LABELS[person.role] ?? person.role}</dd>

                <dt className="text-[var(--color-muted)]">Tug&apos;ilgan sana</dt>
                <dd className="text-black dark:text-zinc-100">{person.birth_date ?? "—"}</dd>

                <dt className="text-[var(--color-muted)]">Email</dt>
                <dd className="text-black dark:text-zinc-100">{person.email ?? "—"}</dd>

                <dt className="text-[var(--color-muted)]">Telefon</dt>
                <dd className="text-black dark:text-zinc-100">{person.phone ?? "—"}</dd>

                <dt className="text-[var(--color-muted)]">Pasport seriya raqami</dt>
                <dd className="text-black dark:text-zinc-100">{person.passport_series ?? "—"}</dd>

                <dt className="text-[var(--color-muted)]">PINFL</dt>
                <dd className="text-black dark:text-zinc-100">{person.pinfl ?? "—"}</dd>

                {person.role === "teacher" && (
                  <>
                    <dt className="text-[var(--color-muted)]">Guruh</dt>
                    <dd className="text-black dark:text-zinc-100">{person.group_name ?? "—"}</dd>
                  </>
                )}
              </dl>
            </section>

            {person.role === "parent" && (
              <section className="mt-6 rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
                <h2 className="text-base font-medium text-black dark:text-white">Farzandlari</h2>
                <ul className="mt-3 flex flex-col gap-2">
                  {person.children.map((c) => (
                    <li key={c.id} className="text-sm text-black dark:text-zinc-100">
                      {c.first_name} {c.last_name}
                    </li>
                  ))}
                  {person.children.length === 0 && (
                    <li className="text-sm text-zinc-400">Bog&apos;langan farzand yo&apos;q</li>
                  )}
                </ul>
              </section>
            )}
          </>
        )}

        {person && editing && (
          <section className="rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
            <h2 className="text-base font-medium text-black dark:text-white">
              {ROLE_LABELS[person.role] ?? person.role} ma&apos;lumotlarini tahrirlash
            </h2>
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
              <PhoneInput required={person.role === "teacher"} value={phone} onChange={setPhone} />
              <input
                value={passport}
                onChange={(e) => setPassport(e.target.value.toUpperCase())}
                placeholder="Pasport seriya raqami (masalan AD1234567)"
                className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <input
                value={pinfl}
                onChange={(e) => setPinfl(e.target.value)}
                placeholder="PINFL (14 ta raqam)"
                maxLength={14}
                className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              {person.role === "teacher" && (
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
              )}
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
        title={`${person ? ROLE_LABELS[person.role] ?? person.role : "Foydalanuvchi"}ni o'chirish`}
        description="Bu amalni ortga qaytarib bo'lmaydi — foydalanuvchi va u bilan bog'liq yozuvlar butunlay o'chib ketadi. Rostan ham o'chirmoqchimisiz?"
        loading={deleting}
        onConfirm={handleDelete}
        onCancel={() => setConfirmDelete(false)}
      />
    </AppShell>
  );
}
