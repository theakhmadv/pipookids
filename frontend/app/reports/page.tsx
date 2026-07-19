"use client";

import { useCallback, useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import {
  ApiError,
  type AttendanceReportOut,
  type FinanceReportOut,
  type GroupOut,
  getAttendanceReport,
  getFinanceReport,
  listGroups,
} from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

const STATUS_LABELS: Record<string, string> = {
  pending: "Kutilmoqda",
  paid: "To'langan",
  cancelled: "Bekor qilingan",
};

function currentPeriod(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

function formatSom(value: string): string {
  return `${Number(value).toLocaleString("uz-UZ")} so'm`;
}

export default function ReportsPage() {
  const { user, token, loading } = useCurrentUser();
  const [period, setPeriod] = useState(currentPeriod());
  const [groupId, setGroupId] = useState("");
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [finance, setFinance] = useState<FinanceReportOut | null>(null);
  const [attendance, setAttendance] = useState<AttendanceReportOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    if (!token) return;
    setError(null);
    try {
      const [groupsData, financeData, attendanceData] = await Promise.all([
        listGroups(token),
        getFinanceReport(token, period, groupId || undefined),
        getAttendanceReport(token, period, groupId || undefined),
      ]);
      setGroups(groupsData);
      setFinance(financeData);
      setAttendance(attendanceData);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Hisobotni yuklashda xatolik");
    }
  }, [token, period, groupId]);

  useEffect(() => {
    reload();
  }, [reload]);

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
        <AppHeader active="/reports" role={user.role} />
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
      <AppHeader active="/reports" role={user.role} />

      <main className="mx-auto max-w-3xl px-6 py-10">
        <div className="mb-6 flex flex-wrap items-center gap-3">
          <label className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Davr</label>
          <input
            type="month"
            value={period}
            onChange={(e) => setPeriod(e.target.value)}
            className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          />
          <label className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Guruh</label>
          <select
            value={groupId}
            onChange={(e) => setGroupId(e.target.value)}
            className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          >
            <option value="">Barcha guruhlar</option>
            {groups.map((g) => (
              <option key={g.id} value={g.id}>
                {g.name}
              </option>
            ))}
          </select>
        </div>

        {error && (
          <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
            {error}
          </p>
        )}

        <section className="rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="text-base font-medium text-zinc-950 dark:text-zinc-50">Moliya</h2>
          {finance && (
            <>
              <div className="mt-4 grid grid-cols-3 gap-4 text-sm">
                <div className="rounded-lg bg-emerald-50 p-3 dark:bg-emerald-950">
                  <p className="text-xs text-emerald-700 dark:text-emerald-400">To&apos;langan</p>
                  <p className="mt-1 text-lg font-medium text-emerald-900 dark:text-emerald-300">
                    {formatSom(finance.total_paid)}
                  </p>
                </div>
                <div className="rounded-lg bg-amber-50 p-3 dark:bg-amber-950">
                  <p className="text-xs text-amber-700 dark:text-amber-400">Kutilmoqda</p>
                  <p className="mt-1 text-lg font-medium text-amber-900 dark:text-amber-300">
                    {formatSom(finance.total_pending)}
                  </p>
                </div>
                <div className="rounded-lg bg-zinc-100 p-3 dark:bg-zinc-800">
                  <p className="text-xs text-zinc-600 dark:text-zinc-400">Bekor qilingan</p>
                  <p className="mt-1 text-lg font-medium text-zinc-900 dark:text-zinc-200">
                    {formatSom(finance.total_cancelled)}
                  </p>
                </div>
              </div>

              <table className="mt-5 w-full text-left text-sm">
                <thead>
                  <tr className="text-zinc-500 dark:text-zinc-400">
                    <th className="pb-2 font-medium">Holati</th>
                    <th className="pb-2 font-medium">Soni</th>
                    <th className="pb-2 font-medium">Summa</th>
                  </tr>
                </thead>
                <tbody>
                  {finance.breakdown.map((b) => (
                    <tr key={b.status} className="border-t border-zinc-100 dark:border-zinc-900">
                      <td className="py-2 text-zinc-900 dark:text-zinc-100">
                        {STATUS_LABELS[b.status] ?? b.status}
                      </td>
                      <td className="py-2 text-zinc-900 dark:text-zinc-100">{b.count}</td>
                      <td className="py-2 text-zinc-900 dark:text-zinc-100">{formatSom(b.total_amount)}</td>
                    </tr>
                  ))}
                  {finance.breakdown.length === 0 && (
                    <tr>
                      <td colSpan={3} className="py-4 text-center text-zinc-400">
                        Bu davrda invoys yo&apos;q
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </>
          )}
        </section>

        <section className="mt-6 rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="text-base font-medium text-zinc-950 dark:text-zinc-50">Davomat</h2>
          <table className="mt-4 w-full text-left text-sm">
            <thead>
              <tr className="text-zinc-500 dark:text-zinc-400">
                <th className="pb-2 font-medium">Guruh</th>
                <th className="pb-2 font-medium">Keldi</th>
                <th className="pb-2 font-medium">Kelmadi</th>
                <th className="pb-2 font-medium">Jami</th>
                <th className="pb-2 font-medium">Foiz</th>
              </tr>
            </thead>
            <tbody>
              {attendance?.groups.map((g) => (
                <tr
                  key={g.group_id ?? "no-group"}
                  className="border-t border-zinc-100 dark:border-zinc-900"
                >
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">{g.group_name}</td>
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">{g.present_count}</td>
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">{g.absent_count}</td>
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">{g.total_marks}</td>
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">{g.present_rate}%</td>
                </tr>
              ))}
              {attendance && attendance.groups.length === 0 && (
                <tr>
                  <td colSpan={5} className="py-4 text-center text-zinc-400">
                    Bu davrda davomat belgilanmagan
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
