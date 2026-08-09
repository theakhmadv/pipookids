/**
 * Telegram oynasini sozlash — bot ichida ilova butun ekranni egallashi kerak.
 *
 * Bu yerdagi metodlarning bir qismi eski Telegram mijozlarida umuman yo'q va
 * bittasining yo'qligi qolganini to'xtatib qo'ymasligi kerak: to'liq ekran
 * ishlamasa ham, yoyilgan holat ishlashi shart.
 */

import { afterEach, describe, expect, it, vi } from "vitest";
import {
  isInsideTelegram,
  setupTelegramViewport,
  wasOpenedInTelegram,
  type TelegramWebApp,
} from "@/lib/telegram";

function makeWebApp(extra: Partial<TelegramWebApp> = {}): TelegramWebApp {
  return {
    initData: "x",
    ready: vi.fn(),
    expand: vi.fn(),
    ...extra,
  };
}

afterEach(() => {
  document.documentElement.classList.remove("tg-fullscreen", "tg-app");
  sessionStorage.clear();
});

describe("sahifa yangilanishidan keyin", () => {
  it("Telegramda ochilgani eslab qolinadi", () => {
    // Klasslar `<html>` da turadi va yangilashda yo'qoladi. Bu yorliq
    // bo'lmasa, yangilangan sahifa oyna sozlamasini tiklay olmasdi.
    expect(wasOpenedInTelegram()).toBe(false);
    setupTelegramViewport(makeWebApp());
    expect(wasOpenedInTelegram()).toBe(true);
  });

  it("allaqachon to'liq ekranda bo'lsa qayta so'ramaydi, klassni tiklaydi", () => {
    // Yangilashdan keyin Telegram konteyneri to'liq ekranda qolaveradi.
    // Qayta so'rov hodisa keltirib chiqarmasligi mumkin — klass esa kerak.
    const webApp = makeWebApp({ isFullscreen: true, requestFullscreen: vi.fn() });

    setupTelegramViewport(webApp);

    expect(document.documentElement.classList.contains("tg-fullscreen")).toBe(true);
    expect(webApp.requestFullscreen).not.toHaveBeenCalled();
  });

  it("to'liq ekranda bo'lmasa oddiy yo'ldan boradi", () => {
    const webApp = makeWebApp({ isFullscreen: false, requestFullscreen: vi.fn() });

    setupTelegramViewport(webApp);

    expect(webApp.requestFullscreen).toHaveBeenCalled();
  });
});

describe("isInsideTelegram", () => {
  it("sozlashdan oldin yolg'on, keyin rost", () => {
    // Pastga tortib yangilash shu belgiga qarab yoqiladi — oddiy brauzerda
    // u yoqilmasligi kerak, chunki u yerda bu ish allaqachon bor.
    expect(isInsideTelegram()).toBe(false);
    setupTelegramViewport(makeWebApp());
    expect(isInsideTelegram()).toBe(true);
  });

  it("to'liq ekran ishlamasa ham qo'yiladi", () => {
    // Eski mijozda to'liq ekran yo'q, lekin ilova baribir Telegram ichida.
    setupTelegramViewport(makeWebApp());
    expect(document.documentElement.classList.contains("tg-fullscreen")).toBe(false);
    expect(isInsideTelegram()).toBe(true);
  });
});

describe("setupTelegramViewport", () => {
  it("ilovani tayyorlaydi va yoyadi", () => {
    const webApp = makeWebApp();
    setupTelegramViewport(webApp);

    expect(webApp.ready).toHaveBeenCalled();
    expect(webApp.expand).toHaveBeenCalled();
  });

  it("to'liq ekranni va surish himoyasini so'raydi", () => {
    const webApp = makeWebApp({
      requestFullscreen: vi.fn(),
      disableVerticalSwipes: vi.fn(),
    });
    setupTelegramViewport(webApp);

    expect(webApp.requestFullscreen).toHaveBeenCalled();
    // Uzun ro'yxatni pastga surganda ilova yopilib ketmasligi uchun.
    expect(webApp.disableVerticalSwipes).toHaveBeenCalled();
  });

  it("eski mijozda metodlar yo'qligidan to'xtamaydi", () => {
    // `requestFullscreen` va `disableVerticalSwipes` — Bot API 8.0 va 7.7.
    // Ular yo'q bo'lsa ham yoyish ishlashi kerak.
    const webApp = makeWebApp();
    expect(() => setupTelegramViewport(webApp)).not.toThrow();
    expect(webApp.expand).toHaveBeenCalled();
  });

  it("metod xato bersa ham qolganini bajaradi", () => {
    // Desktop mijozda to'liq ekran so'rovi xato berishi mumkin.
    const webApp = makeWebApp({
      requestFullscreen: vi.fn(() => {
        throw new Error("unsupported");
      }),
      disableVerticalSwipes: vi.fn(),
    });

    expect(() => setupTelegramViewport(webApp)).not.toThrow();
    expect(webApp.disableVerticalSwipes).toHaveBeenCalled();
  });

  it("klassni faqat Telegram tasdiqlagandan keyin qo'yadi", () => {
    // Optimistik qo'yilsa, to'liq ekran ishlamagan mijozda tepada sababsiz
    // bo'sh joy qolardi.
    let handler = () => {};
    const webApp = makeWebApp({
      requestFullscreen: vi.fn(),
      onEvent: vi.fn((event: string, fn: () => void) => {
        if (event === "fullscreenChanged") handler = fn;
      }),
    });

    setupTelegramViewport(webApp);
    expect(document.documentElement.classList.contains("tg-fullscreen")).toBe(false);

    webApp.isFullscreen = true;
    handler();
    expect(document.documentElement.classList.contains("tg-fullscreen")).toBe(true);
  });

  it("to'liq ekrandan chiqilganda klassni olib tashlaydi", () => {
    let handler = () => {};
    const webApp = makeWebApp({
      requestFullscreen: vi.fn(),
      onEvent: vi.fn((event: string, fn: () => void) => {
        if (event === "fullscreenChanged") handler = fn;
      }),
    });

    setupTelegramViewport(webApp);

    webApp.isFullscreen = true;
    handler();
    webApp.isFullscreen = false;
    handler();

    expect(document.documentElement.classList.contains("tg-fullscreen")).toBe(false);
  });
});
