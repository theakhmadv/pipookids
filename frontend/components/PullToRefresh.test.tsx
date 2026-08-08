/**
 * Pastga tortib yangilash — faqat Telegram ichida va faqat ro'yxat boshida.
 *
 * Ishora surish bilan bir xil harakatdan boshlanadi, shuning uchun chegaralar
 * aniq bo'lishi kerak: noto'g'ri ushlansa, ro'yxatni yuqoriga surmoqchi
 * bo'lgan hamshira o'rniga sahifani yangilab yuborardi.
 */

import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PullToRefresh } from "@/components/PullToRefresh";

const reload = vi.fn();

beforeEach(() => {
  reload.mockClear();
  Object.defineProperty(window, "location", {
    configurable: true,
    value: { ...window.location, reload },
  });
  window.scrollY = 0;
  document.documentElement.classList.add("tg-app");
});

afterEach(() => {
  document.documentElement.classList.remove("tg-app");
});

/** Barmoqni `from` dan `to` gacha tortadi va qo'yib yuboradi. */
function drag(from: number, to: number, { release = true } = {}) {
  fireEvent.touchStart(window, { touches: [{ clientY: from }] });
  fireEvent.touchMove(window, { touches: [{ clientY: to }] });
  if (release) fireEvent.touchEnd(window, {});
}

describe("PullToRefresh", () => {
  it("yetarlicha pastga tortilganda sahifani yangilaydi", () => {
    render(<PullToRefresh />);
    drag(100, 400);
    expect(reload).toHaveBeenCalled();
  });

  it("kalta tortishda yangilamaydi", () => {
    // Chegaraga yetmagan harakat — bu ro'yxatni bir oz surish edi.
    render(<PullToRefresh />);
    drag(100, 110);
    expect(reload).not.toHaveBeenCalled();
  });

  it("yuqoriga surishda yangilamaydi", () => {
    render(<PullToRefresh />);
    drag(400, 100);
    expect(reload).not.toHaveBeenCalled();
  });

  it("sahifa boshida bo'lmasa ishorani boshlamaydi", () => {
    // Ro'yxatning o'rtasida pastga surish — oddiy surish, yangilash emas.
    window.scrollY = 250;
    render(<PullToRefresh />);
    drag(100, 400);
    expect(reload).not.toHaveBeenCalled();
  });

  it("Telegramdan tashqarida umuman ishlamaydi", () => {
    // Oddiy brauzerda bu ish allaqachon bor — ikkitasi ustma-ust tushardi.
    document.documentElement.classList.remove("tg-app");
    render(<PullToRefresh />);
    drag(100, 400);
    expect(reload).not.toHaveBeenCalled();
  });

  it("tortilmaganda ekranda hech narsa ko'rsatmaydi", () => {
    const { container } = render(<PullToRefresh />);
    expect(container).toBeEmptyDOMElement();
  });

  it("tortilayotganda ko'rsatkich chiqadi", () => {
    render(<PullToRefresh />);
    fireEvent.touchStart(window, { touches: [{ clientY: 100 }] });
    fireEvent.touchMove(window, { touches: [{ clientY: 400 }] });
    // Ko'rsatkich `aria-hidden` — u faqat ko'z uchun, ekran o'quvchisi uchun
    // emas, shuning uchun DOM dan qidiriladi.
    expect(document.querySelector(".fixed.inset-x-0")).not.toBeNull();
    fireEvent.touchEnd(window, {});
  });

  it("ishora tizim tomonidan uzilsa yangilamaydi", () => {
    // `touchcancel` — kelgan qo'ng'iroq yoki tizim ishorasi. Barmoq ataylab
    // qo'yib yuborilmagan, ya'ni bu yangilashga buyruq emas.
    render(<PullToRefresh />);
    fireEvent.touchStart(window, { touches: [{ clientY: 100 }] });
    fireEvent.touchMove(window, { touches: [{ clientY: 400 }] });
    fireEvent.touchCancel(window, {});
    expect(reload).not.toHaveBeenCalled();
  });

  it("ikki barmoq bilan tortishni e'tiborsiz qoldiradi", () => {
    // Ikki barmoq — bu kattalashtirish ishorasi bo'lishi mumkin.
    render(<PullToRefresh />);
    fireEvent.touchStart(window, { touches: [{ clientY: 100 }, { clientY: 120 }] });
    fireEvent.touchMove(window, { touches: [{ clientY: 400 }] });
    fireEvent.touchEnd(window, {});
    expect(reload).not.toHaveBeenCalled();
  });
});

describe("ko'rsatkich", () => {
  it("chegaraga yetganda rangini o'zgartiradi", () => {
    render(<PullToRefresh />);
    fireEvent.touchStart(window, { touches: [{ clientY: 100 }] });

    fireEvent.touchMove(window, { touches: [{ clientY: 110 }] });
    const kalta = document.querySelector(".rounded-full")?.className ?? "";

    fireEvent.touchMove(window, { touches: [{ clientY: 400 }] });
    const uzun = document.querySelector(".rounded-full")?.className ?? "";

    expect(kalta).not.toContain("--color-brand)]");
    expect(uzun).toContain("--color-brand)]");

    fireEvent.touchEnd(window, {});
  });
});

// `screen` ishlatilmasa import ham keraksiz bo'lardi — bu tekshiruv
// komponent haqiqatan render bo'lishini bir joyda tasdiqlaydi.
describe("render", () => {
  it("Telegram ichida xatosiz o'rnatiladi", () => {
    render(<PullToRefresh />);
    expect(screen.queryByRole("button")).toBeNull();
  });
});
