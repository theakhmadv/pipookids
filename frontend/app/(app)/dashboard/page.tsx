"use client";

import {
  Baby,
  Building2,
  IdCard,
  Landmark,
  Stethoscope,
  Thermometer,
  TriangleAlert,
  UserX,
  Users,
} from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { PERIOD_TITLES, PeriodPicker, usePeriodState } from "@/components/PeriodPicker";
import {
  ApiError,
  type AttendanceDiffOut,
  type HealthSummaryOut,
  type PlatformSummaryOut,
  type TodaySummaryOut,
  getAttendanceDiff,
  getHealthSummary,
  getPeriodSummary,
  getPlatformSummary,
  getTelegramBotUsername,
} from "@/lib/api";
import { useAutoReload } from "@/lib/useAutoReload";

const MONTH_LABELS = [
  "yanvar",
  "fevral",
  "mart",
  "aprel",
  "may",
  "iyun",
  "iyul",
  "avgust",
  "sentabr",
  "oktabr",
  "noyabr",
  "dekabr",
];

/** Guruh qatorining foizi — belgilangan bolalardan. */
function groupRate(g: { present_count: number; absent_count: number }): string {
  const marked = g.present_count + g.absent_count;
  return marked > 0 ? `${Math.round((g.present_count / marked) * 100)}%` : "—";
}

/** Guruhda hali belgilanmagan bolalar. Faqat bir kunlik ko'rinishda ma'noli. */
function groupUnmarked(g: {
  present_count: number;
  absent_count: number;
  active_children: number;
}): number {
  return Math.max(g.active_children - (g.present_count + g.absent_count), 0);
}

function MiniStat({ label, value, dot }: { label: string; value: number; dot: string }) {
  return (
    <div className="rounded-xl border border-[var(--color-panel-border)] p-3 dark:border-zinc-800">
      <div className="flex items-center gap-1.5">
        <span className={`size-2 shrink-0 rounded-full ${dot}`} />
        <p className="text-xs text-[var(--color-muted)]">{label}</p>
      </div>
      <p className="mt-1 text-lg font-semibold text-black dark:text-white">{value}</p>
    </div>
  );
}

function formatSum(value: string): string {
  return `${Number(value).toLocaleString("uz-UZ")} so'm`;
}

function formatDate(value: string): string {
  const d = new Date(value);
  return `${d.getDate()} ${MONTH_LABELS[d.getMonth()]} ${d.getFullYear()}`;
}

function formatMonth(value: string): string {
  const [year, month] = value.split("-").map(Number);
  return `${MONTH_LABELS[month - 1]} ${year}`;
}

function describeRange(period: string, dateFrom: string, dateTo: string): string {
  if (period === "day") return formatDate(dateFrom);
  if (period === "year") return `${dateFrom.slice(0, 4)}-yil`;
  if (period === "month") return formatMonth(dateFrom.slice(0, 7));
  return `${formatDate(dateFrom)} — ${formatDate(dateTo)}`;
}

