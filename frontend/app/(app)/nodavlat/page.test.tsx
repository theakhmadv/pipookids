/**
 * Bu sahifadagi eng muhim qoida ko'zga ko'rinmaydi: **o'tgan kunlar davlat
 * tizimiga so'rov yubormasligi kerak**. Ekranda ikkala holat ham bir xil
 * ko'rinadi — farqlar ro'yxati chiqadi — ya'ni qoida buzilsa, buni faqat
 * begona serverdagi ortiqcha yuk bilan bilib olardik. Shuning uchun u shu
 * yerda qadab qo'yilgan.
 */

import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { AttendanceDiffOut } from "@/lib/api";
import NodavlatPage from "./page";

vi.mock("@/components/AuthProvider", () => ({
  useAuth: () => ({ user: { id: "u1", role: "tenant_admin" }, token: "test-token", loading: false }),
}));

const { getAttendanceDiff, syncNodavlat } = vi.hoisted(() => ({
  getAttendanceDiff: vi.fn(),
  syncNodavlat: vi.fn(),
}));

vi.mock("@/lib/api", () => ({
  ApiError: class ApiError extends Error {},
  getAttendanceDiff,
  syncNodavlat,
}));

function todayIso(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function diff(overrides: Partial<AttendanceDiffOut> = {}): AttendanceDiffOut {
  return {
    date: todayIso(),
    compared: 1,
    matched: 0,
    rows: [],
    synced_at: "2026-08-10T19:00:00",
    sync_state: "idle",
    sync_error: null,
    remote_present: 1,
    remote_total: 1,
    local_present: 1,
    local_total: 1,
    ...overrides,
  };
}

beforeEach(() => {
  getAttendanceDiff.mockReset();
  syncNodavlat.mockReset();
  getAttendanceDiff.mockResolvedValue(diff());
  syncNodavlat.mockResolvedValue({ date: todayIso(), started: true });
});

function pressCompare() {
  fireEvent.click(screen.getByRole("button", { name: "Davomatni solishtirish" }));
}

describe("davlat tizimiga so'rov qachon ketadi", () => {
  it("bugungi kun tanlansa yangi nusxa olinadi", async () => {
    render(<NodavlatPage />);
    pressCompare();

    await waitFor(() => expect(getAttendanceDiff).toHaveBeenCalled());
    expect(syncNodavlat).toHaveBeenCalledWith("test-token", todayIso());
  });

  it("o'tgan kunda davlat tizimiga umuman borilmaydi", async () => {
    render(<NodavlatPage />);
    fireEvent.click(screen.getByLabelText("Oldingi kun"));
    pressCompare();

    await waitFor(() => expect(getAttendanceDiff).toHaveBeenCalled());
    expect(syncNodavlat).not.toHaveBeenCalled();
  });

  it("yangilash sinsa ham saqlangan nusxa ko'rsatiladi", async () => {
    syncNodavlat.mockRejectedValue(new Error("tarmoq uzildi"));
    render(<NodavlatPage />);
    pressCompare();

    await waitFor(() => expect(getAttendanceDiff).toHaveBeenCalled());
  });
});

describe("fon vazifasini kutish", () => {
  // Sinxronlash brauzer kutadigan vaqtdan uzoq davom etadi, shuning uchun
  // so'rov faqat ishni boshlaydi. Agar sahifa `running` holatini kutmasa,
  // admin har safar bo'sh natija ko'rib, "ishlamadi" deb o'ylardi — aslida
  // ma'lumot bir necha soniyadan keyin kelardi.
  it("`running` tugaguncha kutadi va keyin natijani ko'rsatadi", async () => {
    vi.useFakeTimers();
    getAttendanceDiff
      .mockResolvedValueOnce(diff({ sync_state: "running", synced_at: null }))
      .mockResolvedValueOnce(diff({ sync_state: "running", synced_at: null }))
      .mockResolvedValue(diff({ sync_state: "idle" }));

    render(<NodavlatPage />);
    pressCompare();

    await vi.advanceTimersByTimeAsync(10_000);
    vi.useRealTimers();

    expect(await screen.findByText(/Farq topilmadi/)).toBeInTheDocument();
    expect(getAttendanceDiff).toHaveBeenCalledTimes(3);
  });

  it("fondagi xatoni ko'rsatadi", async () => {
    // Xato fon vazifasida yuz beradi, ya'ni POST javobida emas — sababni
    // faqat shu maydondan bilib olamiz.
    getAttendanceDiff.mockResolvedValue(
      diff({ sync_state: "error", sync_error: "Login yoki parol noto'g'ri", synced_at: null })
    );
    render(<NodavlatPage />);
    pressCompare();

    expect(await screen.findByText(/Login yoki parol noto'g'ri/)).toBeInTheDocument();
  });
});

describe("kunning yakuni", () => {
  it("ikki tomonning kelganlar sonini ko'rsatadi", async () => {
    getAttendanceDiff.mockResolvedValue(
      diff({ remote_present: 43, remote_total: 114, local_present: 45, local_total: 116 })
    );
    render(<NodavlatPage />);
    pressCompare();

    expect(await screen.findByText("Davlat tizimida")).toBeInTheDocument();
    expect(screen.getByText("Bizda")).toBeInTheDocument();
    expect(screen.getByText("43")).toBeInTheDocument();
    expect(screen.getByText("45")).toBeInTheDocument();
    expect(screen.getByText(/114 ta boladan/)).toBeInTheDocument();
  });

  it("sonlar farq qilsa buni birinchi navbatda aytadi", async () => {
    getAttendanceDiff.mockResolvedValue(diff({ remote_present: 43, local_present: 45 }));
    render(<NodavlatPage />);
    pressCompare();

    expect(await screen.findByText(/2 taga farq qiladi/)).toBeInTheDocument();
    expect(screen.getByText(/bizda ko'proq/)).toBeInTheDocument();
  });

  it("sonlar teng bo'lsa buni ham aytadi", async () => {
    // "Farq yo'q" ni jimlik bilan ifodalash mumkin emas — admin sonlarni
    // o'zi solishtirib o'tirmasligi kerak.
    getAttendanceDiff.mockResolvedValue(diff({ remote_present: 43, local_present: 43 }));
    render(<NodavlatPage />);
    pressCompare();

    expect(await screen.findByText(/ikkala tizimda bir xil/)).toBeInTheDocument();
  });
});

describe("natijani ko'rsatish", () => {
  it("nusxa yo'q kunni 'farq yo'q' deb ko'rsatmaydi", async () => {
    // Bu ikkisi adashtirilsa, admin sinxronlanmagan kunni "hammasi joyida"
    // deb o'qib ketardi.
    getAttendanceDiff.mockResolvedValue(diff({ synced_at: null, compared: 0 }));
    render(<NodavlatPage />);
    pressCompare();

    expect(await screen.findByText(/sinxronlanmagan/)).toBeInTheDocument();
    expect(screen.queryByText(/Farq topilmadi/)).not.toBeInTheDocument();
  });

  it("nusxasi yo'q o'tgan kunni qo'lda olish mumkin", async () => {
    // Avtomatik yurish sinib qolgan kun aks holda butunlay yo'qolardi.
    getAttendanceDiff.mockResolvedValue(diff({ synced_at: null, compared: 0 }));
    render(<NodavlatPage />);
    fireEvent.click(screen.getByLabelText("Oldingi kun"));
    pressCompare();

    await screen.findByText(/sinxronlanmagan/);
    expect(syncNodavlat).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Bu kunni davlat tizimidan olish" }));
    await waitFor(() => expect(syncNodavlat).toHaveBeenCalledTimes(1));
  });

  it("farq bo'lmasa buni aytadi", async () => {
    render(<NodavlatPage />);
    pressCompare();

    expect(await screen.findByText(/Farq topilmadi/)).toBeInTheDocument();
  });

  it("farqlarni turi bo'yicha guruhlaydi", async () => {
    getAttendanceDiff.mockResolvedValue(
      diff({
        compared: 2,
        rows: [
          {
            kind: "status_mismatch",
            child_id: "c1",
            pinfl: "11111111111111",
            full_name: "Bola Birinchi",
            local_status: "absent",
            remote_status: "present",
            visit_time: "10:16:13",
            dismissed_at: null,
          },
          {
            kind: "no_pinfl",
            child_id: "c2",
            pinfl: null,
            full_name: "Bola Ikkinchi",
            local_status: "present",
            remote_status: null,
            visit_time: null,
            dismissed_at: null,
          },
        ],
      })
    );
    render(<NodavlatPage />);
    pressCompare();

    expect(await screen.findByText(/Ikki tizimda har xil belgilangan/)).toBeInTheDocument();
    expect(screen.getByText(/PINFL kiritilmagan/)).toBeInTheDocument();
    expect(screen.getByText("Bola Birinchi")).toBeInTheDocument();
    expect(screen.getByText(/Skaner: 10:16:13/)).toBeInTheDocument();
  });

  it("sana o'zgarganda oldingi natija ekranda qolmaydi", async () => {
    // Aks holda admin bir kunning farqlarini boshqa kunga tegishli deb o'qirdi.
    render(<NodavlatPage />);
    pressCompare();
    expect(await screen.findByText(/Farq topilmadi/)).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText("Oldingi kun"));

    expect(screen.queryByText(/Farq topilmadi/)).not.toBeInTheDocument();
  });
});
