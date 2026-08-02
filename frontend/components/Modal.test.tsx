/**
 * Modal ochilish/yopilish holati render paytida moslanadi (effektda emas).
 * Bu React 19 ning `set-state-in-effect` qoidasi tufayli o'zgartirilgan, ya'ni
 * qayta yozilgan mantiq — animatsiya ham, DOMdan chiqish ham buzilmasligi
 * kerak. Ko'z bilan tekshirish qiyin: 200 ms lik oraliq masalasi.
 */

import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Modal } from "@/components/Modal";

beforeEach(() => {
  vi.useFakeTimers();
  // jsdom da requestAnimationFrame bor, lekin soat soxta bo'lgani uchun uni
  // darhol bajariladigan qilib qo'yamiz — aks holda "ochilgan" holatga
  // umuman o'tmaydi.
  vi.stubGlobal("requestAnimationFrame", (cb: FrameRequestCallback) => {
    cb(0);
    return 1;
  });
  vi.stubGlobal("cancelAnimationFrame", () => {});
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

function renderModal(open: boolean) {
  return render(
    <Modal open={open} onClose={() => {}}>
      <p>Ichkarida</p>
    </Modal>
  );
}

describe("Modal", () => {
  it("yopiq bo'lsa DOMga umuman chizilmaydi", () => {
    renderModal(false);
    expect(screen.queryByText("Ichkarida")).not.toBeInTheDocument();
  });

  it("ochilganda darhol chiziladi", () => {
    // Holat effektda o'rnatilganda bir kadr kechikish bo'lardi.
    renderModal(true);
    expect(screen.getByText("Ichkarida")).toBeInTheDocument();
  });

  it("yopilganda darhol yo'qolmaydi — animatsiya tugashini kutadi", () => {
    const { rerender } = renderModal(true);

    rerender(
      <Modal open={false} onClose={() => {}}>
        <p>Ichkarida</p>
      </Modal>
    );

    // Hali DOMda: yopilish animatsiyasi ketmoqda
    expect(screen.getByText("Ichkarida")).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(200);
    });

    expect(screen.queryByText("Ichkarida")).not.toBeInTheDocument();
  });

  it("yopilib ulgurmasdan qayta ochilsa DOMda qoladi", () => {
    // Ilgari bu holatda `setRendered(false)` taymeri ishlab, endigina
    // ochilgan modalni yopib qo'yishi mumkin edi.
    const { rerender } = renderModal(true);

    const closed = (
      <Modal open={false} onClose={() => {}}>
        <p>Ichkarida</p>
      </Modal>
    );
    const opened = (
      <Modal open onClose={() => {}}>
        <p>Ichkarida</p>
      </Modal>
    );

    rerender(closed);
    act(() => vi.advanceTimersByTime(100)); // 200 dan kam
    rerender(opened);
    act(() => vi.advanceTimersByTime(300)); // eski taymer o'tib ketsin

    expect(screen.getByText("Ichkarida")).toBeInTheDocument();
  });
});
