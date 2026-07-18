"use client";

import { useCallback, useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import {
  ApiError,
  type AttendanceOut,
  type ChildOut,
  listAttendance,
  listChildren,
  markAttendance,
} from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

const STATUS_LABELS: Record<string, string> = {
  present: "Keldi",
  absent: "Kelmadi",
  late: "Kech qoldi",
  excused: "Sababli",
};

export default function AttendancePage() {
  const { user, token, loading } = useCurrentUser();
  const [children, setChildren] = useState<ChildOut[]>([]);
  const [records, setRecords] = useState<AttendanceOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [markChildId, setMarkChildId] = useState("");
  const [markDate, setMarkDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [markStatus, setMarkStatus] = useState("present");

  const canMark = user?.role === "tenant_admin" || user?.role === "teacher";

  function childName(childId: string) {
    const child = children.find((c) => c.id === childId);
    return child ? `${child.first_name} ${child.last_name}` : childId;
  }

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      const [childrenData, attendanceData] = await Promise.all([listChildren(token), listAttendance(token)]);
      setChildren(childrenData);
      setRecords(attendanceData);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token]);

  useEffect(() => {
    reload();
  }, [reload]);

  async function handleMark(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    try {
      await markAttendance(token, { child_id: markChildId, date: markDate, status: markStatus });
      setNotice("Davomat belgilandi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Davomat belgilashda xatolik");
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
      <AppHeader active="/attendance" role={user.role} />

      <main className="mx-auto max-w-2xl px-6 py-10">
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

        {canMark && (
          <section className="mb-8 rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
            <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Davomat belgilash</h2>
            <form onSubmit={handleMark} className="mt-3 flex flex-wrap items-end gap-2">
              <select
                required
                value={markChildId}
                onChange={(e) => setMarkChildId(e.target.value)}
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
                type="date"
                required
                value={markDate}
                onChange={(e) => setMarkDate(e.target.value)}
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />
              <select
                value={markStatus}
                onChange={(e) => setMarkStatus(e.target.value)}
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              >
                {Object.entries(STATUS_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
              <button className="rounded-lg bg-zinc-950 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200">
                Belgilash
              </button>
            </form>
          </section>
        )}

        <section className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">
            {user.role === "parent" ? "Farzandim davomati" : "Davomat tarixi"}
          </h2>
          <table className="mt-3 w-full text-left text-sm">
            <thead>
              <tr className="text-zinc-500 dark:text-zinc-400">
                <th className="pb-2 font-medium">Sana</th>
                <th className="pb-2 font-medium">Bola</th>
                <th className="pb-2 font-medium">Holat</th>
              </tr>
            </thead>
            <tbody>
              {records.map((r) => (
                <tr key={r.id} className="border-t border-zinc-100 dark:border-zinc-900">
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">{r.date}</td>
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">{childName(r.child_id)}</td>
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">
                    {STATUS_LABELS[r.status] ?? r.status}
                  </td>
                </tr>
              ))}
              {records.length === 0 && (
                <tr>
                  <td colSpan={3} className="py-4 text-center text-zinc-400">
                    Hozircha davomat yozuvlari yo&apos;q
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
