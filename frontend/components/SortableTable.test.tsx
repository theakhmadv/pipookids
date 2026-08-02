/**
 * Saralash mantiqi bolalar, xodimlar, ota-onalar, guruhlar va invoyslar
 * jadvallarida bir xil ishlatiladi — ya'ni bu yerdagi xato bir joyda emas,
 * beshta sahifada bir vaqtda chiqadi.
 */

import { act, renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { type SortValue, useSort, useSorted } from "@/components/SortableTable";

type Row = { name: string; count: number | null; group: string | null };

const ROWS: Row[] = [
  { name: "Zulfiya", count: 3, group: null },
  { name: "Anvar", count: 10, group: "Kichik" },
  { name: "Malika", count: null, group: "Katta" },
  { name: "Bobur", count: 2, group: "" },
];

const valueOf = (row: Row, key: "name" | "count" | "group"): SortValue => row[key];

function sortedNames(sort: Parameters<typeof useSorted<Row, "name" | "count" | "group">>[1]) {
  const { result } = renderHook(() => useSorted(ROWS, sort, valueOf));
  return result.current.map((row) => row.name);
}

describe("useSort — ustunni bosish tartibi", () => {
  it("uch bosishda o'sish → kamayish → saralashsiz holatga qaytadi", () => {
    const { result } = renderHook(() => useSort<"name">());

    expect(result.current.sort).toEqual({ key: null, direction: "asc" });

    act(() => result.current.toggle("name"));
    expect(result.current.sort).toEqual({ key: "name", direction: "asc" });

    act(() => result.current.toggle("name"));
    expect(result.current.sort).toEqual({ key: "name", direction: "desc" });

    act(() => result.current.toggle("name"));
    expect(result.current.sort).toEqual({ key: null, direction: "asc" });
  });

  it("boshqa ustunga o'tganda o'sishdan boshlaydi", () => {
    const { result } = renderHook(() => useSort<"name" | "count">());

    act(() => result.current.toggle("name"));
    act(() => result.current.toggle("name")); // desc
    act(() => result.current.toggle("count"));

    expect(result.current.sort).toEqual({ key: "count", direction: "asc" });
  });
});

describe("useSorted — qiymatlar tartibi", () => {
  it("saralash tanlanmagan bo'lsa ro'yxatni o'zgartirmaydi", () => {
    expect(sortedNames({ key: null, direction: "asc" })).toEqual([
      "Zulfiya",
      "Anvar",
      "Malika",
      "Bobur",
    ]);
  });

  it("sonlarni matn sifatida emas, son sifatida solishtiradi", () => {
    // Matn bo'lib solishtirilsa "10" < "2" chiqib qolardi.
    expect(sortedNames({ key: "count", direction: "asc" })).toEqual([
      "Bobur",
      "Zulfiya",
      "Anvar",
      "Malika", // null — oxirida
    ]);
  });

  it("bo'sh qiymatlar kamayish tartibida ham oxirida qoladi", () => {
    // Aks holda ro'yxat boshini chiziqchalar egallab olardi: guruhsiz bola yoki
    // telefonsiz xodim eng yuqorida turardi.
    const desc = sortedNames({ key: "count", direction: "desc" });
    expect(desc).toEqual(["Anvar", "Zulfiya", "Bobur", "Malika"]);
    expect(desc[desc.length - 1]).toBe("Malika");
  });

  it("bo'sh satrni ham bo'sh deb hisoblaydi", () => {
    // Bobur ning guruhi "" — null bilan bir xil muomala qilinishi kerak.
    const asc = sortedNames({ key: "group", direction: "asc" });
    expect(asc.slice(0, 2)).toEqual(["Malika", "Anvar"]);
    expect(asc.slice(2).sort()).toEqual(["Bobur", "Zulfiya"]);
  });

  it("o'zbek alifbosi tartibida saralaydi — oʻ, gʻ, sh harflari z dan keyin", () => {
    // O'zbek lotin alifbosi: ... x y z oʻ gʻ sh ch ng
    // Ya'ni "G'ani" — "Gulnora" dan keyin emas, butun ro'yxatning oxirida.
    // `localeCompare(..., "uz")` shuni biladi; ingliz tartibida esa G'ani
    // Gulnora dan oldin turib qolardi. Kimdir buni "xato" deb "en" ga
    // o'zgartirmasligi uchun shu yerda qayd etiladi.
    const rows = [
      { name: "Yulduz" },
      { name: "O'ktam" },
      { name: "Aziza" },
      { name: "Gulnora" },
      { name: "G'ani" },
      { name: "Zilola" },
    ];
    const { result } = renderHook(() =>
      useSorted(rows, { key: "name" as const, direction: "asc" }, (row) => row.name)
    );

    expect(result.current.map((r) => r.name)).toEqual([
      "Aziza",
      "Gulnora",
      "Yulduz",
      "Zilola",
      "O'ktam",
      "G'ani",
    ]);
  });

  it("asl ro'yxatni o'zgartirmaydi", () => {
    // Sahifalar `rows` ni boshqa joyda ham ishlatadi — joyida saralash
    // kutilmagan tartib o'zgarishlariga olib kelardi.
    const before = ROWS.map((row) => row.name);
    sortedNames({ key: "name", direction: "desc" });
    expect(ROWS.map((row) => row.name)).toEqual(before);
  });
});
