"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { useCallback, useMemo, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { CountTabs } from "@/components/CountTabs";
import { Modal } from "@/components/Modal";
import { RowActionsMenu } from "@/components/RowActionsMenu";
import { SortableTh, useSort, useSorted } from "@/components/SortableTable";
import {
  EMPTY_FILTERS,
  TableFilters,
  type TableFilterState,
  matchesFilters,
} from "@/components/TableFilters";
import {
  ApiError,
  FEVER_THRESHOLD,
  MAX_TEMPERATURE,
  MIN_TEMPERATURE,
  type ChildOut,
  type GroupOut,
  type HealthCheckOut,
  type SkinStatus,
  type TemperatureStatus,
  clearHealthCheck,
  listChildren,
  listPresentChildren,
  listGroups,
  listHealthChecks,
  markHealthCheck,
  markHealthCheckBulk,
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

const WEEKDAY_LABELS = ["Yak", "Dush", "Sesh", "Chor", "Pay", "Jum", "Shan"];

type SortKey = "name" | "group" | "skin" | "temperature";

/** Bir katakning ikki tanlovi. Yashil — joyida, qizil — e'tibor talab qiladi. */
const SKIN_OPTIONS: { value: SkinStatus; label: string; good: boolean }[] = [
  { value: "clean", label: "Toza", good: true },
  { value: "issue", label: "Notoza", good: false },
];

/** Kiritilgan matndan haroratni o'qiydi.
 *
 * Vergul ham qabul qilinadi: telefon klaviaturasi tilga qarab `36,6` beradi va
 * ilgari bunday qiymat jimgina rad etilardi. `null` — raqam emas yoki termometr
 * ko'rsatishi mumkin bo'lgan oraliqdan tashqarida (`36.6` o'rniga `366`).
 */
function parseTemperature(text: string): number | null {
  const value = Number(text.trim().replace(",", "."));
  if (!Number.isFinite(value)) return null;
  if (value < MIN_TEMPERATURE || value > MAX_TEMPERATURE) return null;
  return Math.round(value * 10) / 10;
}

function toISODate(d: Date): string {
  const year = d.getFullYear();
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

/** "2026-08-05" → "5-avgust". */
function formatDayLabel(iso: string): string {
  const [, month, day] = iso.split("-").map(Number);
  return `${day}-${MONTH_LABELS[month - 1]}`;
}

/** Bir bolaning bir kundagi holati. `null` — hali tekshirilmagan. */
interface CellState {
  skin: SkinStatus | null;
  /** Termometr ko'rsatgan son, matn ko'rinishida ("36.6"). */
  temperature: string | null;
  temperatureStatus: TemperatureStatus | null;
}

const EMPTY_CELL: CellState = { skin: null, temperature: null, temperatureStatus: null };

/** Serverga yuboriladigan o'zgarish — har safar BITTA ustun.
 *
 * Ikkalasini birga yuborish mumkin edi, lekin hamshira ularni alohida
 * kiritadi va yuborilmagan ustunga tegilmasligi shu yerdan ko'rinib tursin.
 */
type PresenceTab = "present" | "absent" | "all";

type MarkPatch = { skin_status: SkinStatus } | { temperature: string };

/** `null` — bekor qilish. Belgilash bilan bir yo'ldan yuradi, chunki
 * adminda ikkalasi ham izoh talab qiladi. */
type EditAction = MarkPatch | null;

interface EditTarget {
  childId: string;
  childName: string;
  action: EditAction;
  label: string;
}

function describeAction(action: EditAction): string {
  if (action === null) return "Bekor qilish";
  return "skin_status" in action
    ? `Teri: ${action.skin_status === "clean" ? "Toza" : "Notoza"}`
    : `Tana harorati: ${action.temperature}°`;
}

/** O'zgarishni ekrandagi holatga qo'llaydi — server javobini kutmasdan.
 *
 * Harorat holati bu yerda ham hisoblanadi, serverdagi qoida bilan bir xil
 * chegara bo'yicha: aks holda kiritilgan `38.2` javob kelgunicha "normal"
 * rangida turardi. */
function withPatch(state: CellState, patch: MarkPatch): CellState {
  if ("skin_status" in patch) return { ...state, skin: patch.skin_status };
  const value = Number(patch.temperature);
  return {
    ...state,
    temperature: patch.temperature,
    temperatureStatus: value >= FEVER_THRESHOLD ? "high" : "normal",
  };
}

export default function HealthPage() {
  const { user, token, loading } = useAuth();
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [children, setChildren] = useState<ChildOut[]>([]);
  const [records, setRecords] = useState<HealthCheckOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [filters, setFilters] = useState<TableFilterState>(EMPTY_FILTERS);
  const { sort, toggle: toggleSort } = useSort<SortKey>();
  const [bulkSaving, setBulkSaving] = useState(false);

  // O'sha kuni kelgan bolalar. Ko'rik kelmagan bolaga o'tkazilmaydi, ya'ni
  // ro'yxatda ular turishi faqat ishni og'irlashtiradi: 114 tadan 43 tasi
  // kelgan kunda hamshira 71 ta keraksiz qatorni aylanib chiqardi.
  const [presentIds, setPresentIds] = useState<Set<string> | null>(null);
  // Davomat umuman belgilanmagan bo'lsa filtr QO'LLANMAYDI. Ertalab
  // tarbiyachi davomatni qo'yishga ulgurmasligi mumkin va o'shanda hamshira
  // bo'sh ro'yxat oldida qolib, ishlay olmasdi.
  const [attendanceMarked, setAttendanceMarked] = useState(false);
  // Bolalar sahifasidagi "Faol / Nofaol / Barchasi" kabi. Standarti
  // "Kelganlar" — hamshiraning ishi shular bilan. Qolgan ikkitasi kerak
  // bo'lganda: bola kechikib kelib, davomatda hali "yo'q" turgan bo'lishi
  // mumkin.
  const [presenceTab, setPresenceTab] = useState<PresenceTab>("present");

  const todayIso = useMemo(() => toISODate(new Date()), []);
  const [day, setDay] = useState(todayIso);

  // Belgilangan zahoti ekranda ko'rinadigan qatlam — davomat sahifasidagi kabi.
  // Hamshira 150 ta bolani ko'zdan kechiradi va har bosishdan keyin serverni
  // kutib o'tirmasligi kerak; so'rov fonda ketadi, xato bo'lsa qaytariladi.
  const [localMarks, setLocalMarks] = useState<Record<string, CellState>>({});
  const [savedKeys, setSavedKeys] = useState<Set<string>>(new Set());

  const [editTarget, setEditTarget] = useState<EditTarget | null>(null);
  const [editComment, setEditComment] = useState("");
  const [editError, setEditError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const isAdmin = user?.role === "tenant_admin";
  const isNurse = user?.role === "nurse";
  // Tarbiyachi faqat o'qiydi. Ro'yxatning o'zi ham serverda uning guruhi
  // bilan cheklanadi — bu yerda hech narsa filtrlanmaydi.
  const isTeacher = user?.role === "teacher";

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      const [groupsData, childrenData, healthData, presentData] = await Promise.all([
        listGroups(token),
        // Faqat faol bolalar: bog'chadan ketgan bola ertalabki ko'rikka
        // kelmaydi va ro'yxatda turib "tekshirilmagan" bo'lib sanalardi.
        listChildren(token, { isActive: true, limit: 500 }),
        listHealthChecks(token, { dateFrom: day, dateTo: day }),
        listPresentChildren(token, day),
      ]);
      setGroups(groupsData);
      setChildren(childrenData);
      setRecords(healthData);
      setPresentIds(new Set(presentData.child_ids));
      setAttendanceMarked(presentData.marked_total > 0);
      // Serverdan kelgani endi haqiqat — mahalliy qatlam keraksiz.
      setLocalMarks({});
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, day]);

  useAutoReload(reload);

  const serverState = useMemo(() => {
    const map = new Map<string, CellState>();
    for (const r of records) {
      map.set(r.child_id, {
        skin: r.skin_status,
        temperature: r.temperature,
        temperatureStatus: r.temperature_status,
      });
    }
    return map;
  }, [records]);

  const stateFor = useCallback(
    (childId: string): CellState => localMarks[childId] ?? serverState.get(childId) ?? EMPTY_CELL,
    [localMarks, serverState]
  );

  function groupNameFor(groupId: string | null): string {
    return groups.find((g) => g.id === groupId)?.name ?? "Guruhsiz";
  }

  // Davomat umuman belgilanmagan bo'lsa bo'linishning ma'nosi yo'q: hamma
  // "kelmagan" bo'lib chiqardi va hamshira bo'sh ro'yxat oldida qolardi.
  // O'shanda yorliqlar ko'rsatilmaydi va hammasi ochiq turadi.
  const canSplitByPresence = attendanceMarked && presentIds !== null;
  const activeTab: PresenceTab = canSplitByPresence ? presenceTab : "all";

  const presenceCounts = useMemo(() => {
    if (presentIds === null) return { present: 0, absent: 0, all: children.length };
    let present = 0;
    for (const c of children) if (presentIds.has(c.id)) present += 1;
    return { present, absent: children.length - present, all: children.length };
  }, [children, presentIds]);

  const visibleChildren = useMemo(() => {
    if (activeTab === "all" || presentIds === null) return children;
    const wantPresent = activeTab === "present";
    return children.filter((c) => presentIds.has(c.id) === wantPresent);
  }, [children, presentIds, activeTab]);

  const filtered = useMemo(
    () =>
      visibleChildren.filter((c) =>
        matchesFilters(filters, {
          firstName: c.first_name,
          middleName: c.middle_name,
          lastName: c.last_name,
          extra: [c.pinfl],
          groups: [groupNameFor(c.group_id)],
          createdAt: c.created_at,
          birthDate: c.birth_date,
        })
      ),
    // groupNameFor `groups` ga tayanadi, shuning uchun u ham bog'liqlikda turadi.
    [visibleChildren, filters, groups] // eslint-disable-line react-hooks/exhaustive-deps
  );

  const sorted = useSorted(filtered, sort, (c, key) => {
    if (key === "name") return `${c.first_name} ${c.last_name}`;
    if (key === "group") return groupNameFor(c.group_id);
    const state = stateFor(c.id);
    // Harorat son sifatida saralanadi — matn bo'lsa "9.5" "37.0" dan keyin
    // kelardi.
    return key === "skin" ? state.skin : state.temperature === null ? null : Number(state.temperature);
  });

  // Kun holati: nechta bola to'liq ko'rikdan o'tdi va nechtasi e'tibor talab
  // qiladi. Ro'yxatning o'zidan sanaladi — alohida hisobot so'rovi kerak emas.
  const stats = useMemo(() => {
    let done = 0;
    let attention = 0;
    // Ro'yxatda ko'rinayotganlar bo'yicha sanaladi: "43 tadan 40 tasi o'tdi"
    // hamshiraga ish qolganini aytadi, 114 ta esa hech qachon tugamaydigan
    // son bo'lib ko'rinardi — kelmagan bolani ko'rikdan o'tkazib bo'lmaydi.
    for (const c of visibleChildren) {
      const state = stateFor(c.id);
      // "O'tdi" — terisi ham belgilangan, harorati ham o'lchangan. Yarmi
      // to'ldirilgani tugallanmagan ish.
      if (state.skin && state.temperature) done += 1;
      if (state.skin === "issue" || state.temperatureStatus === "high") attention += 1;
    }
    return { done, attention, total: visibleChildren.length };
  }, [visibleChildren, stateFor]);

  const canMark = isNurse && day === todayIso;

  /** Bekor qilish menyusi faqat bekor qiladigan narsa bo'lganda chiqadi.
   *
   * Bo'sh qatorda ham uch nuqta turishi ro'yxatni shovqinga to'ldirardi va
   * bosilganda hech narsa qilmasdi. */
  function clearActionsFor(child: ChildOut) {
    const state = stateFor(child.id);
    const hasSomething = state.skin !== null || state.temperature !== null;
    if (!hasSomething || (!isAdmin && !canMark)) return null;
    return [
      { label: "Bekor qilish", onClick: () => submitAction(child, null), danger: true },
    ];
  }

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

  function setLocalState(childId: string, next: CellState | undefined) {
    setLocalMarks((prev) => {
      const updated = { ...prev };
      if (next === undefined) delete updated[childId];
      else updated[childId] = next;
      return updated;
    });
  }

  function shiftDay(delta: number) {
    const [y, m, d] = day.split("-").map(Number);
    setDay(toISODate(new Date(y, m - 1, d + delta)));
  }

  async function applyMark(child: ChildOut, patch: MarkPatch, comment?: string) {
    if (!token) return;
    const previous = stateFor(child.id);
    // Yuborilmagan ustunga tegilmaydi — teri belgilash haroratni o'chirmasligi
    // kerak, shuning uchun so'rovda faqat o'zgargan ustun ketadi.
    setLocalState(child.id, withPatch(previous, patch));

    setError(null);
    try {
      await markHealthCheck(token, {
        child_id: child.id,
        date: day,
        ...patch,
        ...(comment ? { comment } : {}),
      });
      flashSaved(child.id);
    } catch (err) {
      // Server qabul qilmadi — ekran haqiqatga qaytadi, aks holda hamshira
      // belgilanmagan bolani belgilangan deb o'ylardi.
      setLocalState(child.id, previous);
      setError(err instanceof ApiError ? err.message : "Ko'rikni belgilashda xatolik");
      throw err;
    }
  }

  async function applyClear(child: ChildOut, comment?: string) {
    if (!token) return;
    const previous = stateFor(child.id);
    setLocalState(child.id, EMPTY_CELL);

    setError(null);
    try {
      await clearHealthCheck(token, {
        child_id: child.id,
        date: day,
        ...(comment ? { comment } : {}),
      });
      flashSaved(child.id);
    } catch (err) {
      setLocalState(child.id, previous);
      setError(err instanceof ApiError ? err.message : "Bekor qilishda xatolik");
      throw err;
    }
  }

  /** Belgilash yo'li: hamshira darhol yozadi, admin esa avval izoh yozadi.
   *
   * Bekor qilish ham shu yerdan o'tadi (`action = null`) — adminda u ham
   * izoh talab qiladi va alohida yo'l qurishning ma'nosi yo'q. */
  function submitAction(child: ChildOut, action: EditAction) {
    if (isAdmin) {
      setEditTarget({
        childId: child.id,
        childName: `${child.first_name} ${child.last_name}`,
        action,
        label: describeAction(action),
      });
      setEditComment("");
      setEditError(null);
      return;
    }
    if (!canMark) return;
    const run = action === null ? applyClear(child) : applyMark(child, action);
    run.catch(() => undefined);
  }

  // "Hamma terisi toza" — ro'yxatning yarmi bir bosishda.
  //
  // Odatiy hol: deyarli hammaning terisi toza. 150 tani bittalab bosish
  // o'rniga bitta bosish va istisnolarini qaytarib belgilash.
  //
  // Harorat bu yerda ATAYLAB yo'q: u o'lchangan son va uni butun ro'yxatga bir
  // xil qilib qo'yish o'lchanmagan qiymatni yozib qo'yish bo'lardi.
  async function markAllSkinClean() {
    if (!token || bulkSaving) return;
    const ids = filtered.map((c) => c.id);
    if (ids.length === 0) return;

    setError(null);
    setBulkSaving(true);
    setLocalMarks((prev) => {
      const next = { ...prev };
      for (const id of ids) {
        next[id] = { ...(prev[id] ?? serverState.get(id) ?? EMPTY_CELL), skin: "clean" };
      }
      return next;
    });

    try {
      await markHealthCheckBulk(token, { child_ids: ids, date: day, skin_status: "clean" });
      setNotice(`${ids.length} ta bolaning terisi "toza" deb belgilandi`);
      setTimeout(() => setNotice(null), 3000);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ko'rikni belgilashda xatolik");
      // Server "hammasi yoki hech biri" ishlaydi, lekin qaysi bola nima
      // bo'lganini taxmin qilgandan ko'ra serverdan qaytadan so'ragan ishonchli.
      await reload();
    } finally {
      setBulkSaving(false);
    }
  }

  async function handleSaveEdit() {
    if (!editTarget) return;
    if (!editComment.trim()) {
      setEditError("Izoh kiritish shart");
      return;
    }
    const child = children.find((c) => c.id === editTarget.childId);
    if (!child) return;

    setSaving(true);
    setEditError(null);
    try {
      const comment = editComment.trim();
      if (editTarget.action === null) await applyClear(child, comment);
      else await applyMark(child, editTarget.action, comment);
      setEditTarget(null);
    } catch (err) {
      setEditError(err instanceof ApiError ? err.message : "Saqlashda xatolik");
    } finally {
      setSaving(false);
    }
  }

  if (loading) return null;
  if (!user) return null;

  if (!isAdmin && !isNurse && !isTeacher) {
    return (
      <p className="text-sm text-[var(--color-muted)]">
        Bu bo&apos;lim faqat hamshira, tarbiyachi va bog&apos;cha admin uchun mavjud.
      </p>
    );
  }

  const dayWeekday = (() => {
    const [y, m, d] = day.split("-").map(Number);
    return WEEKDAY_LABELS[new Date(y, m - 1, d).getDay()];
  })();

  const hint = isTeacher
    ? "Bu ro'yxat faqat ko'rish uchun — guruhingizning bugungi ko'rigini hamshira belgilaydi."
    : isAdmin
    ? "Admin sifatida ko'rikni to'g'ridan-to'g'ri belgilay olmaysiz — tugmani bosing, izoh yozib tasdiqlang."
    : day === todayIso
      ? "Terini tugma bilan, haroratni termometr ko'rsatgan son bilan kiriting (masalan 36.6). Deyarli hammaning terisi toza bo'lsa — \"Hamma terisi toza\" tugmasini bosing va istisnolarni qaytarib belgilang."
      : "Faqat bugungi kunni belgilashingiz mumkin. O'tgan kunlarni o'zgartirish uchun adminga murojaat qiling.";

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

      <div className="pb-4">
        <h1 className="text-2xl font-medium text-black dark:text-white">
          {isTeacher ? "Guruhim ko'rigi" : "Ertalabki ko'rik"}
        </h1>
        <p className="mt-1 text-sm text-[var(--color-muted)]">
          {formatDayLabel(day)}
          {day === todayIso ? " (bugun)" : ""} &middot; {dayWeekday}
        </p>
      </div>

      {/* Kun tanlash. Hamshiraga deyarli har doim bugun kerak, lekin kechagi
          ro'yxatni ko'rish ham talab qilinadi — masalan, kasal bola qaytib
          kelganda. */}
      <div className="mb-4 flex items-center gap-2">
        <button
          type="button"
          onClick={() => shiftDay(-1)}
          aria-label="Oldingi kun"
          className="flex size-11 shrink-0 items-center justify-center rounded-lg border border-[var(--color-panel-border)] text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
        >
          <ChevronLeft className="size-5" strokeWidth={2} />
        </button>
        <input
          type="date"
          value={day}
          onChange={(e) => e.target.value && setDay(e.target.value)}
          aria-label="Kunni tanlash"
          className="min-w-0 rounded-lg border border-[var(--color-panel-border)] px-3 py-2 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
        />
        <button
          type="button"
          onClick={() => shiftDay(1)}
          aria-label="Keyingi kun"
          className="flex size-11 shrink-0 items-center justify-center rounded-lg border border-[var(--color-panel-border)] text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
        >
          <ChevronRight className="size-5" strokeWidth={2} />
        </button>
        {day !== todayIso && (
          <button
            type="button"
            onClick={() => setDay(todayIso)}
            className="rounded-lg border border-[var(--color-panel-border)] px-3 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
          >
            Bugun
          </button>
        )}
      </div>

      {/* Kun holati jadvaldan OLDIN turadi: "kim qolib ketdi" degan savolga
          javobni 150 qatorli ro'yxatni ko'zdan kechirib topish kerak edi. */}
      <div className="mb-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <StatCard label="Ko'rikdan o'tdi" value={`${stats.done}/${stats.total}`} />
        <StatCard label="Qolgan" value={String(stats.total - stats.done)} />
        <StatCard
          label="E'tibor talab qiladi"
          value={String(stats.attention)}
          danger={stats.attention > 0}
        />
      </div>

      <p className="mb-4 rounded-lg bg-[var(--color-panel)] px-3 py-2 text-xs text-[var(--color-muted)] dark:bg-zinc-900">
        {hint}
      </p>

      {/* Davomat hali qo'yilmagan ertalab bo'linish ko'rsatilmaydi — aks
          holda hamma "kelmagan" bo'lib chiqib, hamshira bo'sh ro'yxat
          oldida qolardi. */}
      {!attendanceMarked && presentIds !== null && (
        <p className="mb-4 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800 dark:bg-amber-950 dark:text-amber-300">
          Bu kunga davomat hali belgilanmagan, shuning uchun barcha bolalar
          ko&apos;rsatilmoqda.
        </p>
      )}

      {canSplitByPresence && (
        <div className="mb-4">
          <CountTabs
            tabs={[
              {
                key: "present",
                label: "Kelganlar",
                count: presenceCounts.present,
                badgeClassName: "bg-[var(--color-success)]",
              },
              {
                key: "absent",
                label: "Kelmaganlar",
                count: presenceCounts.absent,
                badgeClassName: "bg-[var(--color-danger)]",
              },
              {
                key: "all",
                label: "Barchasi",
                count: presenceCounts.all,
                badgeClassName: "bg-[var(--color-muted)]",
              },
            ]}
            active={activeTab}
            onChange={setPresenceTab}
          />
        </div>
      )}

      {/* Faqat hamshiraga va faqat bugunga.
          Admin uchun ataylab yo'q: adminning har bir o'zgartirishi izoh talab
          qiladi (backenddagi qoida), ommaviy tugma esa uni chetlab o'tardi.

          "Kelmaganlar" va "Barchasi" yorliqlarida ham yo'q: tugma ko'rinib
          turgan ro'yxat bo'yicha ishlaydi va o'sha yerda bosilsa, bog'chaga
          kelmagan bolalarga teri belgisini qo'yib yuborardi — aynan shuning
          uchun bekor qilish kerak bo'lgan xato. */}
      {canMark && filtered.length > 0 && (activeTab === "present" || !canSplitByPresence) && (
        <button
          type="button"
          onClick={markAllSkinClean}
          disabled={bulkSaving}
          className="mb-4 w-full rounded-xl border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-3 font-medium text-white hover:brightness-110 disabled:opacity-50 sm:w-auto"
        >
          {bulkSaving ? "Belgilanmoqda..." : `Hamma terisi toza (${filtered.length} ta)`}
        </button>
      )}

      <div className="overflow-hidden rounded-2xl border border-[var(--color-panel-border)] dark:border-zinc-800">
        <TableFilters
          filters={filters}
          onChange={setFilters}
          groupNames={groups.map((g) => g.name)}
          resultCount={filtered.length}
          searchPlaceholder="Ism, familya yoki PINFIL"
        />

        {/* TELEFON — kartochkalar. Jadvalning to'rt ustuni kichik ekranda
            siqilib, tugmalar barmoq uchun juda kichik bo'lib qolardi. */}
        <ul className="mt-2 md:hidden">
          {sorted.map((c) => {
            const state = stateFor(c.id);
            const clearActions = clearActionsFor(c);
            return (
              <li
                key={c.id}
                className={`border-b border-[var(--color-panel-border)] px-4 py-3 transition-colors duration-500 last:border-0 dark:border-zinc-900 ${
                  savedKeys.has(c.id) ? "bg-[var(--color-success)]/10" : ""
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="text-black dark:text-zinc-100">
                      {c.first_name} {c.last_name}
                    </p>
                    <p className="text-xs text-[var(--color-muted)]">{groupNameFor(c.group_id)}</p>
                  </div>
                  {clearActions && <RowActionsMenu actions={clearActions} />}
                </div>
                <div className="mt-2 flex flex-col gap-2">
                  <StatusPicker
                    title="Teri"
                    options={SKIN_OPTIONS}
                    current={state.skin}
                    disabled={!isAdmin && !canMark}
                    onPick={(value) => submitAction(c, { skin_status: value })}
                  />
                  <TemperatureInput
                    title="Tana harorati"
                    state={state}
                    disabled={!isAdmin && !canMark}
                    onCommit={(value) => submitAction(c, { temperature: value })}
                  />
                </div>
              </li>
            );
          })}
          {sorted.length === 0 && (
            <li className="px-4 py-6 text-center text-[var(--color-muted)]">Bola topilmadi</li>
          )}
        </ul>

        {/* KOMPYUTER — jadval. */}
        <div className="mt-2 hidden overflow-x-auto md:block">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-[var(--color-panel-border)] text-[var(--color-muted)] dark:border-zinc-800">
                <SortableTh label="Ism familya" sortKey="name" sort={sort} onToggle={toggleSort} />
                <SortableTh label="Guruh" sortKey="group" sort={sort} onToggle={toggleSort} />
                <SortableTh label="Teri" sortKey="skin" sort={sort} onToggle={toggleSort} />
                <SortableTh label="Tana harorati" sortKey="temperature" sort={sort} onToggle={toggleSort} />
                <th className="w-12 px-4 py-2" />
              </tr>
            </thead>
            <tbody>
              {sorted.map((c) => {
                const state = stateFor(c.id);
                const clearActions = clearActionsFor(c);
                return (
                  <tr
                    key={c.id}
                    className={`border-b border-[var(--color-panel-border)] transition-colors duration-500 last:border-0 dark:border-zinc-900 ${
                      savedKeys.has(c.id) ? "bg-[var(--color-success)]/10" : "hover:bg-zinc-50 dark:hover:bg-zinc-900"
                    }`}
                  >
                    <td className="whitespace-nowrap px-4 py-3 text-black dark:text-zinc-100">
                      {c.first_name} {c.last_name}
                    </td>
                    <td className="px-4 py-3 text-black dark:text-zinc-100">{groupNameFor(c.group_id)}</td>
                    <td className="px-4 py-3">
                      <StatusPicker
                        options={SKIN_OPTIONS}
                        current={state.skin}
                        disabled={!isAdmin && !canMark}
                        onPick={(value) => submitAction(c, { skin_status: value })}
                      />
                    </td>
                    <td className="px-4 py-3">
                      <TemperatureInput
                        state={state}
                        disabled={!isAdmin && !canMark}
                        onCommit={(value) => submitAction(c, { temperature: value })}
                      />
                    </td>
                    <td className="px-4 py-3 text-right">
                      {clearActions && <RowActionsMenu actions={clearActions} />}
                    </td>
                  </tr>
                );
              })}
              {sorted.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-4 py-6 text-center text-[var(--color-muted)]">
                    Bola topilmadi
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <Modal open={editTarget !== null} onClose={() => setEditTarget(null)}>
        <h3 className="text-base font-medium text-black dark:text-white">Ko&apos;rikni o&apos;zgartirish</h3>
        {editTarget && (
          <p className="mt-1 text-sm text-[var(--color-muted)]">
            {editTarget.childName} &middot; {formatDayLabel(day)} &middot; {editTarget.label}
          </p>
        )}

        <div className="mt-4 flex flex-col gap-3">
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

function StatCard({ label, value, danger }: { label: string; value: string; danger?: boolean }) {
  return (
    <div className="rounded-2xl border border-[var(--color-panel-border)] bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950">
      <p className="text-sm text-[var(--color-muted)]">{label}</p>
      <p
        className={`mt-1 text-2xl font-medium ${
          danger ? "text-[var(--color-danger)]" : "text-black dark:text-white"
        }`}
      >
        {value}
      </p>
    </div>
  );
}

/** Ikki tanlovli katak: "Toza / Notoza".
 *
 * Ataylab ikkita alohida tugma, bitta almashtirgich emas: almashtirgichda
 * "hali tekshirilmagan" va "tekshirildi, hammasi joyida" bir xil ko'rinardi va
 * hamshira qaysi bolani o'tkazib yuborganini bilmasdi.
 */
function StatusPicker<T extends string>({
  title,
  options,
  current,
  disabled,
  onPick,
}: {
  title?: string;
  options: { value: T; label: string; good: boolean }[];
  current: T | null;
  disabled?: boolean;
  onPick: (value: T) => void;
}) {
  return (
    <div className="flex items-center gap-2">
      {title && <span className="w-28 shrink-0 text-xs text-[var(--color-muted)]">{title}</span>}
      <div className="flex gap-1.5">
        {options.map((option) => {
          const selected = current === option.value;
          const selectedClass = option.good
            ? "border-[var(--color-success)] bg-[var(--color-success)]/10 text-[var(--color-success)]"
            : "border-[var(--color-danger)] bg-[var(--color-danger)]/10 text-[var(--color-danger)]";
          return (
            <button
              key={option.value}
              type="button"
              disabled={disabled}
              onClick={() => onPick(option.value)}
              className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors disabled:cursor-default disabled:opacity-60 ${
                selected
                  ? selectedClass
                  : "border-[var(--color-panel-border)] text-[var(--color-muted)] hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-900"
              }`}
            >
              {option.label}
            </button>
          );
        })}
      </div>
    </div>
  );
}

