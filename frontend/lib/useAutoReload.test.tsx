/**
 * `useAutoReload` o'n ikkita sahifada ma'lumot yuklashni boshqaradi. Buzilsa
 * hech qaysi sahifa hech narsa ko'rsatmaydi yoki cheksiz halqaga tushadi —
 * ikkalasi ham bir joyda emas, hamma joyda chiqadi.
 */

import { renderHook, waitFor } from "@testing-library/react";
import { useCallback } from "react";
import { describe, expect, it, vi } from "vitest";
import { useAutoReload } from "@/lib/useAutoReload";

describe("useAutoReload", () => {
  it("komponent ochilganda bir marta chaqiradi", async () => {
    const load = vi.fn().mockResolvedValue(undefined);

    renderHook(() => useAutoReload(load));

    await waitFor(() => expect(load).toHaveBeenCalledTimes(1));
  });

  it("qayta renderda takror chaqirmaydi", async () => {
    // `reload` useCallback bilan barqaror bo'lgani uchun effekt qayta
    // ishlamasligi kerak.
    const load = vi.fn().mockResolvedValue(undefined);
    const { rerender } = renderHook(() => useAutoReload(load));

    await waitFor(() => expect(load).toHaveBeenCalledTimes(1));
    rerender();
    rerender();

    expect(load).toHaveBeenCalledTimes(1);
  });

  it("bog'liqlik o'zgarganda qayta yuklaydi", async () => {
    // Guruh yoki oy almashtirilganda `reload` yangi funksiya bo'ladi va
    // ma'lumot qaytadan so'ralishi kerak.
    const load = vi.fn().mockResolvedValue(undefined);
    const { rerender } = renderHook(({ token }) => useAutoReload(load.bind(null, token)), {
      initialProps: { token: "a" },
    });

    await waitFor(() => expect(load).toHaveBeenCalledTimes(1));
    rerender({ token: "b" });
    await waitFor(() => expect(load).toHaveBeenCalledTimes(2));
  });

  it("yuklashdagi xato boshqa render halqasini buzmaydi", async () => {
    // `reload` ning o'zi xatoni ushlashi kerak, lekin ushlamasa ham
    // ilova qulamasligi kerak.
    const load = vi.fn().mockRejectedValue(new Error("tarmoq"));
    const { result } = renderHook(() => {
      const stable = useCallback(load, []);
      useAutoReload(stable);
      return "chizildi";
    });

    await waitFor(() => expect(load).toHaveBeenCalled());
    expect(result.current).toBe("chizildi");
  });
});
