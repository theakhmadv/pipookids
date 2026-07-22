"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { Modal } from "@/components/Modal";
import { PhoneInput } from "@/components/PhoneInput";
import {
  ApiError,
  type ChildOut,
  type GroupOut,
  createChild,
  createGroup,
  createParent,
  getChild,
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
  const [childMiddleName, setChildMiddleName] = useState("");
  const [childBirthDate, setChildBirthDate] = useState("");
  const [childCertSeries, setChildCertSeries] = useState("");
  const [childCertNumber, setChildCertNumber] = useState("");
  const [childPinfl, setChildPinfl] = useState("");
  const [childGroupId, setChildGroupId] = useState("");

  const [linkChildId, setLinkChildId] = useState("");
  const [linkParentPinfl, setLinkParentPinfl] = useState("");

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

  const [showGroupModal, setShowGroupModal] = useState(false);
  const [showChildModal, setShowChildModal] = useState(false);
  const [showParentModal, setShowParentModal] = useState(false);
  const [showLinkModal, setShowLinkModal] = useState(false);

  const isAdmin = user?.role === "tenant_admin";

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      const [groupsData, childrenData] = await Promise.all([listGroups(token), listChildren(token)]);
      setGroups(groupsData);
      setChildren(childrenData);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token]);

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
      setShowGroupModal(false);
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
        birth_certificate_number: childCertSeries + childCertNumber,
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
      setShowChildModal(false);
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
      await linkParent(token, linkChildId, linkParentPinfl);
      setLinkParentPinfl("");
      setLinkChildId("");
      setShowLinkModal(false);
      setNotice("Ota-ona bolaga bog'landi");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Bog'lashda xatolik");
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
      setShowParentModal(false);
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
          <div className="mb-8 flex flex-wrap gap-3">
            <button
              onClick={() => setShowGroupModal(true)}
              className="rounded-lg bg-zinc-950 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200"
            >
              + Guruh qo&apos;shish
            </button>
            <button
              onClick={() => setShowChildModal(true)}
              className="rounded-lg bg-zinc-950 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200"
            >
              + Bola qo&apos;shish
            </button>
            <button
              onClick={() => setShowParentModal(true)}
              className="rounded-lg bg-zinc-950 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200"
            >
              + Ota-ona qo&apos;shish
            </button>
            <button
              onClick={() => setShowLinkModal(true)}
              className="rounded-lg border border-zinc-300 px-4 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              + Ota-onani bolaga bog&apos;lash
            </button>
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
                <th className="pb-2 font-medium">Guruh</th>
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
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">{groupName_(c.group_id)}</td>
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

      <Modal open={showGroupModal} onClose={() => setShowGroupModal(false)}>
        <h3 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Guruh qo&apos;shish</h3>
        <form onSubmit={handleCreateGroup} className="mt-4 flex flex-col gap-2">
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
          <div className="mt-2 flex gap-2">
            <button className="rounded-lg bg-zinc-950 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200">
              Qo&apos;shish
            </button>
            <button
              type="button"
              onClick={() => setShowGroupModal(false)}
              className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              Bekor
            </button>
          </div>
        </form>
      </Modal>

      <Modal open={showChildModal} onClose={() => setShowChildModal(false)}>
        <h3 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Bola qo&apos;shish</h3>
        <form onSubmit={handleCreateChild} className="mt-4 flex flex-col gap-2">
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
            required
            value={childMiddleName}
            onChange={(e) => setChildMiddleName(e.target.value)}
            placeholder="Otasining ismi"
            className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          />
          <input
            required
            type="date"
            value={childBirthDate}
            onChange={(e) => setChildBirthDate(e.target.value)}
            className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          />
          <div className="flex gap-2">
            <input
              required
              value={childCertSeries}
              onChange={(e) => setChildCertSeries(e.target.value.toUpperCase())}
              placeholder="Seriya (I-SR)"
              maxLength={6}
              className="w-28 rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
            />
            <input
              required
              value={childCertNumber}
              onChange={(e) => setChildCertNumber(e.target.value.replace(/\D/g, "").slice(0, 7))}
              placeholder="Raqami (1234567)"
              maxLength={7}
              pattern="\d{6,7}"
              className="flex-1 rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
            />
          </div>
          <input
            required
            value={childPinfl}
            onChange={(e) => setChildPinfl(e.target.value.replace(/\D/g, ""))}
            placeholder="PINFL (14 ta raqam)"
            maxLength={14}
            pattern="\d{14}"
            className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          />
          <select
            required
            value={childGroupId}
            onChange={(e) => setChildGroupId(e.target.value)}
            className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          >
            <option value="">Guruhni tanlang</option>
            {groups.map((g) => (
              <option key={g.id} value={g.id}>
                {g.name}
              </option>
            ))}
          </select>
          <div className="mt-2 flex gap-2">
            <button className="rounded-lg bg-zinc-950 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200">
              Qo&apos;shish
            </button>
            <button
              type="button"
              onClick={() => setShowChildModal(false)}
              className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              Bekor
            </button>
          </div>
        </form>
      </Modal>

      <Modal open={showParentModal} onClose={() => setShowParentModal(false)}>
        <h3 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Ota-ona qo&apos;shish</h3>
        <form onSubmit={handleCreateParent} className="mt-4 flex flex-col gap-2">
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
            required
            value={pMiddleName}
            onChange={(e) => setPMiddleName(e.target.value)}
            placeholder="Otasining ismi"
            className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          />
          <input
            required
            type="date"
            value={pBirthDate}
            onChange={(e) => setPBirthDate(e.target.value)}
            className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          />
          <PhoneInput required value={pPhone} onChange={setPPhone} />
          <div className="flex gap-2">
            <input
              required
              value={pPassportSeries}
              onChange={(e) => setPPassportSeries(e.target.value.toUpperCase().slice(0, 2))}
              placeholder="Seriya (AD)"
              maxLength={2}
              pattern="[A-Z]{2}"
              className="w-24 rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
            />
            <input
              required
              value={pPassportNumber}
              onChange={(e) => setPPassportNumber(e.target.value.replace(/\D/g, "").slice(0, 7))}
              placeholder="Raqami (1234567)"
              maxLength={7}
              pattern="\d{7}"
              className="flex-1 rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
            />
          </div>
          <input
            required
            value={pPinfl}
            onChange={(e) => setPPinfl(e.target.value.replace(/\D/g, ""))}
            placeholder="PINFL (14 ta raqam)"
            maxLength={14}
            pattern="\d{14}"
            className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          />
          <select
            required
            value={pChildId}
            onChange={(e) => handlePChildChange(e.target.value)}
            className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          >
            <option value="">Farzandni tanlang</option>
            {children.map((c) => (
              <option key={c.id} value={c.id}>
                {c.first_name} {c.last_name}
              </option>
            ))}
          </select>
          {pChildId && (
            <select
              required
              value={pRelation}
              onChange={(e) => setPRelation(e.target.value as "father" | "mother")}
              className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
            >
              <option value="">Otasimi, onasimi?</option>
              {!pChildHasFather && <option value="father">Otasi</option>}
              <option value="mother">Onasi</option>
            </select>
          )}
          {pChildHasFather && (
            <p className="text-xs text-zinc-500 dark:text-zinc-400">
              Bu farzandga otasi allaqachon qo&apos;shilgan, shuning uchun faqat onasini qo&apos;sha olasiz.
            </p>
          )}
          <div className="mt-2 flex gap-2">
            <button className="rounded-lg bg-zinc-950 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200">
              Yaratish
            </button>
            <button
              type="button"
              onClick={() => setShowParentModal(false)}
              className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              Bekor
            </button>
          </div>
        </form>
      </Modal>

      <Modal open={showLinkModal} onClose={() => setShowLinkModal(false)}>
        <h3 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Ota-onani bolaga bog&apos;lash</h3>
        <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
          Agar ota-ona hisobi allaqachon mavjud bo&apos;lsa, uni yana bir farzandga shu yerdan bog&apos;lashingiz
          mumkin.
        </p>
        <form onSubmit={handleLinkParent} className="mt-4 flex flex-col gap-2">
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
            required
            value={linkParentPinfl}
            onChange={(e) => setLinkParentPinfl(e.target.value.replace(/\D/g, "").slice(0, 14))}
            placeholder="Ota-onaning PINFL (14 ta raqam)"
            maxLength={14}
            pattern="\d{14}"
            className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          />
          <div className="mt-2 flex gap-2">
            <button className="rounded-lg bg-zinc-950 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200">
              Bog&apos;lash
            </button>
            <button
              type="button"
              onClick={() => setShowLinkModal(false)}
              className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              Bekor
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
