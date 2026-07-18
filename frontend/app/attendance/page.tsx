"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import {
  ApiError,
  type AttendanceOut,
  type ChildOut,
  type GroupOut,
  listAttendance,
  listChildren,
  listGroups,
  markAttendance,
} from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

const WEEKDAY_LABELS = ["Yak", "Dush", "Sesh", "Chor", "Pay", "Jum", "Shan"];
const MONTH_LABELS = [
  "Yanvar",
  "Fevral",
  "Mart",
  "Aprel",
  "May",
  "Iyun",
  "Iyul",
  "Avgust",
  "Sentabr",
  "Oktabr",
  "Noyabr",
  "Dekabr",
];

const STATUS_LABELS: Record<string, string> = {
  present: "Keldi",
  absent: "Kelmadi",
  late: "Kech qoldi",
  excused: "Sababli",
};

interface EditTarget {
  childId: string;
  childName: string;
  date: string;
  present: boolean;
}

function toISODate(d: Date): string {
  const year = d.getFullYear();
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function getMonthStart(d: Date): Date {
  return new Date(d.getFullYear(), d.getMonth(), 1);
}

function getDaysInMonth(d: Date): number {
  return new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate();
}

export default function AttendancePage() {
  const { user, token, loading } = useCurrentUser();
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [children, setChildren] = useState<ChildOut[]>([]);
  const [records, setRecords] = useState<AttendanceOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [monthStart, setMonthStart] = useState(() => getMonthStart(new Date()));
  const [groupId, setGroupId] = useState("");
  const [editTarget, setEditTarget] = useState<EditTarget | null>(null);
  const [editStatus, setEditStatus] = useState("present");
  const [editComment, setEditComment] = useState("");
  const [editError, setEditError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const isAdmin = user?.role === "tenant_admin";
  const isTeacher = user?.role === "teacher";
  const canMark = isAdmin || isTeacher;

  const monthDates = useMemo(() => {
    const days = getDaysInMonth(monthStart);
    return Array.from({ length: days }, (_, i) => new Date(monthStart.getFullYear(), monthStart.getMonth(), i + 1));
  }, [monthStart]);

  useEffect(() => {
    if (isTeacher && user && groups.length > 0 && !groupId) {
      const own = groups.find((g) => g.teacher_id === user.id);
      if (own) setGroupId(own.id);
    }
  }, [isTeacher, user, groups, groupId]);

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      const dateFrom = canMark ? toISODate(monthDates[0]) : undefined;
      const dateTo = canMark ? toISODate(monthDates[monthDates.length - 1]) : undefined;
      const [groupsData, childrenData, attendanceData] = await Promise.all([
        canMark ? listGroups(token) : Promise.resolve<GroupOut[]>([]),
        listChildren(token, canMark ? groupId || undefined : undefined),
        listAttendance(token, { dateFrom, dateTo }),
      ]);
      setGroups(groupsData);
      setChildren(childrenData);
      setRecords(attendanceData);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, canMark, groupId, monthDates]);

  useEffect(() => {
    reload();
  }, [reload]);

  const statusMap = useMemo(() => {
    const map = new Map<string, string>();
    for (const r of records) {
      map.set(`${r.child_id}_${r.date}`, r.status);
    }
    return map;
  }, [records]);

  async function toggleAttendance(childId: string, date: string, currentlyPresent: boolean) {
    if (!token) return;
    setError(null);
    try {
      await markAttendance(token, { child_id: childId, date, status: currentlyPresent ? "absent" : "present" });
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Davomat belgilashda xatolik");
    }
  }

  function openEdit(target: EditTarget) {
    setEditTarget(target);
    setEditStatus(target.present ? "present" : "absent");
    setEditComment("");
    setEditError(null);
  }

  async function handleSaveEdit() {
    if (!token || !editTarget) return;
    if (!editComment.trim()) {
      setEditError("Izoh kiritish shart");
      return;
    }
    setSaving(true);
    setEditError(null);
    try {
      await markAttendance(token, {
        child_id: editTarget.childId,
        date: editTarget.date,
        status: editStatus,
        comment: editComment.trim(),
      });
      setEditTarget(null);
      await reload();
    } catch (err) {
      setEditError(err instanceof ApiError ? err.message : "Saqlashda xatolik");
    } finally {
      setSaving(false);
    }
  }

  function shiftMonth(delta: number) {
    setMonthStart((prev) => new Date(prev.getFullYear(), prev.getMonth() + delta, 1));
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
      <AppHeader active="/attendance" role={user.role} />

      <main className="mx-auto max-w-5xl px-6 py-10">
        {error && (
          <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
            {error}
          </p>
        )}

        {canMark ? (
          <section className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">
                Davomat jadvali — {MONTH_LABELS[monthStart.getMonth()]} {monthStart.getFullYear()}
              </h2>
              <div className="flex items-center gap-2">
                {isAdmin && (
                  <select
                    value={groupId}
                    onChange={(e) => setGroupId(e.target.value)}
                    className="rounded-lg border border-zinc-300 px-2 py-1 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                  >
                    <option value="">Barcha guruhlar</option>
                    {groups.map((g) => (
                      <option key={g.id} value={g.id}>
                        {g.name}
                      </option>
                    ))}
                  </select>
                )}
                <button
                  onClick={() => shiftMonth(-1)}
                  className="rounded-lg border border-zinc-300 px-2 py-1 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
                >
                  ← Oldingi oy
                </button>
                <button
                  onClick={() => shiftMonth(1)}
                  className="rounded-lg border border-zinc-300 px-2 py-1 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
                >
                  Keyingi oy →
                </button>
              </div>
            </div>

            {isAdmin && (
              <p className="mt-2 text-xs text-zinc-500 dark:text-zinc-400">
                Admin sifatida davomatni to&apos;g&apos;ridan-to&apos;g&apos;ri belgilay olmaysiz — katakni bosing,
                izoh yozib tasdiqlang.
              </p>
            )}

            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="text-zinc-500 dark:text-zinc-400">
                    <th className="sticky left-0 bg-white pb-2 pr-3 font-medium dark:bg-zinc-950">F.I.Sh.</th>
                    {monthDates.map((d, i) => (
                      <th key={i} className="px-1.5 pb-2 text-center font-medium">
                        <div className="text-xs">{WEEKDAY_LABELS[d.getDay()]}</div>
                        <div className="text-xs text-zinc-400">{d.getDate()}</div>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {children.map((c) => (
                    <tr key={c.id} className="border-t border-zinc-100 dark:border-zinc-900">
                      <td className="sticky left-0 whitespace-nowrap bg-white py-2 pr-3 text-zinc-900 dark:bg-zinc-950 dark:text-zinc-100">
                        {c.first_name} {c.last_name}
                      </td>
                      {monthDates.map((d, i) => {
                        const iso = toISODate(d);
                        const status = statusMap.get(`${c.id}_${iso}`);
                        const present = status === "present" || status === "late" || status === "excused";
                        return (
                          <td key={i} className="px-1.5 py-2 text-center">
                            <input
                              type="checkbox"
                              checked={present}
                              readOnly
                              onClick={(e) => {
                                e.preventDefault();
                                if (isAdmin) {
                                  openEdit({
                                    childId: c.id,
                                    childName: `${c.first_name} ${c.last_name}`,
                                    date: iso,
                                    present,
                                  });
                                } else {
                                  toggleAttendance(c.id, iso, present);
                                }
                              }}
                              className="h-4 w-4 accent-zinc-950 dark:accent-zinc-50"
                            />
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                  {children.length === 0 && (
                    <tr>
                      <td colSpan={monthDates.length + 1} className="py-4 text-center text-zinc-400">
                        Hozircha bolalar yo&apos;q
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        ) : (
          <section className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
            <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Farzandim davomati</h2>
            <table className="mt-3 w-full text-left text-sm">
              <thead>
                <tr className="text-zinc-500 dark:text-zinc-400">
                  <th className="pb-2 font-medium">Sana</th>
                  <th className="pb-2 font-medium">Holat</th>
                </tr>
              </thead>
              <tbody>
                {records
                  .slice()
                  .sort((a, b) => (a.date < b.date ? 1 : -1))
                  .map((r) => (
                    <tr key={r.id} className="border-t border-zinc-100 dark:border-zinc-900">
                      <td className="py-2 text-zinc-900 dark:text-zinc-100">{r.date}</td>
                      <td className="py-2 text-zinc-900 dark:text-zinc-100">
                        {STATUS_LABELS[r.status] ?? r.status}
                      </td>
                    </tr>
                  ))}
                {records.length === 0 && (
                  <tr>
                    <td colSpan={2} className="py-4 text-center text-zinc-400">
                      Hozircha davomat yozuvlari yo&apos;q
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </section>
        )}
      </main>

      {editTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4">
          <div className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-lg dark:bg-zinc-950">
            <h3 className="text-base font-medium text-zinc-950 dark:text-zinc-50">Davomatni o&apos;zgartirish</h3>
            <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
              {editTarget.childName} · {editTarget.date}
            </p>

            <div className="mt-4 flex flex-col gap-3">
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setEditStatus("present")}
                  className={`flex-1 rounded-lg border px-3 py-1.5 text-sm ${
                    editStatus === "present"
                      ? "border-zinc-950 bg-zinc-950 text-white dark:border-zinc-50 dark:bg-zinc-50 dark:text-zinc-950"
                      : "border-zinc-300 text-zinc-700 dark:border-zinc-700 dark:text-zinc-300"
                  }`}
                >
                  Keldi
                </button>
                <button
                  type="button"
                  onClick={() => setEditStatus("absent")}
                  className={`flex-1 rounded-lg border px-3 py-1.5 text-sm ${
                    editStatus === "absent"
                      ? "border-zinc-950 bg-zinc-950 text-white dark:border-zinc-50 dark:bg-zinc-50 dark:text-zinc-950"
                      : "border-zinc-300 text-zinc-700 dark:border-zinc-700 dark:text-zinc-300"
                  }`}
                >
                  Kelmadi
                </button>
              </div>

              <textarea
                required
                value={editComment}
                onChange={(e) => setEditComment(e.target.value)}
                placeholder="Izoh (nima uchun o'zgartirilyapti)"
                rows={3}
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />

              {editError && <p className="text-sm text-red-600 dark:text-red-400">{editError}</p>}

              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setEditTarget(null)}
                  className="flex-1 rounded-lg border border-zinc-300 px-3 py-1.5 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
                >
                  Bekor qilish
                </button>
                <button
                  type="button"
                  disabled={saving}
                  onClick={handleSaveEdit}
                  className="flex-1 rounded-lg bg-zinc-950 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 disabled:opacity-50 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200"
                >
                  {saving ? "Saqlanmoqda..." : "Saqlash"}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
