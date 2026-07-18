"use client";

import { useCallback, useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import {
  ApiError,
  type ChildOut,
  type GroupOut,
  type UserOut,
  createParent,
  createTeacher,
  listChildren,
  listGroups,
  listUsers,
} from "@/lib/api";
import { ROLE_LABELS } from "@/lib/roles";
import { useCurrentUser } from "@/lib/useCurrentUser";

export default function StaffPage() {
  const { user, token, loading } = useCurrentUser();
  const [users, setUsers] = useState<UserOut[]>([]);
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [children, setChildren] = useState<ChildOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [tFirstName, setTFirstName] = useState("");
  const [tLastName, setTLastName] = useState("");
  const [tBirthDate, setTBirthDate] = useState("");
  const [tPassport, setTPassport] = useState("");
  const [tPinfl, setTPinfl] = useState("");
  const [tPhone, setTPhone] = useState("");
  const [tGroupId, setTGroupId] = useState("");

  const [pFirstName, setPFirstName] = useState("");
  const [pLastName, setPLastName] = useState("");
  const [pBirthDate, setPBirthDate] = useState("");
  const [pPhone, setPPhone] = useState("");
  const [pPassport, setPPassport] = useState("");
  const [pPinfl, setPPinfl] = useState("");
  const [pChildId, setPChildId] = useState("");

  function groupName(groupId: string | null) {
    return groups.find((g) => g.id === groupId)?.name ?? "—";
  }

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      const [usersData, groupsData, childrenData] = await Promise.all([
        listUsers(token),
        listGroups(token),
        listChildren(token),
      ]);
      setUsers(usersData);
      setGroups(groupsData);
      setChildren(childrenData);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token]);

  useEffect(() => {
    reload();
  }, [reload]);

  async function handleCreateTeacher(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    try {
      await createTeacher(token, {
        first_name: tFirstName,
        last_name: tLastName,
        birth_date: tBirthDate || undefined,
        passport_series: tPassport || undefined,
        pinfl: tPinfl || undefined,
        phone: tPhone,
        group_id: tGroupId || undefined,
      });
      setTFirstName("");
      setTLastName("");
      setTBirthDate("");
      setTPassport("");
      setTPinfl("");
      setTPhone("");
      setTGroupId("");
      setNotice("Tarbiyachi yaratildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Tarbiyachi yaratishda xatolik");
    }
  }

  async function handleCreateParent(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    try {
      await createParent(token, {
        first_name: pFirstName,
        last_name: pLastName,
        birth_date: pBirthDate || undefined,
        phone: pPhone,
        passport_series: pPassport || undefined,
        pinfl: pPinfl || undefined,
        child_id: pChildId || undefined,
      });
      setPFirstName("");
      setPLastName("");
      setPBirthDate("");
      setPPhone("");
      setPPassport("");
      setPPinfl("");
      setPChildId("");
      setNotice("Ota-ona yaratildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ota-ona yaratishda xatolik");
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

      <main className="mx-auto max-w-3xl px-6 py-10">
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

        <div className="mb-8 grid gap-6 sm:grid-cols-2">
          <section className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
            <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Tarbiyachi qo&apos;shish</h2>
            <form onSubmit={handleCreateTeacher} className="mt-3 flex flex-col gap-2">
              <input
                required
                value={tFirstName}
                onChange={(e) => setTFirstName(e.target.value)}
                placeholder="Ismi"
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <input
                required
                value={tLastName}
                onChange={(e) => setTLastName(e.target.value)}
                placeholder="Familyasi"
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <input
                type="date"
                value={tBirthDate}
                onChange={(e) => setTBirthDate(e.target.value)}
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <input
                type="tel"
                required
                value={tPhone}
                onChange={(e) => setTPhone(e.target.value)}
                placeholder="Telefon raqami"
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <input
                value={tPassport}
                onChange={(e) => setTPassport(e.target.value)}
                placeholder="Pasport seriya raqami"
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <input
                value={tPinfl}
                onChange={(e) => setTPinfl(e.target.value)}
                placeholder="PINFL (14 ta raqam)"
                maxLength={14}
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <select
                value={tGroupId}
                onChange={(e) => setTGroupId(e.target.value)}
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              >
                <option value="">Guruh tayinlanmagan</option>
                {groups.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.name}
                  </option>
                ))}
              </select>
              <button className="mt-1 rounded-lg bg-zinc-950 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200">
                Yaratish
              </button>
            </form>
          </section>

          <section className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
            <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Ota-ona qo&apos;shish</h2>
            <form onSubmit={handleCreateParent} className="mt-3 flex flex-col gap-2">
              <input
                required
                value={pFirstName}
                onChange={(e) => setPFirstName(e.target.value)}
                placeholder="Ismi"
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <input
                required
                value={pLastName}
                onChange={(e) => setPLastName(e.target.value)}
                placeholder="Familyasi"
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <input
                type="date"
                value={pBirthDate}
                onChange={(e) => setPBirthDate(e.target.value)}
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <input
                type="tel"
                required
                value={pPhone}
                onChange={(e) => setPPhone(e.target.value)}
                placeholder="Telefon raqami"
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <input
                value={pPassport}
                onChange={(e) => setPPassport(e.target.value)}
                placeholder="Pasport seriya raqami"
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <input
                value={pPinfl}
                onChange={(e) => setPPinfl(e.target.value)}
                placeholder="PINFL (14 ta raqam)"
                maxLength={14}
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <select
                value={pChildId}
                onChange={(e) => setPChildId(e.target.value)}
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              >
                <option value="">Farzand tanlanmagan</option>
                {children.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.first_name} {c.last_name}
                  </option>
                ))}
              </select>
              <button className="mt-1 rounded-lg bg-zinc-950 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200">
                Yaratish
              </button>
            </form>
          </section>
        </div>

        <section className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Ro&apos;yxatdan o&apos;tganlar</h2>
          <table className="mt-3 w-full text-left text-sm">
            <thead>
              <tr className="text-zinc-500 dark:text-zinc-400">
                <th className="pb-2 font-medium">Ism familya</th>
                <th className="pb-2 font-medium">Rol</th>
                <th className="pb-2 font-medium">Telefon / email</th>
                <th className="pb-2 font-medium">Guruh</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id} className="border-t border-zinc-100 dark:border-zinc-900">
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">
                    {u.first_name || u.last_name ? `${u.first_name ?? ""} ${u.last_name ?? ""}`.trim() : "—"}
                  </td>
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">{ROLE_LABELS[u.role] ?? u.role}</td>
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">{u.phone ?? u.email ?? "—"}</td>
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">
                    {u.role === "teacher" ? groupName(groups.find((g) => g.teacher_id === u.id)?.id ?? null) : "—"}
                  </td>
                </tr>
              ))}
              {users.length === 0 && (
                <tr>
                  <td colSpan={4} className="py-4 text-center text-zinc-400">
                    Hozircha xodim/ota-ona yo&apos;q
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </section>
      </main>
    </div>
  );
}
