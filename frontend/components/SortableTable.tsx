"use client";

import { ChevronDown, ChevronUp, ChevronsUpDown } from "lucide-react";
import { useCallback, useMemo, useState } from "react";

/** Jadval ustunlari bo'yicha saralash.
 *
 * Bolalar, xodimlar va ota-onalar jadvallari bir xil ishlaydi, shuning uchun
 * saralash mantiqi shu yerda turadi: sahifa faqat "bu ustun uchun qiymat shu"
 * deb aytadi.
 */
export type SortDirection = "asc" | "desc";

export interface SortState<K extends string> {
  key: K | null;
  direction: SortDirection;
}

/** Solishtiriladigan qiymat: matn, son yoki yo'q. */
export type SortValue = string | number | null | undefined;

export function useSort<K extends string>(initialKey: K | null = null) {
  const [sort, setSort] = useState<SortState<K>>({ key: initialKey, direction: "asc" });

  // Bir ustunni ketma-ket bosish: o'sish -> kamayish -> saralashsiz.
  const toggle = useCallback((key: K) => {
    setSort((prev) => {
      if (prev.key !== key) return { key, direction: "asc" };
      if (prev.direction === "asc") return { key, direction: "desc" };
      return { key: null, direction: "asc" };
    });
  }, []);

  return { sort, toggle };
}

/** Ro'yxatni tanlangan ustun bo'yicha saralaydi.
 *
 * Bo'sh qiymatlar (guruhsiz bola, telefonsiz xodim) har doim oxirida qoladi —
 * yo'nalish qanday bo'lishidan qat'i nazar, aks holda kamayish tartibida
 * ro'yxat boshini chiziqchalar egallab olardi.
 */
export function useSorted<T, K extends string>(
  rows: T[],
  sort: SortState<K>,
  valueOf: (row: T, key: K) => SortValue
): T[] {
  return useMemo(() => {
    if (sort.key === null) return rows;
    const key = sort.key;
    const factor = sort.direction === "asc" ? 1 : -1;

    return [...rows].sort((a, b) => {
      const left = valueOf(a, key);
      const right = valueOf(b, key);

      const leftEmpty = left === null || left === undefined || left === "";
      const rightEmpty = right === null || right === undefined || right === "";
      if (leftEmpty && rightEmpty) return 0;
      if (leftEmpty) return 1;
      if (rightEmpty) return -1;

      if (typeof left === "number" && typeof right === "number") {
        return (left - right) * factor;
      }
      // O'zbekcha harflar to'g'ri tartiblanishi uchun localeCompare kerak.
      return String(left).localeCompare(String(right), "uz", { numeric: true }) * factor;
    });
    // valueOf har renderda yangi funksiya bo'lishi mumkin, shuning uchun u
    // bog'liqlikda emas — saralash faqat qatorlar yoki tartib o'zgarganda qayta hisoblanadi.
  }, [rows, sort.key, sort.direction]); // eslint-disable-line react-hooks/exhaustive-deps
}

export function SortableTh<K extends string>({
  label,
  sortKey,
  sort,
  onToggle,
  className = "",
}: {
  label: string;
  /** Ko'rsatilmasa ustun saralanmaydi (masalan "Amal"). */
  sortKey?: K;
  sort: SortState<K>;
  onToggle: (key: K) => void;
  className?: string;
}) {
  if (!sortKey) {
    return <th className={`px-4 py-2 font-normal ${className}`}>{label}</th>;
  }

  const active = sort.key === sortKey;
  const Icon = !active ? ChevronsUpDown : sort.direction === "asc" ? ChevronUp : ChevronDown;

  return (
    <th className={`px-4 py-2 font-normal ${className}`}>
      <button
        type="button"
        onClick={() => onToggle(sortKey)}
        aria-label={`${label} bo'yicha saralash`}
        className={`flex items-center gap-1 transition-colors hover:text-black dark:hover:text-white ${
          active ? "text-black dark:text-white" : ""
        }`}
      >
        {label}
        <Icon className={`size-3.5 ${active ? "" : "opacity-40"}`} strokeWidth={2} />
      </button>
    </th>
  );
}
