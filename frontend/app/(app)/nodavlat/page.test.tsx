/**
 * Bu sahifadagi eng muhim qoida ko'zga ko'rinmaydi: **o'tgan kunlar davlat
 * tizimiga so'rov yubormasligi kerak**. Ekranda ikkala holat ham bir xil
 * ko'rinadi — farqlar ro'yxati chiqadi — ya'ni qoida buzilsa, buni faqat
 * begona serverdagi ortiqcha yuk bilan bilib olardik. Shuning uchun u shu
 * yerda qadab qo'yilgan.
 */

import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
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
    remote_review: 0,
    remote_rejected: 0,
    remote_absent: 0,
    remote_came: 1,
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

// Soatni qaytarish testning oxirida emas, shu yerda: soat sinib qolgan test
// uni qaytarmasdan chiqib ketsa, undan keyingi hamma test `findBy*` da
// osilib qolardi — va sabab butunlay boshqa faylda ko'rinardi.
afterEach(() => {
  vi.useRealTimers();
});

/** Sahifa ochilishi bilan bazadan avtomatik yuklaydi, ya'ni tugma bir lahza
 * "Solishtirilmoqda..." bo'lib turadi. Bosishdan oldin shuni kutamiz. */
async function pressCompare() {
  fireEvent.click(await screen.findByRole("button", { name: "Davomatni solishtirish" }));
}

describe("davlat tizimiga so'rov qachon ketadi", () => {
  it("sahifa ochilganda bazadan o'zi yuklaydi, tashqariga chiqmaydi", async () => {
    // Tugma bosish shart emas: kunlik nusxa har kecha saqlanadi.
    render(<NodavlatPage />);

    await waitFor(() => expect(getAttendanceDiff).toHaveBeenCalledWith("test-token", todayIso()));
    expect(syncNodavlat).not.toHaveBeenCalled();
  });

  it("bugungi kunda tugma yangi nusxa oladi", async () => {
    render(<NodavlatPage />);
    await pressCompare();

    await waitFor(() => expect(syncNodavlat).toHaveBeenCalledWith("test-token", todayIso()));
  });

  it("o'tgan kunda tugma umuman ko'rsatilmaydi", async () => {
    // O'sha kun allaqachon yopilgan — davlat tizimiga borishning ma'nosi yo'q.
    render(<NodavlatPage />);
    await screen.findByRole("button", { name: "Davomatni solishtirish" });

    fireEvent.click(screen.getByLabelText("Oldingi kun"));

    await waitFor(() =>
      expect(
        screen.queryByRole("button", { name: "Davomatni solishtirish" })
      ).not.toBeInTheDocument()
    );
    expect(syncNodavlat).not.toHaveBeenCalled();
  });

  it("o'tgan kunga o'tilganda ma'lumot o'zi keladi", async () => {
    render(<NodavlatPage />);
    await screen.findByRole("button", { name: "Davomatni solishtirish" });
    getAttendanceDiff.mockClear();

    fireEvent.click(screen.getByLabelText("Oldingi kun"));

    await waitFor(() => expect(getAttendanceDiff).toHaveBeenCalled());
    expect(syncNodavlat).not.toHaveBeenCalled();
  });

  it("yangilash sinsa ham saqlangan nusxa ko'rsatiladi", async () => {
    syncNodavlat.mockRejectedValue(new Error("tarmoq uzildi"));
    render(<NodavlatPage />);
    await pressCompare();

    await waitFor(() => expect(getAttendanceDiff).toHaveBeenCalled());
  });
});

describe("fon vazifasini kutish", () => {
  // Sinxronlash brauzer kutadigan vaqtdan uzoq davom etadi, shuning uchun
  // so'rov faqat ishni boshlaydi. Agar sahifa `running` holatini kutmasa,
  // admin har safar bo'sh natija ko'rib, "ishlamadi" deb o'ylardi — aslida
  // ma'lumot bir necha soniyadan keyin kelardi.
  it("`running` tugaguncha kutadi va keyin natijani ko'rsatadi", async () => {
    // Tugma bosilmaydi: sahifa ochilishidagi avtomatik yuklash ham xuddi shu
    // siklga tushadi — kechasi sinxronlash ketayotgan payt shunday bo'ladi.
    vi.useFakeTimers();
    getAttendanceDiff
      .mockResolvedValueOnce(diff({ sync_state: "running", synced_at: null }))
      .mockResolvedValueOnce(diff({ sync_state: "running", synced_at: null }))
      .mockResolvedValue(diff({ sync_state: "idle" }));

    render(<NodavlatPage />);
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
    await pressCompare();

    expect(await screen.findByText(/Login yoki parol noto'g'ri/)).toBeInTheDocument();
  });
});