export default function DashboardPage() {
  const { user, token, loading } = useAuth();
  const [botLink, setBotLink] = useState<string | null>(null);
  const [summary, setSummary] = useState<TodaySummaryOut | null>(null);
  const [health, setHealth] = useState<HealthSummaryOut | null>(null);
  const [platformSummary, setPlatformSummary] = useState<PlatformSummaryOut | null>(null);
  const [nodavlat, setNodavlat] = useState<AttendanceDiffOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  const periodState = usePeriodState();
  const { period, anchor } = periodState;

  const isTenantAdmin = user?.role === "tenant_admin";
  const isSuperAdmin = user?.role === "super_admin";
  const isTeacher = user?.role === "teacher";
  const isNurse = user?.role === "nurse";
  const showTelegramInfo = user?.role === "parent" || isTeacher || isNurse;

  // Davomat va tushum — admin butun bog'cha bo'yicha, tarbiyachi o'z guruhi
  // bo'yicha oladi. Cheklovni server qo'yadi, bu yerda hech narsa filtrlanmaydi.
  const needsSummary = isTenantAdmin || isTeacher;
  const reload = useCallback(async () => {
    if (!token || !needsSummary) return;
    try {
      setError(null);
      setSummary(await getPeriodSummary(token, { period, onDate: anchor }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, needsSummary, period, anchor]);

  useAutoReload(reload);

  const needsHealth = isTenantAdmin || isTeacher || isNurse;
  const reloadHealth = useCallback(async () => {
    if (!token || !needsHealth) return;
    try {
      setHealth(await getHealthSummary(token, { period, onDate: anchor }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, needsHealth, period, anchor]);

  useAutoReload(reloadHealth);

  const reloadPlatform = useCallback(async () => {
    if (!token || !isSuperAdmin) return;
    try {
      setPlatformSummary(await getPlatformSummary(token));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, isSuperAdmin]);

  useAutoReload(reloadPlatform);

  // Davlat tizimi bilan solishtirish — faqat admin va faqat BIR KUNLIK
  // ko'rinishda: solishtirish kun bo'yicha yig'iladi va haftalik yoki oylik
  // yakuni yo'q.
  //
  // So'rov faqat bizning bazamizga boradi. Davlat tizimiga chiqish har
  // kecha bir marta bo'ladi va bosh sahifani ochish uni qo'zg'atmaydi.
  const needsNodavlat = isTenantAdmin && period === "day";
  const reloadNodavlat = useCallback(async () => {
    if (!token || !needsNodavlat) {
      setNodavlat(null);
      return;
    }
    try {
      setNodavlat(await getAttendanceDiff(token, anchor));
    } catch {
      // Integratsiya sozlanmagan bo'lishi mumkin — bosh sahifa bu sababli
      // xato ko'rsatmasligi kerak, bo'lim shunchaki chiqmaydi.
      setNodavlat(null);
    }
  }, [token, needsNodavlat, anchor]);

  useAutoReload(reloadNodavlat);

  useEffect(() => {
    if (showTelegramInfo) {
      getTelegramBotUsername()
        .then((res) => setBotLink(`https://t.me/${res.username}`))
        .catch(() => {});
    }
  }, [showTelegramInfo]);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--color-panel)] dark:bg-black">
        <p className="text-sm text-[var(--color-muted)]">Yuklanmoqda...</p>
      </div>
    );
  }

  if (!user) return null;

  const errorBanner = error && (
    <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
      {error}
    </p>
  );

  const rangeLabel = summary
    ? describeRange(summary.period, summary.date_from, summary.date_to)
    : health
      ? describeRange(health.period, health.date_from, health.date_to)
      : null;

  const periodHeader = (title: string) => (
    <div className="flex flex-wrap items-end justify-between gap-3 pb-4">
      <div>
        <h1 className="text-2xl font-medium text-black dark:text-white">{title}</h1>
        {rangeLabel && <p className="mt-1 text-sm text-[var(--color-muted)]">{rangeLabel}</p>}
      </div>
      <PeriodPicker state={periodState} />
    </div>
  );

  // --- Bog'cha admini ------------------------------------------------------

  if (isTenantAdmin) {
    const adminMarks = (summary?.total_present ?? 0) + (summary?.total_absent ?? 0);
    const adminRate =
      adminMarks > 0 ? Math.round(((summary?.total_present ?? 0) / adminMarks) * 100) : null;
    const adminUnmarked =
      period === "day" ? Math.max((summary?.total_children ?? 0) - adminMarks, 0) : 0;

    return (
      <>
        {errorBanner}
        {periodHeader(PERIOD_TITLES[period])}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            icon={Baby}
            label={period === "day" ? "Keldi" : "Kelgan kunlar"}
            value={String(summary?.total_present ?? 0)}
            hint={period === "day" ? "Kelgan va kech qolganlar" : undefined}
          />
          <StatCard
            icon={UserX}
            label={period === "day" ? "Kelmadi" : "Kelmagan kunlar"}
            value={String(summary?.total_absent ?? 0)}
            hint={period === "day" ? "Sababli kelmaganlar ham shu yerda" : undefined}
          />
          <StatCard
            icon={Users}
            label="Davomat foizi"
            value={adminRate === null ? "—" : `${adminRate}%`}
            hint={
              adminRate === null
                ? "Bu davrda davomat belgilanmagan"
                : period === "day"
                  ? adminUnmarked > 0
                    ? `${adminMarks} ta belgidan — yana ${adminUnmarked} tasi belgilanmagan`
                    : `${adminMarks} ta belgidan — hammasi belgilangan`
                  : `${adminMarks} ta belgidan`
            }
          />
          <StatCard
            icon={Landmark}
            tone="success"
            label="Tushgan pul"
            value={formatSum(summary?.total_payment ?? "0")}
          />
        </div>

        {/* Davlat tizimi — faqat nusxa olingan bo'lsa. Integratsiya
            sozlanmagan bog'chada bo'lim umuman chiqmaydi va bosh sahifada
            bo'sh kartochka qolmaydi. */}
        {nodavlat?.synced_at && (
          <div className="mt-4 rounded-2xl border border-[var(--color-panel-border)] bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="text-base font-medium text-black dark:text-white">Davlat tizimi</h2>
              <Link
                href="/nodavlat"
                className="text-sm font-medium text-[var(--color-brand)] hover:underline"
              >
                Batafsil
              </Link>
            </div>

            <p className="mt-1 text-sm text-[var(--color-muted)]">
              {nodavlat.remote_came === nodavlat.local_present
                ? `Kelganlar soni ikkala tizimda bir xil — ${nodavlat.local_present} ta.`
                : `Kelganlar soni ${Math.abs(nodavlat.remote_came - nodavlat.local_present)} taga farq qiladi${
                    nodavlat.local_present > nodavlat.remote_came
                      ? " — bizda ko'proq."
                      : " — davlat tizimida ko'proq."
                  }`}
            </p>

            <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <MiniStat label="Bo'lgan" value={nodavlat.remote_present} dot="bg-emerald-500" />
              <MiniStat label="Tekshiruvda" value={nodavlat.remote_review} dot="bg-violet-500" />
              <MiniStat
                label="Qabul qilinmagan"
                value={nodavlat.remote_rejected}
                dot="bg-amber-500"
              />
              <MiniStat label="Bo'lmagan" value={nodavlat.remote_absent} dot="bg-zinc-400" />
            </div>

            <p className="mt-3 text-xs text-[var(--color-muted)]">
              {nodavlat.rows.length === 0
                ? "Farq topilmadi."
                : `${nodavlat.rows.length} ta farq — batafsil ro'yxat «Davlat tizimi» bo'limida.`}
            </p>
          </div>
        )}

        <div className="mt-4 overflow-hidden rounded-2xl border border-[var(--color-panel-border)] dark:border-zinc-800">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-[var(--color-panel-border)] text-[var(--color-muted)] dark:border-zinc-800">
                  <th className="px-4 py-2 font-normal">Guruh</th>
                  <th className="px-4 py-2 font-normal">{period === "day" ? "Keldi" : "Kelgan kunlar"}</th>
                  <th className="px-4 py-2 font-normal">
                    {period === "day" ? "Kelmadi" : "Kelmagan kunlar"}
                  </th>
                  <th className="px-4 py-2 font-normal">Foiz</th>
                  <th className="px-4 py-2 font-normal">Tushgan pul</th>
                </tr>
              </thead>
              <tbody>
                {summary?.groups.map((g) => (
                  <tr
                    key={g.group_id ?? "no-group"}
                    className="border-b border-[var(--color-panel-border)] last:border-0 transition-colors hover:bg-zinc-50 dark:border-zinc-900 dark:hover:bg-zinc-900"
                  >
                    <td className="px-4 py-3 text-black dark:text-zinc-100">{g.group_name}</td>
                    <td className="px-4 py-3 text-black dark:text-zinc-100">{g.present_count}</td>
                    <td className="px-4 py-3 text-black dark:text-zinc-100">{g.absent_count}</td>
                    <td className="px-4 py-3 text-black dark:text-zinc-100">
                      {groupRate(g)}
                      {period === "day" && groupUnmarked(g) > 0 && (
                        <span className="ml-1 text-xs text-[var(--color-muted)]">
                          ({groupUnmarked(g)} belgilanmagan)
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-black dark:text-zinc-100">{formatSum(g.payment_total)}</td>
                  </tr>
                ))}
                {(!summary || summary.groups.length === 0) && (
                  <tr>
                    <td colSpan={5} className="px-4 py-6 text-center text-[var(--color-muted)]">
                      Bu davrda harakat bo&apos;lmagan
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <HealthSection health={health} period={period} showGroups />
      </>
    );
  }

  // --- Tarbiyachi ----------------------------------------------------------

  if (isTeacher) {
    // Foiz BELGILANGAN kunlardan hisoblanadi. Belgilanmaganini "kelmadi" deb
    // sanash tarbiyachi hali ulgurmagani uchun ko'rsatkichni pastga tortardi.
    const marks = (summary?.total_present ?? 0) + (summary?.total_absent ?? 0);
    const rate = marks > 0 ? Math.round(((summary?.total_present ?? 0) / marks) * 100) : null;
    // Faqat bir kunlik ko'rinishda ma'noli: uzunroq davrda "belgilanmagan"
    // bola-kunlar soni bo'lardi va uni bu son bermaydi.
    const unmarkedToday =
      period === "day" ? Math.max((summary?.total_children ?? 0) - marks, 0) : 0;

    return (
      <>
        {errorBanner}
        {periodHeader("Guruhim")}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            icon={Baby}
            label={period === "day" ? "Keldi" : "Kelgan kunlar"}
            value={String(summary?.total_present ?? 0)}
            hint={period === "day" ? "Kelgan va kech qolganlar" : undefined}
          />
          <StatCard
            icon={UserX}
            label={period === "day" ? "Kelmadi" : "Kelmagan kunlar"}
            value={String(summary?.total_absent ?? 0)}
            hint={period === "day" ? "Sababli kelmaganlar ham shu yerda" : undefined}
          />
          <StatCard
            icon={Users}
            label="Davomat foizi"
            value={rate === null ? "—" : `${rate}%`}
            hint={
              rate === null
                ? "Bu davrda davomat belgilanmagan"
                : period === "day"
                  ? unmarkedToday > 0
                    ? `${marks} ta belgidan — yana ${unmarkedToday} tasi belgilanmagan`
                    : `${marks} ta belgidan — hammasi belgilangan`
                  : `${marks} ta belgidan`
            }
          />
          <StatCard
            icon={Landmark}
            tone="success"
            label="Tushgan pul"
            value={formatSum(summary?.total_payment ?? "0")}
          />
        </div>

        <HealthSection health={health} period={period} />

        {summary && summary.groups.length === 0 && (
          <p className="mt-4 rounded-lg bg-[var(--color-panel)] px-3 py-2 text-xs text-[var(--color-muted)] dark:bg-zinc-900">
            Bu davrda guruhingizda harakat bo&apos;lmagan. Sizga guruh biriktirilmagan bo&apos;lsa,
            bog&apos;cha adminiga murojaat qiling.
          </p>
        )}
      </>
    );
  }

  // --- Hamshira ------------------------------------------------------------

  if (isNurse) {
    const remaining = Math.max((health?.total_active_children ?? 0) - (health?.total_checked ?? 0), 0);

    return (
      <>
        {errorBanner}
        {periodHeader("Ertalabki ko'rik")}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            icon={Stethoscope}
            label="Ko'rikdan o'tdi"
            value={
              period === "day"
                ? `${health?.total_checked ?? 0}/${health?.total_active_children ?? 0}`
                : String(health?.total_checked ?? 0)
            }
            hint={
              period === "day"
                ? undefined
                : `${health?.days_with_checks ?? 0} kun · hozir ${health?.total_active_children ?? 0} ta faol bola`
            }
          />
          {period === "day" && (
            <StatCard icon={Baby} label="Qolgan" value={String(remaining)} tone={remaining > 0 ? "warn" : undefined} />
          )}
          <StatCard
            icon={TriangleAlert}
            tone={(health?.total_skin_issues ?? 0) > 0 ? "danger" : undefined}
            label="Teri notoza"
            value={String(health?.total_skin_issues ?? 0)}
          />
          <StatCard
            icon={Thermometer}
            tone={(health?.total_fever ?? 0) > 0 ? "danger" : undefined}
            label="Harorat yuqori"
            value={String(health?.total_fever ?? 0)}
          />
        </div>

        <HealthGroupTable health={health} period={period} />
      </>
    );
  }

  // --- Super-admin ---------------------------------------------------------

  if (isSuperAdmin) {
    return (
      <>
        {errorBanner}

        <div className="flex flex-wrap items-center justify-between gap-3 pb-4">
          <div>
            <h1 className="text-2xl font-medium text-black dark:text-white">Platforma holati</h1>
            {platformSummary && (
              <p className="mt-1 text-sm text-[var(--color-muted)]">
                {`${formatMonth(platformSummary.month)} oyi bo'yicha umumiy ko'rsatkichlar`}
              </p>
            )}
          </div>
          <Link
            href="/tenants"
            className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
          >
            Bog&apos;chalar ro&apos;yxati
          </Link>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <StatCard
            icon={Building2}
            label="Jami bog'chalar"
            value={String(platformSummary?.total_tenants ?? 0)}
            hint={`${platformSummary?.active_tenants ?? 0} faol · ${platformSummary?.suspended_tenants ?? 0} nofaol`}
          />
          <StatCard icon={Baby} label="Jami bolalar" value={String(platformSummary?.total_children ?? 0)} />
          <StatCard icon={IdCard} label="Jami xodimlar" value={String(platformSummary?.total_staff ?? 0)} />
          <StatCard icon={Users} label="Jami ota-onalar" value={String(platformSummary?.total_parents ?? 0)} />
          <StatCard
            icon={Landmark}
            tone="success"
            label="Shu oy tushgan pul"
            value={formatSum(platformSummary?.monthly_revenue ?? "0")}
          />
        </div>
      </>
    );
  }

  // --- Ota-ona -------------------------------------------------------------

  return (
    <div className="mx-auto max-w-2xl">
      {showTelegramInfo && <TelegramCard botLink={botLink} />}
    </div>
  );
}

const TONES = {
  success: "bg-[rgba(0,201,80,0.15)] text-[var(--color-success)]",
  danger: "bg-[rgba(232,39,40,0.15)] text-[var(--color-danger)]",
  warn: "bg-[rgba(232,39,40,0.08)] text-[var(--color-danger)]",
} as const;

function StatCard({
  icon: Icon,
  label,
  value,
  hint,
  tone,
}: {
  icon: React.ComponentType<{ className?: string; strokeWidth?: number }>;
  label: string;
  value: string;
  hint?: string;
  tone?: keyof typeof TONES;
}) {
  return (
    <div className="flex items-center gap-4 rounded-2xl border border-[var(--color-panel-border)] bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
      <div
        className={`flex size-11 shrink-0 items-center justify-center rounded-full ${
          tone ? TONES[tone] : "bg-[var(--color-panel)] text-[var(--color-brand)] dark:bg-zinc-900"
        }`}
      >
        <Icon className="size-5" strokeWidth={1.75} />
      </div>
      <div className="min-w-0">
        <p className="text-sm text-[var(--color-muted)]">{label}</p>
        <p className="text-2xl font-medium text-black dark:text-white">{value}</p>
        {hint && <p className="text-xs text-[var(--color-muted)]">{hint}</p>}
      </div>
    </div>
  );
}

/** Ko'rik ko'rsatkichlari — admin va tarbiyachi sahifasidagi qo'shimcha qator. */
function HealthSection({
  health,
  period,
  showGroups,
}: {
  health: HealthSummaryOut | null;
  period: string;
  showGroups?: boolean;
}) {
  const remaining = Math.max((health?.total_active_children ?? 0) - (health?.total_checked ?? 0), 0);

  return (
    <>
      <h2 className="mt-6 pb-3 text-base font-medium text-black dark:text-white">Ertalabki ko&apos;rik</h2>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatCard
          icon={Stethoscope}
          label="Ko'rikdan o'tdi"
          value={
            period === "day"
              ? `${health?.total_checked ?? 0}/${health?.total_active_children ?? 0}`
              : String(health?.total_checked ?? 0)
          }
          hint={period === "day" ? (remaining > 0 ? `${remaining} ta qoldi` : undefined) : `${health?.days_with_checks ?? 0} kun`}
        />
        <StatCard
          icon={TriangleAlert}
          tone={(health?.total_skin_issues ?? 0) > 0 ? "danger" : undefined}
          label="Teri notoza"
          value={String(health?.total_skin_issues ?? 0)}
        />
        <StatCard
          icon={Thermometer}
          tone={(health?.total_fever ?? 0) > 0 ? "danger" : undefined}
          label="Harorat yuqori"
          value={String(health?.total_fever ?? 0)}
        />
      </div>
      {showGroups && <HealthGroupTable health={health} period={period} />}
    </>
  );
}

function HealthGroupTable({ health, period }: { health: HealthSummaryOut | null; period: string }) {
  return (
    <div className="mt-4 overflow-hidden rounded-2xl border border-[var(--color-panel-border)] dark:border-zinc-800">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-[var(--color-panel-border)] text-[var(--color-muted)] dark:border-zinc-800">
              <th className="px-4 py-2 font-normal">Guruh</th>
              <th className="px-4 py-2 font-normal">Ko&apos;rikdan o&apos;tdi</th>
              <th className="px-4 py-2 font-normal">Teri notoza</th>
              <th className="px-4 py-2 font-normal">Harorat yuqori</th>
            </tr>
          </thead>
          <tbody>
            {health?.groups.map((g) => (
              <tr
                key={g.group_id ?? "no-group"}
                className="border-b border-[var(--color-panel-border)] last:border-0 transition-colors hover:bg-zinc-50 dark:border-zinc-900 dark:hover:bg-zinc-900"
              >
                <td className="px-4 py-3 text-black dark:text-zinc-100">{g.group_name}</td>
                <td className="px-4 py-3 text-black dark:text-zinc-100">
                  {period === "day" ? `${g.checked}/${g.active_children}` : g.checked}
                </td>
                <td
                  className={`px-4 py-3 ${
                    g.skin_issues > 0 ? "text-[var(--color-danger)]" : "text-black dark:text-zinc-100"
                  }`}
                >
                  {g.skin_issues}
                </td>
                <td
                  className={`px-4 py-3 ${
                    g.fever > 0 ? "text-[var(--color-danger)]" : "text-black dark:text-zinc-100"
                  }`}
                >
                  {g.fever}
                </td>
              </tr>
            ))}
            {(!health || health.groups.length === 0) && (
              <tr>
                <td colSpan={4} className="px-4 py-6 text-center text-[var(--color-muted)]">
                  Bu davrda ko&apos;rik yozuvi yo&apos;q
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function TelegramCard({ botLink }: { botLink: string | null }) {
  return (
    <div className="rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
      <h2 className="text-base font-medium text-black dark:text-white">Telegram bot</h2>
      <p className="mt-1 text-sm text-[var(--color-muted)]">
        Kirish kodlari va bog&apos;cha e&apos;lonlari shu Telegram bot orqali keladi. Agar yangi
        qurilmada botni qaytadan ulash kerak bo&apos;lsa, quyidagi havoladan foydalaning va telefon
        raqamingizni qayta ulashing.
      </p>

      {botLink && (
        <a
          href={botLink}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-3 inline-block rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
        >
          Telegram botni ochish
        </a>
      )}
    </div>
  );
}
