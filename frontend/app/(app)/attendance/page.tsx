"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { useCallback, useMemo, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { Modal } from "@/components/Modal";
import {
  ApiError,
  type AttendanceOut,
  type ChildOut,
  type GroupOut,
  listAttendance,
  listChildren,
  listGroups,
  markAttendance,
  markAttendanceBulk,
} from "@/lib/api";
import { useAutoReload } from "@/lib/useAutoReload";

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

/** "2026-08-05" → "5-avgust". Statistika qaysi kunga tegishli ekanini aytadi. */
function formatDayLabel(iso: string): string {
  const [, month, day] = iso.split("-").map(Number);
  return `${day}-${MONTH_LABELS[month - 1].toLowerCase()}`;
}

export default function AttendancePage() {
  const { user, token, loading } = useAuth();
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [children, setChildren] = useState<ChildOut[]>([]);
  const [records, setRecords] = useState<AttendanceOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [period, setPeriod] = useState(() => currentPeriod());
  // Statistika qaysi kunga tegishli. `null` — hali hech qanday sana
  // bosilmagan, ya'ni quyida bugungi kun (yoki tanlangan oyning oxirgi kuni)
  // o'zi tanlanadi.
  const [statsDate, setStatsDate] = useState<string | null>(null);
  const [groupId, setGroupId] = useState("");
  const [editTarget, setEditTarget] = useState<EditTarget | null>(null);
  const [editStatus, setEditStatus] = useState("present");
  const [editComment, setEditComment] = useState("");
  const [editError, setEditError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [bulkSaving, setBulkSaving] = useState(false);

  // Belgilangan zahoti ekranda ko'rinadigan qatlam.
  //
  // Ilgari har bir belgilash `reload()` chaqirardi: guruhlar, 500 tagacha bola
  // va BUTUN OYLIK davomat qaytadan so'ralardi — 23 bolali guruhni belgilash
  // 23 marta shu yukni ko'tarardi. Katakcha esa javob kelgunicha o'zgarmasdi,
  // ya'ni telefonda har bosishdan keyin kutish kerak edi.
  //
  // Endi ekran darhol o'zgaradi, so'rov fonda ketadi, xato bo'lsa qaytariladi.
  const [localMarks, setLocalMarks] = useState<Record<string, string>>({});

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

  const ownGroup = useMemo(
    () => (isTeacher && user ? groups.find((g) => g.teacher_id === user.id) : undefined),
    [isTeacher, user, groups]
  );

  // Tarbiyachiga o'z guruhi avtomatik tanlanadi. Ilgari bu effektda edi va
  // ortiqcha bir yuklashga sabab bo'lardi: effekt guruhni tanlagach `reload`
  // bog'liqliklari o'zgarib, ma'lumot ikkinchi marta so'ralardi. Render paytida
  // to'g'irlansa, so'rov darhol to'g'ri guruh bilan ketadi.
  if (ownGroup && !groupId) setGroupId(ownGroup.id);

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
      // Statistika shu uch ro'yxatdan hisoblanadi — alohida hisobot so'rovi
      // kerak emas. Ilgari u oylik yig'indini serverdan olardi, ya'ni kun
      // almashtirilganda yana so'rov ketishi kerak bo'lardi.
      const [groupsData, childrenData, attendanceData] = await Promise.all([
        isAdmin ? listGroups(token) : Promise.resolve<GroupOut[]>([]),
        listChildren(token, { groupId: isAdmin ? groupId || undefined : undefined, limit: 500 }),
        listAttendance(token, { dateFrom, dateTo }),
      ]);
      setGroups(groupsData);
      setChildren(childrenData);
      setRecords(attendanceData);
      // Serverdan kelgani endi haqiqat — mahalliy ustma-ust qatlam keraksiz.
      setLocalMarks({});
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, isAdmin, groupId, viewDates]);

  useAutoReload(reload);

  const statusMap = useMemo(() => {
    const map = new Map<string, string>();
    for (const r of records) {
      map.set(`${r.child_id}_${r.date}`, r.status);
    }
    return map;
  }, [records]);

  const statusFor = useCallback(
    (childId: string, iso: string) => {
      const key = `${childId}_${iso}`;
      return localMarks[key] ?? statusMap.get(key);
    },
    [localMarks, statusMap]
  );

  function setLocalMark(key: string, status: string | undefined) {
    setLocalMarks((prev) => {
      const next = { ...prev };
      if (status === undefined) delete next[key];
      else next[key] = status;
      return next;
    });
  }

  // Bosilgan sana boshqa oyda qolib ketmasligi kerak: oy almashtirilganda
  // statistika o'sha oyning ichidagi kunga qaytadi. Joriy oy uchun bu bugun,
  // o'tgan oylar uchun esa oxirgi kun — ya'ni oyning yakuniy holati.
  const activeStatsDate = useMemo(() => {
    if (statsDate && statsDate.startsWith(period)) return statsDate;
    if (todayIso.startsWith(period)) return todayIso;
    return toISODate(viewDates[viewDates.length - 1]);
  }, [statsDate, period, todayIso, viewDates]);

  // "Hammasi keldi" nechta bolaga tegishli ekani tugmada yozilib turadi —
  // tarbiyachi bosishdan oldin nima bo'lishini bilsin.
  const activeChildCount = useMemo(() => children.filter((c) => c.is_active).length, [children]);

  // Guruh nomi faqat u noaniq bo'lganda ko'rsatiladi. Tarbiyachida bitta guruh
  // bor, admin bitta guruhni tanlaganda ham savol tug'ilmaydi — faqat "Barcha
  // guruhlar" holatida ro'yxat aralash bo'lib qoladi.
  const showGroupName = isAdmin && !groupId;

  function groupNameFor(id: string | null) {
    return groups.find((g) => g.id === id)?.name ?? "Guruhsiz";
  }

  // Server tasdiqlagan belgilashlar — qator bir lahza yashil bo'lib o'chadi.
  //
  // Optimistik yangilanish bosilgan zahoti ko'rsatadi, lekin u faqat "bosildi"
  // degani. Saqlanganini ham bilish kerak: aks holda tarmoq uzilib qolsa
  // tarbiyachi buni faqat xato yozuvidan bilardi.
  const [savedKeys, setSavedKeys] = useState<Set<string>>(new Set());

  const flashSaved = useCallback((key: string) => {
    setSavedKeys((prev) => new Set(prev).add(key));
    setTimeout(() => {
      setSavedKeys((prev) => {
        const next = new Set(prev);
        next.delete(key);
        return next;
      });
    }, 1200);
  }, []);

  // Telefondagi kun sarlavhasi uchun: "Dush", "Sesh"...
  const statsDayWeekday = useMemo(() => {
    const [y, m, d] = activeStatsDate.split("-").map(Number);
    return WEEKDAY_LABELS[new Date(y, m - 1, d).getDay()];
  }, [activeStatsDate]);

  // Har guruh uchun o'sha kuni nechta bola kelgani, guruhdagi bolalar soniga
  // nisbatan: "21/23".
  //
  // Maxrajga faqat FAOL bolalar kiradi. Bog'chadan ketgan bola jadvalda hamon
  // ko'rinadi (eski davomati saqlanadi), lekin uni "kelmadi" deb sanash
  // ko'rsatkichni har oy sekin-asta pastga tortardi.
  const dayStats = useMemo(() => {
    const buckets = new Map<
      string,
      { key: string; name: string; present: number; absent: number; unmarked: number; total: number }
    >();
    for (const c of children) {
      if (!c.is_active) continue;
      const key = c.group_id ?? "";
      const name = c.group_id ? (groups.find((g) => g.id === c.group_id)?.name ?? "Guruh") : "Guruhsiz";
      const bucket =
        buckets.get(key) ?? { key, name, present: 0, absent: 0, unmarked: 0, total: 0 };
      bucket.total += 1;
      const status = statusFor(c.id, activeStatsDate);
      // "Sababli" — kelmagan: sabab bor, lekin bola bog'chada yo'q. Ilgari u
      // kelganlar qatorida turib, foizni ko'tarib yuborardi.
      if (status === "present" || status === "late") bucket.present += 1;
      else if (status === "absent" || status === "excused") bucket.absent += 1;
      else bucket.unmarked += 1;
      buckets.set(key, bucket);
    }
    return [...buckets.values()].sort((a, b) => a.name.localeCompare(b.name));
  }, [children, groups, statusFor, activeStatsDate]);

  async function toggleAttendance(childId: string, date: string, currentlyPresent: boolean) {
    if (!token) return;
    const key = `${childId}_${date}`;
    const previous = statusFor(childId, date);
    const next = currentlyPresent ? "absent" : "present";

    setError(null);
    setLocalMark(key, next);
    try {
      await markAttendance(token, { child_id: childId, date, status: next });
      flashSaved(key);
    } catch (err) {
      // Server qabul qilmadi — ekran haqiqatga qaytadi, aks holda tarbiyachi
      // belgilanmagan bolani belgilangan deb o'ylardi.
      setLocalMark(key, previous);
      setError(err instanceof ApiError ? err.message : "Davomat belgilashda xatolik");
    }
  }

  // "Hammasi keldi" — butun guruh bir bosishda.
  //
  // Odatiy hol: deyarli hamma keladi. 23 tani bittalab bosish o'rniga bitta
  // bosish va kelmaganini qaytarib bosish — 23 emas, 1 + 2 harakat.
  async function markAllPresent() {
    if (!token || bulkSaving) return;
    const ids = children.filter((c) => c.is_active).map((c) => c.id);
    if (ids.length === 0) return;

    setError(null);
    setBulkSaving(true);
    setLocalMarks((prev) => {
      const next = { ...prev };
      for (const id of ids) next[`${id}_${activeStatsDate}`] = "present";
      return next;
    });

    try {
      await markAttendanceBulk(token, { child_ids: ids, date: activeStatsDate, status: "present" });
      // 23 ta qatorni birdan yashil qilish ko'zni charchatadi — bitta yozuv
      // yetadi va u o'zi yo'qoladi.
      setNotice(`${ids.length} ta bola "keldi" deb belgilandi`);
      setTimeout(() => setNotice(null), 3000);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Davomat belgilashda xatolik");
      // Server "hammasi yoki hech biri" ishlaydi, ya'ni bu yerda holat
      // noaniq emas — lekin qaysi bola nima bo'lganini taxmin qilgandan
      // ko'ra serverdan qaytadan so'ragan ishonchli.
      await reload();
    } finally {
      setBulkSaving(false);
    }
  }

  // Bir katakni bosganda nima bo'lishi — jadval ham, telefondagi kunlik
  // ro'yxat ham shu yerga keladi. Ikki joyda takrorlansa qoidalar vaqt o'tib
  // bir-biridan ajralib ketardi.
  function handleMarkClick(child: ChildOut, iso: string, present: boolean) {
    if (isAdmin) {
      openEdit({ childId: child.id, childName: `${child.first_name} ${child.last_name}`, date: iso, present });
    } else if (isTeacher && iso === todayIso) {
      toggleAttendance(child.id, iso, present);
    }
  }

  // Kun boshqa oyga o'tsa davr ham birga suriladi, aks holda `activeStatsDate`
  // uni joriy oyga qaytarib tashlardi va tanlov ishlamayotgandek ko'rinardi.
  // Strelkalar ham, kalendar ham shu yerdan o'tadi.
  function selectStatsDay(iso: string) {
    if (!iso) return;
    setStatsDate(iso);
    const nextPeriod = iso.slice(0, 7);
    if (nextPeriod !== period) setPeriod(nextPeriod);
  }

  // Telefonda oy to'ri emas, bitta kun ko'rinadi — kunni shu yerdan surasiz.
  function shiftStatsDay(delta: number) {
    const [y, m, d] = activeStatsDate.split("-").map(Number);
    selectStatsDay(toISODate(new Date(y, m - 1, d + delta)));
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
      // Admin ham butun oyni qaytadan so'ramaydi: izoh serverda saqlanadi,
      // ekranda ko'rinadigan narsa esa holat va u shu yerda ma'lum.
      const key = `${editTarget.childId}_${editTarget.date}`;
      setLocalMark(key, editStatus);
      flashSaved(key);
      setEditTarget(null);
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

  const hint = isAdmin
    ? "Admin sifatida davomatni to'g'ridan-to'g'ri belgilay olmaysiz — katakni bosing, izoh yozib tasdiqlang."
    : isTeacher
      ? "Faqat bugungi kunni belgilashingiz mumkin. O'tgan kunlarni o'zgartirish uchun adminga murojaat qiling."
      : "Bu jadval faqat ko'rish uchun — o'zgartirish tarbiyachi yoki admin tomonidan amalga oshiriladi.";

  return (
    <>
      {error && (
        <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-[var(--color-danger)] dark:bg-red-950">
          {error}
        </p>
      )}
      {notice && (
        <p className="mb-4 rounded-lg bg-emerald-50 px-4 py-2 text-sm text-emerald-700 dark:bg-emerald-950 dark:text-emerald-400">
          {notice}
        </p>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 pb-4">
        <div>
          <h1 className="text-2xl font-medium text-black dark:text-white">
            {isAdmin || isTeacher ? "Davomat jadvali" : "Farzandim davomati"}
          </h1>
          <p className="mt-1 text-sm text-[var(--color-muted)]">
            {MONTH_LABELS[monthStart.getMonth()]} {monthStart.getFullYear()}
          </p>
        </div>
      </div>

      <div className="mb-4 flex flex-wrap items-center gap-2">
        {isAdmin && (
          <select
            value={groupId}
            onChange={(e) => setGroupId(e.target.value)}
            className="min-w-0 rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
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
          className="min-w-0 rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
        />
        <button
          onClick={() => shiftMonth(-1)}
          className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
        >
          ← Oldingi oy
        </button>
        <button
          onClick={() => shiftMonth(1)}
          className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
        >
          Keyingi oy →
        </button>
      </div>

      {/* Jadvaldan OLDIN turadi. Bir oylik katakcha to'ridan "bugun nechta bola
          keldi" degan javobni ko'z bilan sanab chiqarish kerak edi; javob
          endi birinchi ko'rinadigan narsa. */}
      {isAdmin && (
        <div className="mb-4 rounded-2xl border border-[var(--color-panel-border)] bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="text-base font-medium text-black dark:text-white">Davomat statistikasi</h2>
            {/* Qaysi kun ekani yozilib turishi shart — aks holda raqamlar oylik
                yig'indi deb o'qiladi. Kunni jadvaldagi sanani bosib almashtirasiz. */}
            <p className="text-sm text-[var(--color-muted)]">
              {formatDayLabel(activeStatsDate)}
              {activeStatsDate === todayIso ? " (bugun)" : ""}
            </p>
          </div>
          <div className="mt-4 flex flex-col gap-4">
            {dayStats.map((g) => {
              // Foiz BELGILANGAN bolalardan hisoblanadi, guruhdagi hammadan
              // emas: belgilanmagan bolani "kelmadi" deb sanash tarbiyachi
              // hali ulgurmagani uchun ko'rsatkichni pastga tortardi.
              const marked = g.present + g.absent;
              const rate = marked > 0 ? Math.round((g.present / marked) * 100) : null;
              return (
                <div key={g.key}>
                  <div className="flex items-center justify-between gap-2 text-sm">
                    <span className="font-medium text-black dark:text-zinc-100">{g.name}</span>
                    <span className="text-[var(--color-muted)]">
                      {g.present}/{marked} keldi &middot;{" "}
                      <span className="font-medium text-black dark:text-zinc-200">
                        {rate === null ? "—" : `${rate}%`}
                      </span>
                    </span>
                  </div>
                  <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-[var(--color-panel)] dark:bg-zinc-800">
                    <div
                      className="h-full rounded-full bg-[var(--color-success)] transition-all"
                      style={{ width: `${rate ?? 0}%` }}
                    />
                  </div>
                  {/* To'liq bo'lmagan rasm to'liq bo'lib o'qilmasligi kerak:
                      23 boladan 10 tasi belgilangan kun "100%" bo'lib
                      ko'rinardi va qolgan 13 tasi hech qayerda aytilmasdi. */}
                  <p className="mt-1 text-xs text-[var(--color-muted)]">
                    {g.total} ta boladan
                    {g.unmarked > 0 ? ` ${g.unmarked} tasi hali belgilanmagan` : " hammasi belgilangan"}
                  </p>
                </div>
              );
            })}
            {dayStats.length === 0 && (
              <p className="py-4 text-center text-sm text-[var(--color-muted)]">Hozircha faol bola yo&apos;q</p>
            )}
          </div>
        </div>
      )}

      <p className="mb-4 rounded-lg bg-[var(--color-panel)] px-3 py-2 text-xs text-[var(--color-muted)] dark:bg-zinc-900">
        {hint}
      </p>

      {/* Faqat tarbiyachiga va faqat bugunga.
          Admin uchun ataylab yo'q: adminning har bir o'zgartirishi izoh talab
          qiladi (backenddagi qoida), ommaviy tugma esa uni chetlab o'tardi. */}
      {isTeacher && activeStatsDate === todayIso && activeChildCount > 0 && (
        <button
          type="button"
          onClick={markAllPresent}
          disabled={bulkSaving}
          className="mb-4 w-full rounded-xl border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-3 font-medium text-white hover:brightness-110 disabled:opacity-50 sm:w-auto"
        >
          {bulkSaving ? "Belgilanmoqda..." : `Hammasi keldi (${activeChildCount} ta)`}
        </button>
      )}

      {/* TELEFON — bitta kun, bitta ro'yxat.
          Oy to'rida 31 ta ustun bor va telefonda tarbiyachi bugungi ustunni
          topgunicha ekranni yon tomonga surib chiqishi kerak edi. Aslida unga
          faqat bugun kerak: belgilash qoidasi ham shundan iborat. Shuning
          uchun kichik ekranda jadval umuman ko'rsatilmaydi. */}
      <div className="md:hidden">
        <div className="mb-3 flex items-center justify-between gap-2 rounded-xl border border-[var(--color-panel-border)] bg-white px-2 py-2 dark:border-zinc-800 dark:bg-zinc-950">
          {/* 44px — barmoq uchun eng kichik ishonchli nishon. Ilgari bu yerda
              `‹` belgisi turardi: u shrift belgisi bo'lgani uchun shkala
              kichrayganda u ham kichrayib ketdi va tegib bo'lmay qoldi.
              Ikonka shriftdan mustaqil. */}
          <button
            type="button"
            onClick={() => shiftStatsDay(-1)}
            aria-label="Oldingi kun"
            className="flex size-11 shrink-0 items-center justify-center rounded-lg text-zinc-700 hover:bg-zinc-100 dark:text-zinc-300 dark:hover:bg-zinc-900"
          >
            <ChevronLeft className="size-6" strokeWidth={2} />
          </button>
          {/* Sanaga bosilsa kalendar ochiladi.
              Kalendar — ustidagi ko'rinmas `input[type=date]`. `showPicker()`
              ishlatilmadi: u eski iOS Safari'da yo'q va tugma jimgina
              ishlamay qolardi. Ko'rinmas input esa hamma joyda o'z tanlagichini
              ochadi, chunki brauzer uni oddiy sana maydoni deb biladi. */}
          <div className="relative flex-1 text-center">
            <p className="font-medium text-black dark:text-zinc-100">
              {formatDayLabel(activeStatsDate)}
              {activeStatsDate === todayIso ? " (bugun)" : ""}
            </p>
            <p className="text-xs text-[var(--color-muted)]">{statsDayWeekday}</p>
            <input
              type="date"
              value={activeStatsDate}
              onChange={(e) => selectStatsDay(e.target.value)}
              aria-label="Kunni kalendardan tanlash"
              className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
            />
          </div>
          <button
            type="button"
            onClick={() => shiftStatsDay(1)}
            aria-label="Keyingi kun"
            className="flex size-11 shrink-0 items-center justify-center rounded-lg text-zinc-700 hover:bg-zinc-100 dark:text-zinc-300 dark:hover:bg-zinc-900"
          >
            <ChevronRight className="size-6" strokeWidth={2} />
          </button>
        </div>

        <ul className="overflow-hidden rounded-2xl border border-[var(--color-panel-border)] dark:border-zinc-800">
          {children.map((c) => {
            const status = statusFor(c.id, activeStatsDate);
            const present = status === "present" || status === "late" || status === "excused";
            const clickable = isAdmin || (isTeacher && activeStatsDate === todayIso);
            return (
              <li key={c.id} className="border-b border-[var(--color-panel-border)] last:border-0 dark:border-zinc-900">
                {/* Butun qator bosiladi. Telefonda 16px li katakchani barmoq
                    bilan urib bo'lmasdi — endi nishon qatorning o'zi. */}
                <button
                  type="button"
                  disabled={!clickable}
                  onClick={() => handleMarkClick(c, activeStatsDate, present)}
                  className={`flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors duration-500 disabled:cursor-default ${
                    savedKeys.has(`${c.id}_${activeStatsDate}`) ? "bg-[var(--color-success)]/10" : ""
                  }`}
                >
                  <span>
                    <span className="block text-black dark:text-zinc-100">
                      {c.first_name} {c.last_name}
                    </span>
                    {/* Guruh faqat u noaniq bo'lganda: admin "Barcha guruhlar" ni
                        tanlaganda ro'yxatda bir necha guruh aralashib turadi va
                        kim qayerdan ekani ko'rinmasdi. */}
                    {showGroupName && (
                      <span className="block text-xs text-[var(--color-muted)]">{groupNameFor(c.group_id)}</span>
                    )}
                  </span>
                  <span
                    className={`shrink-0 rounded-full px-3 py-1 text-xs font-medium ${
                      present
                        ? "bg-[var(--color-success)]/10 text-[var(--color-success)]"
                        : "bg-[var(--color-panel)] text-[var(--color-muted)] dark:bg-zinc-900"
                    } ${clickable ? "" : "opacity-60"}`}
                  >
                    {present ? "Keldi" : "Kelmadi"}
                  </span>
                </button>
              </li>
            );
          })}
          {children.length === 0 && (
            <li className="px-4 py-6 text-center text-[var(--color-muted)]">
              {isAdmin || isTeacher ? "Hozircha bolalar yo'q" : "Farzandingiz topilmadi"}
            </li>
          )}
        </ul>
      </div>

      {/* KOMPYUTER — butun oy bir ekranda. */}
      <div className="hidden overflow-hidden rounded-2xl border border-[var(--color-panel-border)] md:block dark:border-zinc-800">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-[var(--color-panel-border)] text-[var(--color-muted)] dark:border-zinc-800">
                <th className="sticky left-0 z-10 bg-white px-4 py-2 font-normal dark:bg-zinc-950">Ism familya</th>
                {viewDates.map((d, i) => {
                  const iso = toISODate(d);
                  const selected = isAdmin && iso === activeStatsDate;
                  const label = (
                    <>
                      <div className="text-xs">{WEEKDAY_LABELS[d.getDay()]}</div>
                      <div className="text-xs text-[var(--color-muted)]">{d.getDate()}</div>
                    </>
                  );
                  return (
                    <th
                      key={i}
                      className={`px-1.5 py-2 text-center font-normal ${
                        selected ? "bg-[var(--color-panel)] dark:bg-zinc-900" : ""
                      }`}
                    >
                      {isAdmin ? (
                        <button
                          type="button"
                          onClick={() => setStatsDate(iso)}
                          title="Statistikani shu kunga o'tkazish"
                          className="w-full cursor-pointer rounded px-1 py-0.5 hover:bg-zinc-100 dark:hover:bg-zinc-800"
                        >
                          {label}
                        </button>
                      ) : (
                        label
                      )}
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody>
              {children.map((c) => (
                <tr
                  key={c.id}
                  className="border-b border-[var(--color-panel-border)] last:border-0 transition-colors hover:bg-zinc-50 dark:border-zinc-900 dark:hover:bg-zinc-900"
                >
                  <td className="sticky left-0 z-10 whitespace-nowrap bg-white px-4 py-3 text-black dark:bg-zinc-950 dark:text-zinc-100">
                    {c.first_name} {c.last_name}
                    {showGroupName && (
                      <span className="block text-xs text-[var(--color-muted)]">{groupNameFor(c.group_id)}</span>
                    )}
                  </td>
                  {viewDates.map((d, i) => {
                    const iso = toISODate(d);
                    const status = statusFor(c.id, iso);
                    const present = status === "present" || status === "late" || status === "excused";
                    const clickable = isAdmin || (isTeacher && iso === todayIso);
                    return (
                      <td
                        key={i}
                        className={`px-1.5 py-3 text-center transition-colors duration-500 ${
                          savedKeys.has(`${c.id}_${iso}`) ? "bg-[var(--color-success)]/10" : ""
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={present}
                          readOnly
                          onClick={(e) => {
                            e.preventDefault();
                            handleMarkClick(c, iso, present);
                          }}
                          className={`h-4 w-4 accent-[var(--color-brand)] ${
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
                  <td colSpan={viewDates.length + 1} className="px-4 py-6 text-center text-[var(--color-muted)]">
                    {isAdmin || isTeacher ? "Hozircha bolalar yo'q" : "Farzandingiz topilmadi"}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <Modal open={editTarget !== null} onClose={() => setEditTarget(null)}>
        <h3 className="text-base font-medium text-black dark:text-white">Davomatni o&apos;zgartirish</h3>
        {editTarget && (
          <p className="mt-1 text-sm text-[var(--color-muted)]">
            {editTarget.childName} · {editTarget.date}
          </p>
        )}

        <div className="mt-4 flex flex-col gap-3">
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setEditStatus("present")}
              className={`flex-1 rounded-lg border px-3 py-1.5 text-sm ${
                editStatus === "present"
                  ? "border-[var(--color-brand-border)] bg-[var(--color-brand)] text-white"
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
                  ? "border-[var(--color-brand-border)] bg-[var(--color-brand)] text-white"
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

          {editError && <p className="text-sm text-[var(--color-danger)]">{editError}</p>}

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
      </Modal>
    </>
  );
}