describe("kunning yakuni", () => {
  it("ikki tomonning kelganlar sonini ko'rsatadi", async () => {
    getAttendanceDiff.mockResolvedValue(
      diff({
        remote_present: 40,
        remote_review: 3,
        remote_came: 43,
        remote_total: 114,
        local_present: 45,
        local_total: 116,
      })
    );
    render(<NodavlatPage />);
    await pressCompare();

    expect(await screen.findByText("Davlat tizimida")).toBeInTheDocument();
    expect(screen.getByText("Bizda")).toBeInTheDocument();
    // Kartada "bo'lgan" emas, "bog'chada bo'lgan" soni turadi: 40 + 3.
    expect(screen.getByText("43")).toBeInTheDocument();
    expect(screen.getByText("45")).toBeInTheDocument();
    expect(screen.getByText(/114 ta boladan/)).toBeInTheDocument();
    // To'rt holatning taqsimoti ham ko'rinadi.
    expect(screen.getByText("Tekshiruvda")).toBeInTheDocument();
    expect(screen.getByText("Qabul qilinmagan")).toBeInTheDocument();
  });

  it("sonlar farq qilsa buni birinchi navbatda aytadi", async () => {
    getAttendanceDiff.mockResolvedValue(diff({ remote_came: 43, local_present: 45 }));
    render(<NodavlatPage />);
    await pressCompare();

    expect(await screen.findByText(/2 taga farq qiladi/)).toBeInTheDocument();
    expect(screen.getByText(/bizda ko'proq/)).toBeInTheDocument();
  });

  it("sonlar teng bo'lsa buni ham aytadi", async () => {
    // "Farq yo'q" ni jimlik bilan ifodalash mumkin emas — admin sonlarni
    // o'zi solishtirib o'tirmasligi kerak.
    getAttendanceDiff.mockResolvedValue(diff({ remote_came: 43, local_present: 43 }));
    render(<NodavlatPage />);
    await pressCompare();

    expect(await screen.findByText(/ikkala tizimda bir xil/)).toBeInTheDocument();
  });
});

describe("natijani ko'rsatish", () => {
  it("nusxa yo'q kunni 'farq yo'q' deb ko'rsatmaydi", async () => {
    // Bu ikkisi adashtirilsa, admin sinxronlanmagan kunni "hammasi joyida"
    // deb o'qib ketardi.
    getAttendanceDiff.mockResolvedValue(diff({ synced_at: null, compared: 0 }));
    render(<NodavlatPage />);
    await pressCompare();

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
    await pressCompare();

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
            local_group: "Tayyorlov guruh",
            remote_group: "Katta guruh",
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
            local_group: null,
            remote_group: null,
            visit_time: null,
            dismissed_at: null,
          },
        ],
      })
    );
    render(<NodavlatPage />);
    await pressCompare();

    expect(await screen.findByText(/Bittasida keldi, ikkinchisida kelmadi/)).toBeInTheDocument();
    expect(screen.getByText(/PINFL kiritilmagan/)).toBeInTheDocument();
    expect(screen.getByText("Bola Birinchi")).toBeInTheDocument();
    expect(screen.getByText(/Skaner: 10:16:13/)).toBeInTheDocument();
    // Guruhlar farqning eng ko'p uchraydigan sababi — ikkalasi ham ko'rinadi.
    expect(screen.getByText(/Bizdagi guruhi: Tayyorlov guruh/)).toBeInTheDocument();
    expect(screen.getByText(/Davlat tizimidagi guruhi: Katta guruh/)).toBeInTheDocument();
  });

  it("sana o'zgarganda oldingi kunning natijasi ekranda qolmaydi", async () => {
    // Aks holda admin bir kunning farqlarini boshqa kunga tegishli deb o'qirdi.
    render(<NodavlatPage />);
    expect(await screen.findByText(/Farq topilmadi/)).toBeInTheDocument();

    getAttendanceDiff.mockResolvedValue(
      diff({ compared: 0, matched: 0, synced_at: null, remote_total: 0 })
    );
    fireEvent.click(screen.getByLabelText("Oldingi kun"));

    expect(await screen.findByText(/sinxronlanmagan/)).toBeInTheDocument();
    expect(screen.queryByText(/Farq topilmadi/)).not.toBeInTheDocument();
  });
});
