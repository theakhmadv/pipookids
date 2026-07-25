"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { AppShell } from "@/components/AppShell";
import {
  ApiError,
  type AttendanceOut,
  type AttendanceReportOut,
  type ChildOut,
  type GroupOut,
  getAttendanceReport,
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

function getDaysInMonth(d: Date): number {
  return new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate();
}

function currentPeriod(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

export default function AttendancePage() {
  const { user, token, loading } = useCurrentUser();
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [children, setChildren] = useState<ChildOut[]>([]);
  const [records, setRecords] = useState<AttendanceOut[]>([]);
  const [attendanceReport, setAttendanceReport] = useState<AttendanceReportOut | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [period, setPeriod] = useState(() => currentPeriod());
  const [groupId, setGroupId] = useState("");
  const [editTarget, setEditTarget] = useState<EditTarget | null>(null);
  const [editStatus, setEditStatus] = useState("present");
  const [editComment, setEditComment] = useState("");
  const [editError, setEditError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const isAdmin = user?.role === "tenant_admin";
  const isTeacher = user?.role === "teacher";
  const todayIso = useMemo(() => toISODate(new Date()), []);

  const monthStart = useMemo(() => {
    const [y, m] = period.split("-").map(Number);
    return new Date(y, m - 1, 1);
  }, [period]);

  const viewDates = useMemo(() => {
    const days = getDaysInMonth(monthStart);
    return Array.from({ length: days }, (_, i) => new Date(monthStart.getFullYear(), monthStart.getMonth(), i + 1));
  }, [monthStart]);

  useEffect(() => {
    if (isTeacher && user && groups.length > 0 && !groupId) {
      const own = groups.find((g) => g.teacher_id === user.id);
      if (own) setGroupId(own.id);
    }
  }, [isTeacher, user, groups, groupId]);

  function shiftMonth(delta: number) {
    setPeriod((prev) => {
      const [y, m] = prev.split("-").map(Number);
      const d = new Date(y, m - 1 + delta, 1);
      return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
    });
  }

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      const dateFrom = toISODate(viewDates[0]);
      const dateTo = toISODate(viewDates[viewDates.length - 1]);
      const [groupsData, childrenData, attendanceData, reportData] = await Promise.all([
        isAdmin ? listGroups(token) : Promise.resolve<GroupOut[]>([]),
        listChildren(token, { groupId: isAdmin ? groupId || undefined : undefined }),
        listAttendance(token, { dateFrom, dateTo }),
        isAdmin ? getAttendanceReport(token, period, groupId || undefined) : Promise.resolve(null),
      ]);
      setGroups(groupsData);
      setChildren(childrenData);
      setRecords(attendanceData);
      setAttendanceReport(reportData);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, isAdmin, groupId, viewDates, period]);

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

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--color-panel)] dark:bg-black">
        <p className="text-sm text-[var(--color-muted)]">Yuklanmoqda...</p>
      </div>
    );
  }
  if (!user) return null;

  return (
    <AppShell active="/attendance" user={user}>
      <div className="mx-auto max-w-5xl">
        {error && (
          <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
            {error}
          </p>
        )}

        <section className="rounded-2xl border border-[var(--color-panel-border)] bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-sm font-medium text-black dark:text-white">
              {isAdmin || isTeacher ? "Davomat jadvali" : "Farzandim davomati"} —{" "}
              {MONTH_LABELS[monthStart.getMonth()]} {monthStart.getFullYear()}
            </h2>
            <div className="flex flex-wrap items-center gap-2">
              {isAdmin && (
                <select
                  value={groupId}
                  onChange={(e) => setGroupId(e.target.value)}
                  className="rounded-lg border border-[var(--color-panel-border)] px-2 py-1 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                >
                  <option value="">Barcha guruhlar</option>
                  {groups.map((g) => (
                    <option key={g.id} value={g.id}>
                      {g.name}
                    </option>
                  ))}
                </select>
              )}
              <input
                type="month"
                value={period}
                onChange={(e) => e.target.value && setPeriod(e.target.value)}
                title="Oy va yilni tanlang"
                className="rounded-lg border border-[var(--color-panel-border)] px-2 py-1 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <button
                onClick={() => shiftMonth(-1)}
                className="rounded-lg border border-[var(--color-panel-border)] px-2 py-1 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
              >
                ← Oldingi oy
              </button>
              <button
                onClick={() => shiftMonth(1)}
                className="rounded-lg border border-[var(--color-panel-border)] px-2 py-1 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
              >
                Keyingi oy →
              </button>
            </div>
          </div>

          {isAdmin && (
            <p className="mt-2 text-xs text-[var(--color-muted)]">
              Admin sifatida davomatni to&apos;g&apos;ridan-to&apos;g&apos;ri belgilay olmaysiz — katakni bosing,
              izoh yozib tasdiqlang.
            </p>
          )}
          {isTeacher && (
            <p className="mt-2 text-xs text-[var(--color-muted)]">
              Faqat bugungi kunni belgilashingiz mumkin. O&apos;tgan kunlarni o&apos;zgartirish uchun adminga
              murojaat qiling.
            </p>
          )}
          {!isAdmin && !isTeacher && (
            <p className="mt-2 text-xs text-[var(--color-muted)]">
              Bu jadval faqat ko&apos;rish uchun — o&apos;zgartirish tarbiyachi yoki admin tomonidan amalga
              oshiriladi.
            </p>
          )}

          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="text-[var(--color-muted)]">
                  <th className="sticky left-0 bg-white pb-2 pr-3 font-medium dark:bg-zinc-950">F.I.Sh.</th>
                  {viewDates.map((d, i) => (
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
                    {viewDates.map((d, i) => {
                      const iso = toISODate(d);
                      const status = statusMap.get(`${c.id}_${iso}`);
                      const present = status === "present" || status === "late" || status === "excused";
                      const clickable = isAdmin || (isTeacher && iso === todayIso);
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
                              } else if (isTeacher && iso === todayIso) {
                                toggleAttendance(c.id, iso, present);
                              }
                            }}
                            className={`h-4 w-4 accent-zinc-950 dark:accent-zinc-50 ${
                              clickable ? "cursor-pointer" : "cursor-default opacity-50"
                            }`}
                          />
                        </td>
                      );
                    })}
                  </tr>
                ))}
                {children.length === 0 && (
                  <tr>
                    <td colSpan={viewDates.length + 1} className="py-4 text-center text-zinc-400">
                      {isAdmin || isTeacher ? "Hozircha bolalar yo'q" : "Farzandingiz topilmadi"}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        {isAdmin && (
          <section className="mt-6 rounded-2xl border border-[var(--color-panel-border)] bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
            <h2 className="text-sm font-medium text-black dark:text-white">Davomat statistikasi</h2>
            <div className="mt-3 flex flex-col gap-4">
              {attendanceReport?.groups.map((g) => (
                <div key={g.group_id ?? "no-group"}>
                  <div className="flex items-center justify-between text-sm">
                    <span className="font-medium text-black dark:text-zinc-100">{g.group_name}</span>
                    <span className="text-[var(--color-muted)]">
                      {g.present_count}/{g.total_marks} keldi &middot;{" "}
                      <span className="font-medium text-zinc-700 dark:text-zinc-300">{g.present_rate}%</span>
                    </span>
                  </div>
                  <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
                    <div
                      className="h-full rounded-full bg-emerald-500"
                      style={{ width: `${Math.min(100, g.present_rate)}%` }}
                    />
                  </div>
                </div>
              ))}
              {attendanceReport && attendanceReport.groups.length === 0 && (
                <p className="py-4 text-center text-sm text-zinc-400">Bu davrda davomat belgilanmagan</p>
              )}
            </div>
          </section>
        )}
      </div>

      {editTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4">
          <div className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-lg dark:bg-zinc-950">
            <h3 className="text-base font-medium text-black dark:text-white">Davomatni o&apos;zgartirish</h3>
            <p className="mt-1 text-sm text-[var(--color-muted)]">
              {editTarget.childName} · {editTarget.date}
            </p>

            <div className="mt-4 flex flex-col gap-3">
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setEditStatus("present")}
                  className={`flex-1 rounded-lg border px-3 py-1.5 text-sm ${
                    editStatus === "present"
                      ? "border-[var(--color-brand-border)] bg-[var(--color-brand)] text-white dark:border-[var(--color-brand-border)] dark:bg-[var(--color-brand)] dark:text-white"
                      : "border-[var(--color-panel-border)] text-zinc-700 dark:border-zinc-700 dark:text-zinc-300"
                  }`}
                >
                  Keldi
                </button>
                <button
                  type="button"
                  onClick={() => setEditStatus("absent")}
                  className={`flex-1 rounded-lg border px-3 py-1.5 text-sm ${
                    editStatus === "absent"
                      ? "border-[var(--color-brand-border)] bg-[var(--color-brand)] text-white dark:border-[var(--color-brand-border)] dark:bg-[var(--color-brand)] dark:text-white"
                      : "border-[var(--color-panel-border)] text-zinc-700 dark:border-zinc-700 dark:text-zinc-300"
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
                className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />

              {editError && <p className="text-sm text-red-600 dark:text-red-400">{editError}</p>}

              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setEditTarget(null)}
                  className="flex-1 rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
                >
                  Bekor qilish
                </button>
                <button
                  type="button"
                  disabled={saving}
                  onClick={handleSaveEdit}
                  className="flex-1 rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-3 py-1.5 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
                >
                  {saving ? "Saqlanmoqda..." : "Saqlash"}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
