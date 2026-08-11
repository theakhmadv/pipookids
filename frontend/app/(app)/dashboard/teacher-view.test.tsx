/**
 * Tarbiyachining bosh sahifasi — "kelmagan" kartochkasi.
 *
 * Kunlik ko'rinishda "kelmaganlar" belgilangan yozuvlardan emas, guruh
 * ro'yxatidan chiqadi (server hisoblaydi), ya'ni ikkala son qo'shilib butun
 * guruhni beradi va foiz shu guruhdan olinadi. Uzunroq davrda esa faqat
 * qo'yilgan belgilar sanaladi — izoh boshqacha bo'lishi kerak.
 */

import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import DashboardPage from "./page";

const TEACHER = { id: "u2", role: "teacher", first_name: "Tarbiyachi" };

vi.mock("@/components/AuthProvider", () => ({
  useAuth: () => ({ user: TEACHER, token: "test-token", loading: false }),
}));

const { periodState } = vi.hoisted(() => ({
  periodState: { period: "day", anchor: "2026-08-10", setPeriod: vi.fn() },
}));

vi.mock("@/components/PeriodPicker", () => ({
  PERIOD_TITLES: { day: "Bugun", week: "Hafta", month: "Oy", year: "Yil" },
  PeriodPicker: () => null,
  usePeriodState: () => periodState,
}));

const { getPeriodSummary, getHealthSummary } = vi.hoisted(() => ({
  getPeriodSummary: vi.fn(),
  getHealthSummary: vi.fn(),
}));

vi.mock("@/lib/api", () => ({
  ApiError: class ApiError extends Error {},
  getPeriodSummary,
  getHealthSummary,
  getAttendanceDiff: vi.fn(),
  syncNodavlat: vi.fn(),
  getPlatformSummary: vi.fn(),
  getTelegramBotUsername: vi.fn().mockResolvedValue({ username: "bot" }),
}));

function summary(overrides: Record<string, unknown> = {}) {
  return {
    date: "2026-08-10",
    period: "day",
    date_from: "2026-08-10",
    date_to: "2026-08-10",
    groups: [],
    total_present: 15,
    total_absent: 8,
    total_payment: "0",
    ...overrides,
  };
}

beforeEach(() => {
  vi.clearAllMocks();
  periodState.period = "day";
  getPeriodSummary.mockResolvedValue(summary());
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
});

describe("tarbiyachining kunlik ko'rinishi", () => {
  it("kelmaganlar sonini ko'rsatadi", async () => {
    render(<DashboardPage />);

    expect(await screen.findByText("Kelmagan bolalar")).toBeInTheDocument();
    expect(screen.getByText("8")).toBeInTheDocument();
  });

  it("foiz butun guruhdan olinganini aytadi", async () => {
    render(<DashboardPage />);

    // 15 + 8 = 23 — guruhdagi hamma bola.
    expect(await screen.findByText("65%")).toBeInTheDocument();
    expect(screen.getByText("23 ta boladan")).toBeInTheDocument();
  });
});

describe("tarbiyachining haftalik ko'rinishi", () => {
  it("kunlarni va qo'yilgan belgilarni sanaydi", async () => {
    periodState.period = "week";
    getPeriodSummary.mockResolvedValue(
      summary({ period: "week", date_from: "2026-08-10", date_to: "2026-08-16" })
    );
    render(<DashboardPage />);

    expect(await screen.findByText("Kelmagan kunlar")).toBeInTheDocument();
    // Bola-kunlar sonini ko'rsatish tushuntirmaydi — maxraj nima ekani aytiladi.
    expect(screen.getByText("Davomat olingan kunlar bo'yicha")).toBeInTheDocument();
  });
});
