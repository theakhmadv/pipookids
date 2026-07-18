"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import {
  ApiError,
  type ChildOut,
  type GroupOut,
  createChild,
  createGroup,
  createParent,
  linkParent,
  listChildren,
  listGroups,
} from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

export default function ChildrenPage() {
  const router = useRouter();
  const { user, token, loading } = useCurrentUser();
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [children, setChildren] = useState<ChildOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [groupName, setGroupName] = useState("");
  const [groupAgeRange, setGroupAgeRange] = useState("");

  const [childFirstName, setChildFirstName] = useState("");
  const [childLastName, setChildLastName] = useState("");
  const [childBirthDate, setChildBirthDate] = useState("");
  const [childCertificate, setChildCertificate] = useState("");
  const [childPinfl, setChildPinfl] = useState("");
  const [childGroupId, setChildGroupId] = useState("");

  const [linkChildId, setLinkChildId] = useState("");
  const [linkParentPhone, setLinkParentPhone] = useState("");

  const [pFirstName, setPFirstName] = useState("");
  const [pLastName, setPLastName] = useState("");
  const [pBirthDate, setPBirthDate] = useState("");
  const [pPhone, setPPhone] = useState("");
  const [pPassport, setPPassport] = useState("");
  const [pPinfl, setPPinfl] = useState("");
  const [pChildId, setPChildId] = useState("");

  const isAdmin = user?.role === "tenant_admin";

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      const [groupsData, childrenData] = await Promise.all([
        isAdmin ? listGroups(token) : Promise.resolve<GroupOut[]>([]),
        listChildren(token),
      ]);
      setGroups(groupsData);
      setChildren(childrenData);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, isAdmin]);

  useEffect(() => {
    reload();
  }, [reload]);

  function groupName_(groupId: string | null) {
    return groups.find((g) => g.id === groupId)?.name ?? "—";
  }

  async function handleCreateGroup(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    try {
      await createGroup(token, groupName, groupAgeRange || undefined);
      setGroupName("");
      setGroupAgeRange("");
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
        birth_date: childBirthDate || undefined,
        birth_certificate_number: childCertificate || undefined,
        pinfl: childPinfl || undefined,
        group_id: childGroupId || undefined,
      });
      setChildFirstName("");
      setChildLastName("");
      setChildBirthDate("");
      setChildCertificate("");
      setChildPinfl("");
      setChildGroupId("");
      setNotice("Bola qo'shildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Bola qo'shishda xatolik");
    }
  }

  async function handleLinkParent(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    try {
      await linkParent(token, linkChildId, linkParentPhone);
      setLinkParentPhone("");
      setNotice("Ota-ona bolaga bog'landi");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Bog'lashda xatolik");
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

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-black">
      <AppHeader active="/children" role={user.role} />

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

        {isAdmin && (
          <div className="mb-8 grid gap-6 sm:grid-cols-2">
            <section className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
              <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Guruh qo&apos;shish</h2>
              <form onSubmit={handleCreateGroup} className="mt-3 flex flex-col gap-2">
                <input
                  required
                  value={groupName}
                  onChange={(e) => setGroupName(e.target.value)}
                  placeholder="Guruh nomi"
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                />
                <input
                  value={groupAgeRange}
                  onChange={(e) => setGroupAgeRange(e.target.value)}
                  placeholder="Yosh oralig'i (masalan 3-4)"
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                />
                <button className="mt-1 rounded-lg bg-zinc-950 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200">
                  Qo&apos;shish
                </button>
              </form>
            </section>

            <section className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
              <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Bola qo&apos;shish</h2>
              <form onSubmit={handleCreateChild} className="mt-3 flex flex-col gap-2">
                <input
                  required
                  value={childFirstName}
                  onChange={(e) => setChildFirstName(e.target.value)}
                  placeholder="Ismi"
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                />
                <input
                  required
                  value={childLastName}
                  onChange={(e) => setChildLastName(e.target.value)}
                  placeholder="Familyasi"
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                />
                <input
                  type="date"
                  value={childBirthDate}
                  onChange={(e) => setChildBirthDate(e.target.value)}
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                />
                <input
                  value={childCertificate}
                  onChange={(e) => setChildCertificate(e.target.value)}
                  placeholder="Tug'ilganlik guvohnomasi raqami"
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                />
                <input
                  value={childPinfl}
                  onChange={(e) => setChildPinfl(e.target.value)}
                  placeholder="PINFL (14 ta raqam)"
                  maxLength={14}
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                />
                <select
                  value={childGroupId}
                  onChange={(e) => setChildGroupId(e.target.value)}
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                >
                  <option value="">Guruhsiz</option>
                  {groups.map((g) => (
                    <option key={g.id} value={g.id}>
                      {g.name}
                    </option>
                  ))}
                </select>
                <button className="mt-1 rounded-lg bg-zinc-950 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200">
                  Qo&apos;shish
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

            <section className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
              <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Ota-onani bolaga bog&apos;lash</h2>
              <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
                Agar ota-ona hisobi allaqachon mavjud bo&apos;lsa, uni yana bir farzandga shu yerdan bog&apos;lashingiz mumkin.
              </p>
              <form onSubmit={handleLinkParent} className="mt-3 flex flex-col gap-2">
                <select
                  required
                  value={linkChildId}
                  onChange={(e) => setLinkChildId(e.target.value)}
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                >
                  <option value="">Bolani tanlang</option>
                  {children.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.first_name} {c.last_name}
                    </option>
                  ))}
                </select>
                <input
                  type="tel"
                  required
                  value={linkParentPhone}
                  onChange={(e) => setLinkParentPhone(e.target.value)}
                  placeholder="Ota-ona telefon raqami"
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                />
                <button className="mt-1 rounded-lg bg-zinc-950 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200">
                  Bog&apos;lash
                </button>
              </form>
            </section>
          </div>
        )}

        <section className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">
            {user.role === "parent" ? "Farzandlarim" : "Bolalar ro'yxati"}
          </h2>
          <table className="mt-3 w-full text-left text-sm">
            <thead>
              <tr className="text-zinc-500 dark:text-zinc-400">
                <th className="pb-2 font-medium">F.I.Sh.</th>
                <th className="pb-2 font-medium">Tug&apos;ilgan sana</th>
                {isAdmin && <th className="pb-2 font-medium">Guruh</th>}
              </tr>
            </thead>
            <tbody>
              {children.map((c) => (
                <tr
                  key={c.id}
                  onClick={() => router.push(`/children/${c.id}`)}
                  className="cursor-pointer border-t border-zinc-100 hover:bg-zinc-50 dark:border-zinc-900 dark:hover:bg-zinc-900"
                >
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">
                    {c.first_name} {c.last_name}
                  </td>
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">{c.birth_date ?? "—"}</td>
                  {isAdmin && <td className="py-2 text-zinc-900 dark:text-zinc-100">{groupName_(c.group_id)}</td>}
                </tr>
              ))}
              {children.length === 0 && (
                <tr>
                  <td colSpan={3} className="py-4 text-center text-zinc-400">
                    Hozircha bolalar yo&apos;q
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
