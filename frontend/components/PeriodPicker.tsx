"use client";

import { useState } from "react";
import type { ReportPeriod } from "@/lib/api";

/** Kunlik / haftalik / oylik / yillik tanlovi va unga mos sana maydoni.
 *
 * Dashboard uchta rolga uchta boshqa ko'rsatkich to'plamini ko'rsatadi, lekin
 * davr tanlash hammasida bir xil. Uni nusxalash uchta biroz boshqacha tanlagich
 * berardi — masalan bittasida "keyingi yil" ni tanlab bo'ladigan.
 */
const PERIOD_TABS: { key: ReportPeriod; label: string }[] = [
  { key: "day", label: "Kunlik" },
  { key: "week", label: "Haftalik" },
  { key: "month", label: "Oylik" },
  { key: "year", label: "Yillik" },
];

export const PERIOD_TITLES: Record<ReportPeriod, string> = {
  day: "Kunlik hisobot",
  week: "Haftalik hisobot",
  month: "Oylik hisobot",
  year: "Yillik hisobot",
};

const pickerClass =
  "rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50";

/** Bugungi sana `YYYY-MM-DD` ko'rinishida, mahalliy vaqt bo'yicha.
 * `toISOString()` UTC'ga o'tkazadi — O'zbekistonda kechqurun bu ertangi sanani
 * beradi, shuning uchun ishlatilmaydi. */
export function todayValue(): string {
  const now = new Date();
  const month = `${now.getMonth() + 1}`.padStart(2, "0");
  const day = `${now.getDate()}`.padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
}

/** Davr uchun tanlangan qiymatni backend kutgan sanaga aylantiradi. Oy uchun
 * oyning birinchi kuni, yil uchun 1-yanvar yuboriladi — backend chegaralarni
 * o'zi kengaytiradi. */
function anchorFor(period: ReportPeriod, value: string): string {
  if (period === "month") return `${value}-01`;
  if (period === "year") return `${value}-01-01`;
  return value;
}

export interface PeriodState {
  period: ReportPeriod;
  /** Backendga yuboriladigan sana. */
  anchor: string;
}

/** Har bir davr o'z tanlovini eslab qoladi, shunda kunlikdan oylikka o'tib
 * qaytganda avval tanlangan sana yo'qolmaydi. */
export function usePeriodState() {
  const [period, setPeriod] = useState<ReportPeriod>("day");
  const [dayValue, setDayValue] = useState(todayValue);
  const [weekValue, setWeekValue] = useState(todayValue);
  const [monthValue, setMonthValue] = useState(() => todayValue().slice(0, 7));
  const [yearValue, setYearValue] = useState(() => todayValue().slice(0, 4));

  const value =
    period === "day" ? dayValue : period === "week" ? weekValue : period === "month" ? monthValue : yearValue;

  return {
    period,
    setPeriod,
    value,
    anchor: anchorFor(period, value),
    dayValue,
    setDayValue,
    weekValue,
    setWeekValue,
    monthValue,
    setMonthValue,
    yearValue,
    setYearValue,
  };
}

export function PeriodPicker({ state }: { state: ReturnType<typeof usePeriodState> }) {
  const { period, setPeriod } = state;

  return (
    <div className="flex flex-wrap items-center gap-2">
      <div className="flex rounded-lg border border-[var(--color-panel-border)] p-0.5 dark:border-zinc-800">
        {PERIOD_TABS.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setPeriod(tab.key)}
            className={`rounded-md px-3 py-1.5 text-sm transition-colors ${
              period === tab.key
                ? "bg-[var(--color-brand)] font-medium text-white"
                : "text-[var(--color-muted)] hover:text-black dark:hover:text-white"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {period === "day" && (
        <input
          type="date"
          value={state.dayValue}
          max={todayValue()}
          onChange={(e) => e.target.value && state.setDayValue(e.target.value)}
          className={pickerClass}
        />
      )}
      {period === "week" && (
        <input
          type="date"
          value={state.weekValue}
          max={todayValue()}
          onChange={(e) => e.target.value && state.setWeekValue(e.target.value)}
          title="Haftaning istalgan kunini tanlang"
          className={pickerClass}
        />
      )}
      {period === "month" && (
        <input
          type="month"
          value={state.monthValue}
          max={todayValue().slice(0, 7)}
          onChange={(e) => e.target.value && state.setMonthValue(e.target.value)}
          className={pickerClass}
        />
      )}
      {period === "year" && (
        <select value={state.yearValue} onChange={(e) => state.setYearValue(e.target.value)} className={pickerClass}>
          {Array.from({ length: 6 }, (_, i) => Number(todayValue().slice(0, 4)) - i).map((y) => (
            <option key={y} value={String(y)}>
              {y}-yil
            </option>
          ))}
        </select>
      )}
    </div>
  );
}
