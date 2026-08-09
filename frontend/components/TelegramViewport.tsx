"use client";

import Script from "next/script";
import { setupTelegramViewport, wasOpenedInTelegram } from "@/lib/telegram";

/** Sahifa yangilangandan keyin Telegram oynasi sozlamasini qaytaradi.
 *
 * Ilova Telegram ichiga `/telegram-app` orqali kiradi va oyna o'sha yerda
 * bir marta sozlanadi. Lekin sozlamaning ko'rinadigan qismi — tepadagi band
 * joyni bildiruvchi klasslar — `<html>` da turadi va HAR QANDAY yangilashda
 * yo'qoladi. Telegram konteyneri esa to'liq ekranda qolaveradi.
 *
 * Natijada yangilangan sahifada chekka nolga tushardi va sarlavha bilan
 * menyu tugmasi Telegram tugmalari ostiga kirib ketardi. Pastga tortib
 * yangilash qo'shilgach bu kamdan-kam holatdan kundalik holatga aylandi.
 *
 * Shuning uchun SDK ichki sahifalarda ham yuklanadi va sozlash qaytariladi.
 * Faqat Telegramda ochilgan sessiyada: oddiy brauzerda begona skript
 * yuklashning hech qanday sababi yo'q.
 */
export function TelegramViewport() {
  if (!wasOpenedInTelegram()) return null;

  return (
    <Script
      src="https://telegram.org/js/telegram-web-app.js"
      strategy="afterInteractive"
      onLoad={() => {
        const webApp = window.Telegram?.WebApp;
        if (webApp) setupTelegramViewport(webApp);
      }}
    />
  );
}
