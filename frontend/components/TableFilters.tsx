"use client";

import { ChevronDown, Search, X } from "lucide-react";
import { useState } from "react";

/** Bolalar, xodimlar va ota-onalar jadvallari uchun umumiy filter.
 *
 * Uchala ro'yxat ham bir xil ustunlarga ega (ism, guruh, sanalar), shuning uchun
 * filter bitta joyda turadi — aks holda uchta sahifada uchta biroz boshqacha
 * qidiruv paydo bo'lardi.
 */
export interface TableFilterState {
  name: string;
  group: string;
  createdFrom: string;
  createdTo: string;
  birthFrom: string;
  birthTo: string;
}

export const EMPTY_FILTERS: TableFilterState = {
  name: "",
  group: "",
  createdFrom: "",
  createdTo: "",
  birthFrom: "",
  birthTo: "",
};

export function activeFilterCount(filters: TableFilterState): number {
  return Object.values(filters).filter((value) => value.trim() !== "").length;
}

/** Sana faqat kun aniqligida solishtiriladi — `created_at` da vaqt ham bor va
 * uni to'g'ridan-to'g'ri solishtirsak, oxirgi kun tushib qolardi. */
function dayOf(value: string | null | undefined): string {
  return value ? value.slice(0, 10) : "";
}

export function matchesFilters(
  filters: TableFilterState,
  row: {
    firstName?: string | null;
    lastName?: string | null;
    middleName?: string | null;
    /** Qo'shimcha qidiriladigan maydonlar — PINFIL, telefon kabi. */
    extra?: (string | null | undefined)[];
    groups: string[];
    createdAt?: string | null;
    birthDate?: string | null;
  }
): boolean {
  const name = filters.name.trim().toLowerCase();
  if (name) {
    const haystack = [row.firstName, row.middleName, row.lastName, ...(row.extra ?? [])]
      .filter(Boolean)
      .join(" ")
      .toLowerCase();
    // Har bir so'z alohida tekshiriladi: "alisher karimov" ham, "karimov alisher"
    // ham topilishi kerak, chunki ro'yxatda tartib har xil bo'lishi mumkin.
    if (!name.split(/\s+/).every((part) => haystack.includes(part))) return false;
  }

  if (filters.group && !row.groups.includes(filters.group)) return false;

  const created = dayOf(row.createdAt);
  if (filters.createdFrom && (!created || created < filters.createdFrom)) return false;
  if (filters.createdTo && (!created || created > filters.createdTo)) return false;

  const birth = dayOf(row.birthDate);
  if (filters.birthFrom && (!birth || birth < filters.birthFrom)) return false;
  if (filters.birthTo && (!birth || birth > filters.birthTo)) return false;

  return true;
}

const inputClass =
  "w-full rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50";

export function TableFilters({
  filters,
  onChange,
  groupNames,
  resultCount,
  // Yonida qidiruv belgisi turgani uchun "bo'yicha qidirish" ortiqcha edi, va
  // u eng tor telefonda (360px) maydonga sig'may kesilib qolardi.
  searchPlaceholder = "Ism yoki familya",
}: {
  filters: TableFilterState;
  onChange: (next: TableFilterState) => void;
  groupNames: string[];
  resultCount: number;
  searchPlaceholder?: string;
}) {
  const [open, setOpen] = useState(false);
  const active = activeFilterCount(filters);

  function set<K extends keyof TableFilterState>(key: K, value: string) {
    onChange({ ...filters, [key]: value });
  }

  return (
    <div className="px-4 pt-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex w-full max-w-[400px] items-center rounded-lg border border-[var(--color-panel-border)] py-2 pl-4 pr-2 dark:border-zinc-800">
          <input
            value={filters.name}
            onChange={(e) => set("name", e.target.value)}
            placeholder={searchPlaceholder}
            className="w-full bg-transparent text-sm outline-none placeholder:text-[var(--color-muted)] dark:text-zinc-50"
          />
          <Search className="size-5 shrink-0 text-[var(--color-muted)]" strokeWidth={1.75} />
        </div>

        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => setOpen((v) => !v)}
            className="flex items-center gap-1.5 rounded-lg border border-[var(--color-panel-border)] px-3 py-2 text-sm text-black hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-900"
          >
            Filter
            {active > 0 && (
              <span className="rounded-md bg-[var(--color-brand)] px-1.5 text-xs text-white">{active}</span>
            )}
            <ChevronDown
              className={`size-4 transition-transform ${open ? "rotate-180" : ""}`}
              strokeWidth={1.75}
            />
          </button>
          <p className="shrink-0 text-sm text-[var(--color-muted)]">{resultCount} ta natija</p>
        </div>
      </div>

      {open && (
        <div className="mt-3 grid grid-cols-1 gap-3 rounded-xl border border-[var(--color-panel-border)] bg-[var(--color-panel)] p-4 sm:grid-cols-2 lg:grid-cols-3 dark:border-zinc-800 dark:bg-zinc-900/50">
          <label className="flex flex-col gap-1.5">
            <span className="text-xs text-[var(--color-muted)]">Guruh</span>
            <select value={filters.group} onChange={(e) => set("group", e.target.value)} className={inputClass}>
              <option value="">Barcha guruhlar</option>
              {groupNames.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
          </label>

          <label className="flex flex-col gap-1.5">
            <span className="text-xs text-[var(--color-muted)]">Tug&apos;ilgan sana (dan)</span>
            <input
              type="date"
              value={filters.birthFrom}
              onChange={(e) => set("birthFrom", e.target.value)}
              className={inputClass}
            />
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-xs text-[var(--color-muted)]">Tug&apos;ilgan sana (gacha)</span>
            <input
              type="date"
              value={filters.birthTo}
              onChange={(e) => set("birthTo", e.target.value)}
              className={inputClass}
            />
          </label>

          <label className="flex flex-col gap-1.5">
            <span className="text-xs text-[var(--color-muted)]">Qo&apos;shilgan sana (dan)</span>
            <input
              type="date"
              value={filters.createdFrom}
              onChange={(e) => set("createdFrom", e.target.value)}
              className={inputClass}
            />
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-xs text-[var(--color-muted)]">Qo&apos;shilgan sana (gacha)</span>
            <input
              type="date"
              value={filters.createdTo}
              onChange={(e) => set("createdTo", e.target.value)}
              className={inputClass}
            />
          </label>

          <div className="flex items-end">
            <button
              type="button"
              onClick={() => onChange(EMPTY_FILTERS)}
              disabled={active === 0}
              className="flex items-center gap-1.5 rounded-lg border border-[var(--color-panel-border)] bg-white px-3 py-1.5 text-sm text-[var(--color-muted)] hover:text-black disabled:opacity-40 dark:border-zinc-700 dark:bg-zinc-900 dark:hover:text-white"
            >
              <X className="size-4" strokeWidth={1.75} />
              Filterni tozalash
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
