"use client";

import { RefreshCw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { isInsideTelegram } from "@/lib/telegram";

/** Ro'yxatning boshida turib pastga tortish sahifani yangilaydi.
 *
 * Telegram ichida brauzerning o'z "pastga tortib yangilash" imkoniyati yo'q,
 * va biz `disableVerticalSwipes` bilan Telegram'ning o'z pastga tortish
 * ishorasini ham o'chirganmiz (u ilovani yopib qo'yardi). Ya'ni bu ishora
 * bo'sh qolgan — hamshira uchun esa u kerak: guruh ro'yxatini yangilashning
 * eng tabiiy yo'li shu.
 *
 * Oddiy brauzerda komponent umuman ishlamaydi: u yerda bu ish allaqachon bor
 * va ikkitasi ustma-ust tushardi.
 */

/** Shu masofadan keyin qo'yib yuborilsa sahifa yangilanadi. */
const THRESHOLD = 70;

/** Barmoq bundan uzoqqa tortsa ham ko'rsatkich to'xtaydi — cho'zilib ketgan
 * ko'rsatkich harakatni tugagandek ko'rsatardi. */
const MAX_PULL = 110;

export function PullToRefresh() {
  const [pull, setPull] = useState(0);
  const [refreshing, setRefreshing] = useState(false);
  // Hodisa ishlovchilari bir marta yoziladi, ya'ni ular `pull` holatining
  // eski qiymatini ko'radi — joriy qiymat shu yerdan o'qiladi.
  const pullRef = useRef(0);

  useEffect(() => {
    let startY = 0;
    let pulling = false;

    function setPullDistance(value: number) {
      pullRef.current = value;
      setPull(value);
    }

    function onStart(event: TouchEvent) {
      // Telegram tekshiruvi ishora boshlanganda bajariladi, komponent
      // o'rnatilganda emas: belgini `setupTelegramViewport` qo'yadi va u
      // qaysi tartibda ishga tushishiga bog'lanib qolmaslik kerak.
      if (!isInsideTelegram()) return;
      // Faqat sahifaning eng boshida: o'rtasida tortish oddiy surish bo'lishi
      // kerak, aks holda ro'yxatni yuqoriga surib bo'lmasdi.
      if (window.scrollY > 0 || event.touches.length !== 1) return;
      startY = event.touches[0].clientY;
      pulling = true;
    }

    function onMove(event: TouchEvent) {
      if (!pulling) return;
      const delta = event.touches[0].clientY - startY;
      // Yuqoriga qarab harakat yoki sahifa surila boshlagani — bu yangilash
      // emas, oddiy surish. Ishorani bekor qilamiz.
      if (delta <= 0 || window.scrollY > 0) {
        pulling = false;
        setPullDistance(0);
        return;
      }
      // Kvadrat ildiz: boshida ko'rsatkich barmoq ortidan boradi, keyin
      // sekinlashadi — bu "chegaraga yetdim" hissini beradi.
      setPullDistance(Math.min(Math.sqrt(delta) * 8, MAX_PULL));
    }

    function onEnd() {
      if (!pulling) return;
      pulling = false;
      if (pullRef.current >= THRESHOLD) {
        setRefreshing(true);
        window.location.reload();
        return;
      }
      setPullDistance(0);
    }

    /** `touchcancel` — ishorani tizim uzib yubordi (kelgan qo'ng'iroq, ekran
     * chekkasidagi tizim ishorasi). Foydalanuvchi barmog'ini ATAYLAB
     * qo'yib yubormagan, ya'ni bu yangilashga buyruq emas. */
    function onCancel() {
      pulling = false;
      setPullDistance(0);
    }

    // `passive` — ishlovchilar sahifani to'sib qo'ymaydi: bu yerda
    // `preventDefault` chaqirilmaydi va surish har doimgidek ravon qoladi.
    const options: AddEventListenerOptions = { passive: true };
    window.addEventListener("touchstart", onStart, options);
    window.addEventListener("touchmove", onMove, options);
    window.addEventListener("touchend", onEnd, options);
    window.addEventListener("touchcancel", onCancel, options);

    return () => {
      window.removeEventListener("touchstart", onStart);
      window.removeEventListener("touchmove", onMove);
      window.removeEventListener("touchend", onEnd);
      window.removeEventListener("touchcancel", onCancel);
    };
  }, []);

  if (pull === 0 && !refreshing) return null;

  const ready = pull >= THRESHOLD || refreshing;

  return (
    <div
      aria-hidden
      className="pointer-events-none fixed inset-x-0 top-0 z-50 flex justify-center pt-safe"
    >
      <div
        className={`mt-2 flex size-9 items-center justify-center rounded-full border shadow-sm transition-colors ${
          ready
            ? "border-[var(--color-brand-border)] bg-[var(--color-brand)] text-white"
            : "border-[var(--color-panel-border)] bg-white text-[var(--color-muted)] dark:border-zinc-700 dark:bg-zinc-900"
        }`}
        style={{
          transform: `translateY(${refreshing ? THRESHOLD : pull}px)`,
          opacity: Math.min(pull / THRESHOLD, 1),
        }}
      >
        <RefreshCw
          className={`size-5 ${refreshing ? "animate-spin" : ""}`}
          strokeWidth={2}
          style={refreshing ? undefined : { transform: `rotate(${pull * 3}deg)` }}
        />
      </div>
    </div>
  );
}
