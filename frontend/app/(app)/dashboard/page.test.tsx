/**
 * Bosh sahifadagi davomat foizi.
 *
 * Foiz noto'g'ri bo'lsa ham ekran xato ko'rsatmaydi — son shunchaki boshqa
 * bo'ladi va uni ko'z bilan tekshirish uchun har bir bolani sanab chiqish
 * kerak. Shuning uchun maxraj va yaxlitlash shu yerda qadab qo'yilgan.
 */

import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { TodaySummaryOut } from "@/lib/api";
import DashboardPage from "./page";

const TEACHER = { id: "u1", role: "teacher", first_name: "Tarbiyachi" };

vi.mock("@/components/AuthProvider", () => ({
  useAuth: () => ({ user: TEACHER, token: "test-token", loading: false }),
}));

vi.mock("@/components/PeriodPicker", () => ({
  PERIOD_TITLES: { day: "Bugun", week: "Hafta", month: "Oy", year: "Yil" },
  PeriodPicker: () => null,
  usePeriodState: () => ({ period: "day", anchor: "2026-08-10", setPeriod: vi.fn() }),
}));

const { getPeriodSummary, getHealthSummary, getAttendanceDiff } = vi.hoisted(() => ({
  getPeriodSummary: vi.fn(),
  getHealthSummary: vi.fn(),
  getAttendanceDiff: vi.fn(),
}));

vi.mock("@/lib/api", () => ({
  ApiError: class ApiError extends Error {},
  getPeriodSummary,
  getHealthSummary,
  getAttendanceDiff,
  getPlatformSummary: vi.fn(),
  getTelegramBotUsername: vi.fn().mockResolvedValue({ username: "bot" }),
}));

function summary(overrides: Partial<TodaySummaryOut> = {}): TodaySummaryOut {
  return {
    date: "2026-08-10",
    period: "day",
    date_from: "2026-08-10",
    date_to: "2026-08-10",
    groups: [],
    total_present: 0,
    total_absent: 0,
    total_payment: "0",
    total_children: 0,
    ...overrides,
  };
}

beforeEach(() => {
  vi.clearAllMocks();
  getHealthSummary.mockResolvedValue({
    period: "day",
    date_from: "2026-08-10",
    date_to: "2026-08-10",
    groups: [],
    total_checked: 0,
    total_skin_issues: 0,
    total_fever: 0,
    total_active_children: 0,
    days_with_checks: 0,
  });
  getAttendanceDiff.mockRejectedValue(new Error("sozlanmagan"));
});

describe("tarbiyachining davomat foizi", () => {
  it("belgilangan bolalardan hisoblanadi", async () => {
    // 18 keldi, 2 kelmadi → 20 belgidan 90%.
    getPeriodSummary.mockResolvedValue(
      summary({ total_present: 18, total_absent: 2, total_children: 23 })
    );
    render(<DashboardPage />);

    expect(await screen.findByText("90%")).toBeInTheDocument();
  });

  it("belgilanmagan bolalar sonini aytadi", async () => {
    // 23 boladan 20 tasi belgilangan. Qolgan 3 tasi jimgina yo'qolmasligi
    // kerak: aks holda to'liq bo'lmagan rasm to'liq bo'lib o'qiladi.
    getPeriodSummary.mockResolvedValue(
      summary({ total_present: 18, total_absent: 2, total_children: 23 })
    );
    render(<DashboardPage />);

    expect(await screen.findByText(/yana 3 tasi belgilanmagan/)).toBeInTheDocument();
  });

  it("hammasi belgilangan bo'lsa buni ham aytadi", async () => {
    getPeriodSummary.mockResolvedValue(
      summary({ total_present: 20, total_absent: 3, total_children: 23 })
    );
    render(<DashboardPage />);

    expect(await screen.findByText(/hammasi belgilangan/)).toBeInTheDocument();
  });

  it("hech narsa belgilanmagan bo'lsa foiz ko'rsatilmaydi", async () => {
    // Nolga bo'lish o'rniga "—". "0%" deb ko'rsatish "hech kim kelmadi"
    // degan boshqacha xabar bo'lardi.
    getPeriodSummary.mockResolvedValue(summary({ total_children: 23 }));
    render(<DashboardPage />);

    await waitFor(() => expect(getPeriodSummary).toHaveBeenCalled());
    expect(await screen.findByText(/davomat belgilanmagan/)).toBeInTheDocument();
    expect(screen.queryByText("0%")).not.toBeInTheDocument();
  });

  it("«Kelmadi» sababli kelmaganlarni ham o'z ichiga olishini aytadi", async () => {
    // Sababli — kelmagan. Ilgari u kelganlar qatorida turib foizni
    // ko'tarardi, endi kelmaganlar tomonida va buni yozib qo'yish shart.
    getPeriodSummary.mockResolvedValue(
      summary({ total_present: 18, total_absent: 2, total_children: 20 })
    );
    render(<DashboardPage />);

    expect(await screen.findByText(/Sababli kelmaganlar ham shu yerda/)).toBeInTheDocument();
  });
});
