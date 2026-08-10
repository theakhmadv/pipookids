"use client";

import { ChevronLeft, ChevronRight, RefreshCw } from "lucide-react";
import { useCallback, useMemo, useRef, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import {
  ApiError,
  type AttendanceDiffOut,
  type AttendanceDiffRow,
  type DiffKind,
  getAttendanceDiff,
  syncNodavlat,
} from "@/lib/api";

/** Sinxronlash fonda ketadi, shuning uchun sahifa uni kuzatib turadi.
 *
 * Oraliq katta emas: bir kunni olish odatda o'nlab soniya davom etadi va
 * har uch soniyada bir marta so'rash o'z serverimizga sezilarli yuk emas —
 * davlat tizimiga esa bu so'rovlar umuman bormaydi. */
const POLL_INTERVAL_MS = 3000;
/** Kutishning chegarasi. Serverdagi belgi 15 daqiqada o'zi so'nadi, lekin
 * odam ekranga bunchalik qaramaydi: besh daqiqadan keyin kutishdan ma'no
 * yo'q va nima bo'lgani baribir sahifani qayta ochganda ko'rinadi. */
const POLL_TIMEOUT_MS = 5 * 60 * 1000;

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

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

const LOCAL_STATUS_LABELS: Record<string, string> = {
  present: "Keldi",
  late: "Kech qoldi",
  absent: "Kelmadi",
  excused: "Sababli",
};

const REMOTE_STATUS_LABELS: Record<string, string> = {
  present: "Keldi",
  absent: "Kelmadi",
};

/** Har bir farq turi nimani anglatishi va nima qilish kerakligi.
 *
 * Toifa nomining o'zi hech narsa aytmaydi ("not_marked" — kimga, nima qilish
 * kerak?), shuning uchun har biriga bitta jumlalik izoh biriktirilgan. Admin
 * ro'yxatni ko'rib chiqqanda o'ylab o'tirmasligi kerak.
 */
const DIFF_INFO: Record<DiffKind, { title: string; hint: string; tone: "warn" | "info" }> = {
  status_mismatch: {
    title: "Holat mos kelmadi",
    hint: "Ikkala tizimda ham belgilangan, lekin boshqacha. Qaysi biri to'g'ri ekanini aniqlang.",
    tone: "warn",
  },
  not_marked: {
    title: "Biz belgilamaganmiz",
    hint: "Davlat tizimida yozuv bor, bizda yo'q — tarbiyachi o'sha kuni belgilamagan.",
    tone: "warn",
  },
  missing_remote: {
    title: "Davlat tizimida yo'q",
    hint: "Bizda bor, u yerdagi ro'yxatda yo'q. Bola u yerga kiritilmagan bo'lishi mumkin.",
    tone: "warn",
  },
  unknown_child: {
    title: "Bizda yo'q",
    hint: "Davlat tizimida bor, bizda bunday PINFL topilmadi. Bolani qo'shish kerak.",
    tone: "warn",
  },
  dismissed: {
    title: "Chiqarilgan",
    hint: "Bola davlat tizimidan chiqarilgan, shuning uchun u yerda har doim “kelmadi”. Bizda hali faol.",
    tone: "info",
  },
  no_pinfl: {
    title: "PINFL kiritilmagan",
    hint: "PINFL’siz bolani solishtirib bo’lmaydi — uni bolalar bo’limida to’ldiring.",
    tone: "info",
  },
};

const KIND_ORDER: DiffKind[] = [
  "status_mismatch",
  "not_marked",
  "unknown_child",
  "missing_remote",
  "dismissed",
  "no_pinfl",
];

function toISODate(d: Date): string {
  const year = d.getFullYear();
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

/** "2026-08-05" → "5-avgust" */
function formatDayLabel(iso: string): string {
  const [, month, day] = iso.split("-");
  return `${Number(day)}-${MONTH_LABELS[Number(month) - 1]}`;
}

function formatSyncedAt(value: string): string {
  return new Date(value).toLocaleString("uz-UZ", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function shiftDay(iso: string, delta: number): string {
  const d = new Date(`${iso}T00:00:00`);
  d.setDate(d.getDate() + delta);
  return toISODate(d);
}

export default function NodavlatPage() {
  const { user, loading, token } = useAuth();
  const todayIso = useMemo(() => toISODate(new Date()), []);

  const [date, setDate] = useState(todayIso);
  const [result, setResult] = useState<AttendanceDiffOut | null>(null);
  // Natija qaysi sana uchun olingani. Sana o'zgarganda eski natija ekranda
  // qolib ketmasligi kerak — u boshqa kunga tegishli bo'lardi.
  const [resultDate, setResultDate] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [waitingForSync, setWaitingForSync] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Har yangi yurish oldingisini bekor qiladi. Bunisiz sana almashtirilganda
  // eski kunning kuzatuv sikli fonda aylanaverar va tugagach ekranni boshqa
  // kunning natijasi bilan almashtirib qo'yardi.
  const runIdRef = useRef(0);

  const isToday = date === todayIso;

  const compare = useCallback(
    async (forDate: string, { fetchRemote }: { fetchRemote: boolean }) => {
      if (!token) return;
      const runId = ++runIdRef.current;
      setBusy(true);
      setError(null);
      try {
        // Tashqi tizimga faqat shu yerda boriladi — va so'rov natijani
        // kutmaydi, faqat ishni boshlaydi.
        //
        // Boshlash sinsa ham to'xtamaymiz: eski nusxa bo'lsa, uni ko'rsatgan
        // ma'qul. "Yangilab bo'lmadi" — "hech narsa yo'q" degani emas.
        let startError: string | null = null;
        if (fetchRemote) {
          try {
            await syncNodavlat(token, forDate);
            setWaitingForSync(true);
          } catch (err) {
            startError =
              err instanceof ApiError ? err.message : "Davlat tizimiga ulanib bo'lmadi";
          }
        }

        let data = await getAttendanceDiff(token, forDate);
        const deadline = Date.now() + POLL_TIMEOUT_MS;
        while (data.sync_state === "running" && Date.now() < deadline) {
          await sleep(POLL_INTERVAL_MS);
          if (runIdRef.current !== runId) return;
          data = await getAttendanceDiff(token, forDate);
        }

        if (runIdRef.current !== runId) return;
        setResult(data);
        setResultDate(forDate);

        // Fon vazifasi qulagan bo'lsa, sababi shu yerda keladi. Uni
        // ko'rsatmasak, ekranda "nusxa yo'q" turardi va nima uchun ekani
        // hech qayerdan bilinmasdi.
        if (startError) {
          setError(`Davlat tizimidan yangilab bo'lmadi: ${startError}`);
        } else if (data.sync_error) {
          setError(`Davlat tizimidan yangilab bo'lmadi: ${data.sync_error}`);
        } else if (data.sync_state === "running") {
          setError(
            "Davlat tizimidan olish hali tugamadi. Sahifani birozdan keyin qayta oching."
          );
        }
      } catch (err) {
        if (runIdRef.current !== runId) return;
        setError(err instanceof ApiError ? err.message : "Solishtirishda xatolik yuz berdi");
        setResult(null);
        setResultDate(null);
      } finally {
        if (runIdRef.current === runId) {
          setBusy(false);
          setWaitingForSync(false);
        }
      }
    },
    [token]
  );

  function selectDate(next: string) {
    if (!next) return;
    runIdRef.current += 1;
    setDate(next);
    setResult(null);
    setResultDate(null);
    setError(null);
    setBusy(false);
    setWaitingForSync(false);
  }

  if (loading || !user) return null;

  const shown = resultDate === date ? result : null;
  const grouped = KIND_ORDER.map((kind) => ({
    kind,
    rows: (shown?.rows ?? []).filter((row) => row.kind === kind),
  })).filter((group) => group.rows.length > 0);

  return (
    <>
      <div className="pb-4">
        <h1 className="text-2xl font-medium text-black dark:text-white">Davlat tizimi</h1>
        <p className="mt-1 text-sm text-[var(--color-muted)]">
          nodavlat-bogcha.uz dagi davomat bizniki bilan solishtiriladi. Bolalar PINFL bo&apos;yicha
          juftlanadi.
        </p>
      </div>

      <div className="mb-4 rounded-2xl border border-[var(--color-panel-border)] bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => selectDate(shiftDay(date, -1))}
            aria-label="Oldingi kun"
            className="flex size-11 shrink-0 items-center justify-center rounded-lg text-zinc-700 hover:bg-zinc-100 dark:text-zinc-300 dark:hover:bg-zinc-900"
          >
            <ChevronLeft className="size-6" strokeWidth={2} />
          </button>

          {/* Sana maydoni ko'rinmas holda ustiga qo'yiladi: butun sohani bosish
              kalendarni ochadi, chunki brauzer uni oddiy sana maydoni deb biladi. */}
          <div className="relative flex-1 text-center">
            <p className="font-medium text-black dark:text-zinc-100">
              {formatDayLabel(date)}
              {isToday ? " (bugun)" : ""}
            </p>
            <input
              type="date"
              value={date}
              max={todayIso}
              onChange={(e) => selectDate(e.target.value)}
              aria-label="Kunni kalendardan tanlash"
              className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
            />
          </div>

          <button
            type="button"
            onClick={() => selectDate(shiftDay(date, 1))}
            disabled={isToday}
            aria-label="Keyingi kun"
            className="flex size-11 shrink-0 items-center justify-center rounded-lg text-zinc-700 hover:bg-zinc-100 disabled:opacity-30 dark:text-zinc-300 dark:hover:bg-zinc-900"
          >
            <ChevronRight className="size-6" strokeWidth={2} />
          </button>
        </div>

        <button
          type="button"
          onClick={() => compare(date, { fetchRemote: isToday })}
          disabled={busy}
          className="mt-4 flex w-full items-center justify-center gap-2 rounded-lg bg-black px-4 py-3 text-sm font-medium text-white hover:bg-zinc-800 disabled:opacity-50 dark:bg-white dark:text-black dark:hover:bg-zinc-200"
        >
          {busy && <RefreshCw className="size-4 animate-spin" strokeWidth={2} />}
          {!busy
            ? "Davomatni solishtirish"
            : waitingForSync
              ? "Davlat tizimidan olinmoqda..."
              : "Solishtirilmoqda..."}
        </button>

        <p className="mt-2 text-center text-xs text-[var(--color-muted)]">
          {waitingForSync
            ? "Bu bir necha o'n soniya davom etishi mumkin — sahifani yopmang."
            : isToday
              ? "Bugungi kun uchun davlat tizimidan yangi ma'lumot olinadi."
              : "O'tgan kunlar o'z bazamizdan olinadi — davlat tizimiga so'rov yuborilmaydi."}
        </p>
      </div>

      {error && (
        <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
          {error}
        </p>
      )}

      {shown && (
        <>
          <div className="mb-4 rounded-2xl border border-[var(--color-panel-border)] bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950">
            <div className="flex flex-wrap gap-x-8 gap-y-2 text-sm">
              <span className="text-[var(--color-muted)]">
                Solishtirildi: <span className="font-medium text-black dark:text-white">{shown.compared}</span>
              </span>
              <span className="text-[var(--color-muted)]">
                Mos keldi: <span className="font-medium text-black dark:text-white">{shown.matched}</span>
              </span>
              <span className="text-[var(--color-muted)]">
                Farq: <span className="font-medium text-black dark:text-white">{shown.rows.length}</span>
              </span>
            </div>
            <p className="mt-2 text-xs text-[var(--color-muted)]">
              {shown.synced_at
                ? `Davlat tizimidan olingan: ${formatSyncedAt(shown.synced_at)}`
                : "Bu kun uchun nusxa yo'q — davlat tizimidan hali olinmagan."}
            </p>
          </div>

          {/* Nusxa yo'qligi bilan "farq yo'q" bir xil ko'rinmasligi kerak:
              birinchisida solishtirish umuman bo'lmagan. */}
          {!shown.synced_at ? (
            <div>
              <p className="text-sm text-[var(--color-muted)]">
                Bu kun sinxronlanmagan, shuning uchun solishtirish uchun ma&apos;lumot yo&apos;q. Har
                kuni kechqurun avtomatik olinadi.
              </p>
              {/* Avtomatik yurish sinib qolgan kunni qo'lda olish uchun — boshqa
                  yo'li yo'q edi. Ataylab ikkinchi darajali va faqat shu holatda
                  ko'rinadi: o'tgan kunlarni ochish davlat tizimini bezovta
                  qilmasligi kerak, bu esa nusxa umuman yo'q bo'lgandagi istisno. */}
              <button
                type="button"
                onClick={() => compare(date, { fetchRemote: true })}
                disabled={busy}
                className="mt-3 rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
              >
                Bu kunni davlat tizimidan olish
              </button>
            </div>
          ) : grouped.length === 0 ? (
            <p className="rounded-lg bg-green-50 px-4 py-3 text-sm text-green-700 dark:bg-green-950 dark:text-green-400">
              Farq topilmadi — ikkala tizimdagi davomat bir xil.
            </p>
          ) : (
            <div className="flex flex-col gap-6">
              {grouped.map((group) => (
                <DiffGroup key={group.kind} kind={group.kind} rows={group.rows} />
              ))}
            </div>
          )}
        </>
      )}
    </>
  );
}

function DiffGroup({ kind, rows }: { kind: DiffKind; rows: AttendanceDiffRow[] }) {
  const info = DIFF_INFO[kind];

  return (
    <div>
      <div className="mb-2">
        <div className="flex items-center gap-2">
          <span
            className={`size-2 shrink-0 rounded-full ${
              info.tone === "warn" ? "bg-amber-500" : "bg-zinc-400"
            }`}
          />
          <h2 className="font-medium text-black dark:text-white">
            {info.title} <span className="text-[var(--color-muted)]">({rows.length})</span>
          </h2>
        </div>
        <p className="ml-4 text-xs text-[var(--color-muted)]">{info.hint}</p>
      </div>

      <div className="flex flex-col gap-2">
        {rows.map((row) => (
          <div
            key={`${row.kind}-${row.child_id ?? row.pinfl}`}
            className="rounded-2xl border border-[var(--color-panel-border)] bg-white p-4 text-sm dark:border-zinc-800 dark:bg-zinc-950"
          >
            <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
              <span className="font-medium text-black dark:text-white">{row.full_name}</span>
              {row.visit_time && (
                <span className="text-xs text-[var(--color-muted)]">Skaner: {row.visit_time}</span>
              )}
            </div>

            <div className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-[var(--color-muted)]">
              <span>
                Bizda:{" "}
                <span className="text-black dark:text-white">
                  {row.local_status ? (LOCAL_STATUS_LABELS[row.local_status] ?? row.local_status) : "—"}
                </span>
              </span>
              <span>
                Davlat tizimida:{" "}
                <span className="text-black dark:text-white">
                  {row.remote_status ? (REMOTE_STATUS_LABELS[row.remote_status] ?? row.remote_status) : "—"}
                </span>
              </span>
              {row.pinfl && <span className="text-xs">PINFL: {row.pinfl}</span>}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
