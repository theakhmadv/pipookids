"use client";

import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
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
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [birthDate, setBirthDate] = useState("");
  const [email, setEmail] = useState("");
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
    setEmail(person.email ?? "");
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
        payload.email = email || null;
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

  async function handleDelete() {
    if (!token) return;
    if (!window.confirm("Foydalanuvchini o'chirishni tasdiqlaysizmi? Bu amalni orqaga qaytarib bo'lmaydi.")) return;
    setError(null);
    setDeleting(true);
    try {
      await deleteUser(token, id);
      router.push("/staff");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "O'chirishda xatolik");
      setDeleting(false);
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

  if (user.role !== "tenant_admin") {
    return (
      <div className="min-h-screen bg-zinc-50 dark:bg-black">
        <AppHeader active="/staff" role={user.role} />
        <main className="mx-auto max-w-2xl px-6 py-10">
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            Bu bo&apos;lim faqat bog&apos;cha admin uchun mavjud.
          </p>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-black">
      <AppHeader active="/staff" role={user.role} />

      <main className="mx-auto max-w-2xl px-6 py-10">
        <button
          onClick={() => router.push("/staff")}
          className="mb-4 text-sm text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-50"
        >
          ← Xodimlar ro&apos;yxatiga qaytish
        </button>

        {error && (
          <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
            {error}
          </p>
        )}

        {person && !editing && (
          <>
            <section className="rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-medium text-zinc-950 dark:text-zinc-50">
                  {person.first_name} {person.last_name}
                </h2>
                <div className="flex gap-3">
                  <button
                    onClick={startEdit}
                    className="text-sm font-medium text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-50"
                  >
                    Tahrirlash
                  </button>
                  <button
                    onClick={handleDelete}
                    disabled={deleting}
                    className="text-sm font-medium text-red-600 hover:text-red-700 disabled:opacity-60 dark:text-red-400 dark:hover:text-red-300"
                  >
                    {deleting ? "O'chirilmoqda..." : "O'chirish"}
                  </button>
                </div>
              </div>
              <dl className="mt-4 grid grid-cols-2 gap-y-3 text-sm">
                <dt className="text-zinc-500 dark:text-zinc-400">Rol</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">{ROLE_LABELS[person.role] ?? person.role}</dd>

                <dt className="text-zinc-500 dark:text-zinc-400">Tug&apos;ilgan sana</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">{person.birth_date ?? "—"}</dd>

                <dt className="text-zinc-500 dark:text-zinc-400">Email</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">{person.email ?? "—"}</dd>

                <dt className="text-zinc-500 dark:text-zinc-400">Telefon</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">{person.phone ?? "—"}</dd>

                <dt className="text-zinc-500 dark:text-zinc-400">Pasport seriya raqami</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">{person.passport_series ?? "—"}</dd>

                <dt className="text-zinc-500 dark:text-zinc-400">PINFL</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">{person.pinfl ?? "—"}</dd>

                {person.role === "teacher" && (
                  <>
                    <dt className="text-zinc-500 dark:text-zinc-400">Guruh</dt>
                    <dd className="text-zinc-900 dark:text-zinc-100">{person.group_name ?? "—"}</dd>
                  </>
                )}
              </dl>
            </section>

            {person.role === "parent" && (
              <section className="mt-6 rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
                <h2 className="text-base font-medium text-zinc-950 dark:text-zinc-50">Farzandlari</h2>
                <ul className="mt-3 flex flex-col gap-2">
                  {person.children.map((c) => (
                    <li key={c.id} className="text-sm text-zinc-900 dark:text-zinc-100">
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
          <section className="rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
            <h2 className="text-base font-medium text-zinc-950 dark:text-zinc-50">
              {ROLE_LABELS[person.role] ?? person.role} ma&apos;lumotlarini tahrirlash
            </h2>
            <form onSubmit={handleSave} className="mt-4 flex flex-col gap-2">
              <input
                required
                value={firstName}
                onChange={(e) => setFirstName(e.target.value)}
                placeholder="Ismi"
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <input
                required
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
                placeholder="Familyasi"
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <input
                type="date"
                value={birthDate}
                onChange={(e) => setBirthDate(e.target.value)}
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              {person.role === "teacher" && (
                <input
                  required
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Email"
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                />
              )}
              <input
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="Telefon raqami"
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <input
                value={passport}
                onChange={(e) => setPassport(e.target.value)}
                placeholder="Pasport seriya raqami"
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <input
                value={pinfl}
                onChange={(e) => setPinfl(e.target.value)}
                placeholder="PINFL (14 ta raqam)"
                maxLength={14}
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              {person.role === "teacher" && (
                <select
                  value={groupId}
                  onChange={(e) => setGroupId(e.target.value)}
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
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
                  className="rounded-lg bg-zinc-950 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 disabled:opacity-60 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200"
                >
                  {saving ? "Saqlanmoqda..." : "Saqlash"}
                </button>
                <button
                  type="button"
                  onClick={() => setEditing(false)}
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
                >
                  Bekor qilish
                </button>
              </div>
            </form>
          </section>
        )}
      </main>
    </div>
  );
}