/** Termometr ko'rsatgan sonni kiritish katagi.
 *
 * Yozilayotgan matn shu yerda turadi, yuqorida emas: har bosilgan harf butun
 * ro'yxatni qayta chizib yuborardi va 150 qatorli jadvalda terish sezilarli
 * darajada kechikardi.
 *
 * Saqlash `blur` va `Enter` da bo'ladi — har harfda emas. "36" ni yozib
 * o'tishda u vaqtincha yaroqli son bo'lib ko'rinadi va darhol yuborilsa,
 * hamshira `36.6` ni yozib bo'lgunicha bazaga `36` tushib ketardi.
 */
function TemperatureInput({
  title,
  state,
  disabled,
  onCommit,
}: {
  title?: string;
  state: CellState;
  disabled?: boolean;
  onCommit: (value: string) => void;
}) {
  const [text, setText] = useState<string | null>(null);
  const saved = state.temperature ?? "";
  // Tahrirlanayotgan bo'lsa o'sha matn, aks holda serverdagi qiymat. Shu
  // tartib muhim: fondagi yangilanish terilayotgan raqamni bosib ketmasin.
  const shown = text ?? saved;
  const invalid = shown.trim() !== "" && parseTemperature(shown) === null;

  function commit() {
    const value = parseTemperature(shown);
    setText(null);
    // O'zgarmagan qiymat qayta yuborilmaydi — shunchaki katakni bosib
    // chiqish 150 ta keraksiz so'rov yasardi.
    if (value !== null && value.toFixed(1) !== saved) onCommit(value.toFixed(1));
  }

  const tone = !state.temperature
    ? "border-[var(--color-panel-border)] dark:border-zinc-700"
    : state.temperatureStatus === "high"
      ? "border-[var(--color-danger)] bg-[var(--color-danger)]/10 text-[var(--color-danger)]"
      : "border-[var(--color-success)] bg-[var(--color-success)]/10 text-[var(--color-success)]";

  return (
    <div className="flex items-center gap-2">
      {title && <span className="w-28 shrink-0 text-xs text-[var(--color-muted)]">{title}</span>}
      <div className="flex items-center gap-1.5">
        <input
          // `text` + `inputMode`, `number` emas: `number` da telefonda g'ildirak
          // bilan tasodifan qiymat o'zgaradi va vergulli kiritish brauzerga
          // qarab jimgina bo'sh satrga aylanadi.
          type="text"
          inputMode="decimal"
          disabled={disabled}
          value={shown}
          placeholder="36.6"
          aria-label="Tana harorati"
          aria-invalid={invalid}
          onChange={(e) => setText(e.target.value)}
          onBlur={commit}
          onKeyDown={(e) => {
            if (e.key === "Enter") e.currentTarget.blur();
            if (e.key === "Escape") setText(null);
          }}
          className={`w-20 rounded-lg border px-2.5 py-1 text-center text-sm font-medium outline-none transition-colors focus:border-[var(--color-brand)] disabled:cursor-default disabled:opacity-60 dark:bg-zinc-900 ${
            invalid ? "border-[var(--color-danger)] text-[var(--color-danger)]" : tone
          }`}
        />
        {invalid && (
          <span className="text-xs text-[var(--color-danger)]">
            {MIN_TEMPERATURE}–{MAX_TEMPERATURE}
          </span>
        )}
      </div>
    </div>
  );
}
