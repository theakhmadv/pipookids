/**
 * `request()` dagi sessiyani tiklash mantiqi uchun testlar.
 *
 * Access token 30 daqiqada eskiradi, sahifa esa ochiq turaveradi. Shu sababli
 * har bir so'rov 401 olganda tokenni bir marta yangilab, so'rovni qaytarishi
 * kerak — bu mantiq buzilsa, foydalanuvchi yarim soatdan keyin bosgan har
 * tugmada "sessiya tugadi" xabarini oladi. Ko'z bilan sezish qiyin, chunki
 * buning uchun yarim soat kutish kerak.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, getMe, listGroups, onAccessTokenChange, refreshAccessToken } from "@/lib/api";
import { clearTokens } from "@/lib/auth";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function emptyResponse(status: number): Response {
  return new Response(null, { status });
}

const USER = { id: "u1", role: "parent", first_name: "Ota" };

let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  clearTokens();
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("401 kelganda tokenni yangilash", () => {
  it("tokenni bir marta yangilab, so'rovni yangi token bilan qaytaradi", async () => {
    fetchMock
      .mockResolvedValueOnce(emptyResponse(401)) // eski token
      .mockResolvedValueOnce(jsonResponse({ access_token: "yangi", token_type: "bearer" }))
      .mockResolvedValueOnce(jsonResponse(USER)); // qaytarilgan so'rov

    const user = await getMe("eski");

    expect(user).toMatchObject({ id: "u1" });
    expect(fetchMock).toHaveBeenCalledTimes(3);

    const [, retryInit] = fetchMock.mock.calls[2];
    expect((retryInit.headers as Record<string, string>).Authorization).toBe("Bearer yangi");
  });

  it("qaytarilgan so'rov yana 401 bersa, ikkinchi marta yangilamaydi", async () => {
    // Bunisiz cheksiz sikl paydo bo'lardi: 401 -> yangilash -> 401 -> yangilash...
    fetchMock
      .mockResolvedValueOnce(emptyResponse(401))
      .mockResolvedValueOnce(jsonResponse({ access_token: "yangi", token_type: "bearer" }))
      .mockResolvedValueOnce(emptyResponse(401));

    await expect(getMe("eski")).rejects.toBeInstanceOf(ApiError);
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it("bir vaqtda kelgan bir nechta 401 uchun faqat bitta yangilash so'rovi ketadi", async () => {
    // Sahifa ochilganda bir necha so'rov parallel ketadi. Har biri alohida
    // yangilashga urinsa, backend bitta sessiya uchun bir nechta token beradi.
    fetchMock.mockImplementation((url: string) => {
      if (url.endsWith("/auth/refresh")) {
        return Promise.resolve(jsonResponse({ access_token: "yangi", token_type: "bearer" }));
      }
      const seen = fetchMock.mock.calls.filter((call) => call[0] === url).length;
      return Promise.resolve(seen === 1 ? emptyResponse(401) : jsonResponse(USER));
    });

    await Promise.all([getMe("eski"), getMe("eski"), getMe("eski")]);

    const refreshCalls = fetchMock.mock.calls.filter((call) =>
      String(call[0]).endsWith("/auth/refresh")
    );
    expect(refreshCalls).toHaveLength(1);
  });

  it("tokensiz so'rovda 401 kelsa yangilashga urinmaydi", async () => {
    // Kirish sahifasidagi 401 "parol noto'g'ri" degani — yangilash bema'ni.
    fetchMock.mockResolvedValueOnce(jsonResponse({ detail: "Email yoki parol noto'g'ri" }, 401));

    await expect(refreshAccessToken()).rejects.toThrow("Email yoki parol noto'g'ri");
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("sessiya tugaganini kuzatuvchilarga xabar qiladi", async () => {
    // useCurrentUser shu signal orqali foydalanuvchini kirish sahifasiga oladi.
    const seen: (string | null)[] = [];
    const unsubscribe = onAccessTokenChange((token) => seen.push(token));

    fetchMock
      .mockResolvedValueOnce(emptyResponse(401))
      .mockResolvedValueOnce(emptyResponse(401)); // yangilash ham muvaffaqiyatsiz

    await expect(getMe("eski")).rejects.toThrow("Sessiya muddati tugadi. Qaytadan kiring.");
    expect(seen).toEqual([null]);

    unsubscribe();
  });
});

describe("xato xabarlari", () => {
  it("backend matnini o'zgartirmasdan ko'rsatadi", async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ detail: "Bu telefon allaqachon band" }, 409));

    await expect(listGroups("token")).rejects.toThrow("Bu telefon allaqachon band");
  });

  it("validatsiya xatolarini o'zbekcha maydon nomiga aylantiradi", async () => {
    // FastAPI massiv qaytaradi; uni xom holda ko'rsatish foydalanuvchiga
    // "[object Object]" degan xabar berardi.
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        { detail: [{ loc: ["body", "phone"], type: "string_pattern_mismatch" }] },
        422
      )
    );

    await expect(listGroups("token")).rejects.toThrow("Telefon raqami: formati noto'g'ri");
  });

  it("tanasi bo'sh bo'lsa ham tushunarli xabar beradi", async () => {
    fetchMock.mockResolvedValueOnce(new Response("<html>502</html>", { status: 502 }));

    await expect(listGroups("token")).rejects.toThrow("So'rov xatosi: 502");
  });

  it("tarmoq uzilganda internetni tekshirishni aytadi", async () => {
    fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"));

    await expect(listGroups("token")).rejects.toThrow(/Serverga ulanib bo'lmadi/);
  });

  it("vaqt tugaganda boshqacha xabar beradi", async () => {
    // Ikkalasi bir xil xabar bersa, foydalanuvchi sekin internet bilan
    // o'chgan serverni ajrata olmasdi.
    fetchMock.mockRejectedValueOnce(new DOMException("timed out", "TimeoutError"));

    await expect(listGroups("token")).rejects.toThrow(/So'rov vaqti tugadi/);
  });
});

describe("javob tanasi", () => {
  it("204 uchun JSON o'qishga urinmaydi", async () => {
    // O'chirish endpointlari bo'sh tana qaytaradi; res.json() u yerda qulaydi.
    fetchMock.mockResolvedValueOnce(emptyResponse(204));

    await expect(listGroups("token")).resolves.toBeUndefined();
  });

  it("har so'rovga cookie'ni qo'shadi", async () => {
    // Refresh token httpOnly cookie'da — credentials bo'lmasa u yuborilmaydi
    // va sessiyani hech qachon yangilab bo'lmaydi.
    fetchMock.mockResolvedValueOnce(jsonResponse([]));

    await listGroups("token");

    const [, init] = fetchMock.mock.calls[0];
    expect(init.credentials).toBe("include");
  });
});
