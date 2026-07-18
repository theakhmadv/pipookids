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

const DAY_LABELS = ["Dush", "Sesh", "Chor", "Pay", "Jum", "Shan", "Yak"];

const STATUS_LABELS: Record<string, string> = {
  present: "Keldi",
  absent: "Kelmadi",
  late: "Kech qoldi",
  excused: "Sababli",
};

function toISODate(d: Date): string {
  return d.toISOString().slice(0, 10);
}

function getMonday(d: Date): Date {
  const date = new Date(d);
  const day = date.getDay();
  const diff = (day === 0 ? -6 : 1) - day;
  date.setDate(date.getDate() + diff);
  date.setHours(0, 0, 0, 0);
  return date;
}

export default function AttendancePage() {
  const { user, token, loading } = useCurrentUser();
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [children, setChildren] = useState<ChildOut[]>([]);
  const [records, setRecords] = useState<AttendanceOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [weekStart, setWeekStart] = useState(() => getMonday(new Date()));
  const [groupId, setGroupId] = useState("");

  const isAdmin = user?.role === "tenant_admin";
  const isTeacher = user?.role === "teacher";
  const canMark = isAdmin || isTeacher;

  const weekDates = useMemo(() => {
    return Array.from({ length: 7 }, (_, i) => {
      const d = new Date(weekStart);
      d.setDate(d.getDate() + i);
      return d;
    });
  }, [weekStart]);

  useEffect(() => {
    if (isTeacher && user && groups.length > 0 && !groupId) {
      const own = groups.find((g) => g.teacher_id === user.id);
      if (own) setGroupId(own.id);
    }
  }, [isTeacher, user, groups, groupId]);

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      const dateFrom = canMark ? toISODate(weekDates[0]) : undefined;
      const dateTo = canMark ? toISODate(weekDates[6]) : undefined;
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
  }, [token, canMark, groupId, weekDates]);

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

  function shiftWeek(days: number) {
    setWeekStart((prev) => {
      const next = new Date(prev);
      next.setDate(next.getDate() + days);
      return next;
    });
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

      <main className="mx-auto max-w-4xl px-6 py-10">
        {error && (
          <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
            {error}
          </p>
        )}

        {canMark ? (
          <section className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Davomat jadvali</h2>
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
                  onClick={() => shiftWeek(-7)}
                  className="rounded-lg border border-zinc-300 px-2 py-1 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
                >
                  ← Oldingi
                </button>
                <button
                  onClick={() => shiftWeek(7)}
                  className="rounded-lg border border-zinc-300 px-2 py-1 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
                >
                  Keyingi →
                </button>
              </div>
            </div>

            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="text-zinc-500 dark:text-zinc-400">
                    <th className="pb-2 pr-3 font-medium">F.I.Sh.</th>
                    {weekDates.map((d, i) => (
                      <th key={i} className="px-2 pb-2 text-center font-medium">
                        <div>{DAY_LABELS[i]}</div>
                        <div className="text-xs text-zinc-400">{d.getDate()}</div>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {children.map((c) => (
                    <tr key={c.id} className="border-t border-zinc-100 dark:border-zinc-900">
                      <td className="whitespace-nowrap py-2 pr-3 text-zinc-900 dark:text-zinc-100">
                        {c.first_name} {c.last_name}
                      </td>
                      {weekDates.map((d, i) => {
                        const iso = toISODate(d);
                        const status = statusMap.get(`${c.id}_${iso}`);
                        const present = status === "present" || status === "late" || status === "excused";
                        return (
                          <td key={i} className="px-2 py-2 text-center">
                            <input
                              type="checkbox"
                              checked={present}
                              onChange={() => toggleAttendance(c.id, iso, present)}
                              className="h-4 w-4 accent-zinc-950 dark:accent-zinc-50"
                            />
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                  {children.length === 0 && (
                    <tr>
                      <td colSpan={8} className="py-4 text-center text-zinc-400">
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
    </div>
  );
}
