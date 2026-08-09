/** Telegram Mini App oynasini sozlash.
 *
 * Bot ichida ilova standart holatda ekranning yarmida ochiladi. Bog'cha uchun
 * bu kam: hamshira 150 bolali ro'yxatni to'ldiradi, tarbiyachi davomat
 * jadvalini ko'radi — ikkalasiga ham butun ekran kerak.
 */

export interface TelegramWebApp {
  initData: string;
  ready: () => void;
  /** Ekranning to'liq balandligiga yoyadi (Telegram sarlavhasi tepada qoladi). */
  expand: () => void;
  /** Bot API 8.0. Eski mijozlarda yo'q — shuning uchun ixtiyoriy. */
  requestFullscreen?: () => void;
  isFullscreen?: boolean;
  /** Bot API 7.7. Ro'yxatni pastga surganda ilova yopilib ketmasligi uchun. */
  disableVerticalSwipes?: () => void;
  onEvent?: (event: string, handler: () => void) => void;
}

declare global {
  interface Window {
    Telegram?: { WebApp?: TelegramWebApp };
  }
}

/** To'liq ekran holatida `<html>` ga qo'yiladigan klass — CSS shu bo'yicha
 * tepadan joy qoldiradi (globals.css ga qarang). */
const FULLSCREEN_CLASS = "tg-fullscreen";

/** Ilova Telegram ichida ochilganini bildiradi.
 *
 * Kerak, chunki Telegram ichida brauzerning o'z "pastga tortib yangilash"
 * imkoniyati yo'q — uni o'zimiz beramiz (components/PullToRefresh.tsx).
 * Oddiy brauzerda esa u ortiqcha: u yerda bu ish allaqachon ishlaydi va
 * ikkitasi ustma-ust tushardi. */
const IN_TELEGRAM_CLASS = "tg-app";

/** Sahifa yangilanishidan omon qoladigan belgi.
 *
 * Klasslar `<html>` da turadi va yangilashda yo'qoladi — Telegram konteyneri
 * esa to'liq ekranda qolaveradi. Natijada tepadagi chekka nolga tushib,
 * sarlavha va menyu tugmasi Telegram tugmalari ostiga kirib ketardi.
 *
 * `sessionStorage` yorlig'i shu bo'shliqni yopadi: SDK faqat `/telegram-app`
 * da yuklanadi, lekin qaysi sahifa yangilangan bo'lishidan qat'i nazar,
 * ilova o'zining Telegram ichida ekanini eslaydi va sozlamani qaytaradi. */
const TELEGRAM_SESSION_KEY = "pipookids:in-telegram";

/** Ilova hozir Telegram ichida ishlayaptimi. */
export function isInsideTelegram(): boolean {
  return document.documentElement.classList.contains(IN_TELEGRAM_CLASS);
}

/** Shu sessiyada Telegram ichida ochilganmi — sahifa yangilangan bo'lsa ham.
 *
 * `sessionStorage` maxfiy rejimda yoki cheklovlar ostida xato berishi mumkin;
 * bunda oddiy brauzerdagidek davom etamiz. */
export function wasOpenedInTelegram(): boolean {
  try {
    return sessionStorage.getItem(TELEGRAM_SESSION_KEY) === "1";
  } catch {
    return false;
  }
}

function rememberTelegramSession(): void {
  try {
    sessionStorage.setItem(TELEGRAM_SESSION_KEY, "1");
  } catch {
    // Yozib bo'lmadi — yangilashdan keyin oyna sozlamasi tiklanmaydi, lekin
    // ishlayotgan sahifa to'g'ri qoladi.
  }
}

/** Eski Telegram mijozida metod umuman yo'q, yangisida esa u xato berishi
 * mumkin (masalan, desktopda). Ikkalasi ham ilovani to'xtatmasligi kerak:
 * yoyilgan holat baribir ishlaydi va bu yetarli. */
function tryCall(fn: (() => void) | undefined) {
  try {
    fn?.();
  } catch {
    // Metod qo'llab-quvvatlanmadi — yoyilgan holat bilan davom etamiz.
  }
}

function applyFullscreenClass(webApp: TelegramWebApp): void {
  document.documentElement.classList.toggle(FULLSCREEN_CLASS, !!webApp.isFullscreen);
}

export function setupTelegramViewport(webApp: TelegramWebApp): void {
  webApp.ready();
  document.documentElement.classList.add(IN_TELEGRAM_CLASS);
  rememberTelegramSession();

  // `expand` birinchi va shartsiz: to'liq ekran ishlamasa ham ilova hech
  // bo'lmaganda butun balandlikni egallashi kerak.
  tryCall(() => webApp.expand());

  // Vertikal surish bilan yopilishni o'chirish. Bunisiz uzun ro'yxatni
  // pastga surganda ilova tasodifan yopilib ketardi — hamshira uchun bu har
  // ertalab takrorlanadigan holat.
  tryCall(webApp.disableVerticalSwipes);

  // Klass faqat Telegram to'liq ekranga o'tganini TASDIQLAGANDA qo'yiladi.
  // Optimistik qo'yilsa, to'liq ekran ishlamagan mijozda tepada sababsiz
  // bo'sh joy qolardi.
  webApp.onEvent?.("fullscreenChanged", () => applyFullscreenClass(webApp));

  // Sahifa yangilanganda ilova allaqachon to'liq ekranda bo'ladi — Telegram
  // konteyneri yangilanishdan ta'sirlanmaydi. Bunda qayta so'rashning
  // ma'nosi yo'q va u hodisa ham keltirib chiqarmasligi mumkin: klassni
  // to'g'ridan-to'g'ri tiklaymiz, aks holda chekka nolda qolib ketardi.
  if (webApp.isFullscreen) {
    applyFullscreenClass(webApp);
    return;
  }

  tryCall(webApp.requestFullscreen);
}
