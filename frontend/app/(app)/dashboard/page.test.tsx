/**
 * Bosh sahifadagi «Davlat tizimi» bo'limi.
 *
 * Ikkita jimgina buziladigan qoida bor: bo'lim integratsiyasiz bog'chada
 * umuman chiqmasligi va bosh sahifani ochish davlat serveriga so'rov
 * yubormasligi kerak. Ikkalasi ham ekranga qarab sezilmaydi — birinchisi
 * begona bog'chada bo'sh kartochka bo'lib qolardi, ikkinchisi esa faqat
 * o'sha serverdagi ortiqcha yukda ko'rinardi.
 */

import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { AttendanceDiffOut } from "@/lib/api";
import DashboardPage from "./page";

const ADMIN = { id: "u1", role: "tenant_admin", first_name: "Admin" };

vi.mock("@/components/AuthProvider", () => ({
  useAuth: () => ({ user: ADMIN, token: "test-token", loading: false }),
}));

vi.mock("@/components/PeriodPicker", () => ({
  PERIOD_TITLES: { day: "Bugun", week: "Hafta", month: "Oy", year: "Yil" },
  PeriodPicker: () => null,
  usePeriodState: () => ({ period: "day", anchor: "2026-08-10", setPeriod: vi.fn() }),
}));

const { getPeriodSummary, getHealthSummary, getAttendanceDiff, syncNodavlat } = vi.hoisted(() => ({
  getPeriodSummary: vi.fn(),
  getHealthSummary: vi.fn(),
  getAttendanceDiff: vi.fn(),
  syncNodavlat: vi.fn(),
}));

vi.mock("@/lib/api", () => ({
  ApiError: class ApiError extends Error {},
  getPeriodSummary,
  getHealthSummary,
  getAttendanceDiff,
  syncNodavlat,
  getPlatformSummary: vi.fn(),
  getTelegramBotUsername: vi.fn().mockResolvedValue({ username: "bot" }),
}));

function diff(overrides: Partial<AttendanceDiffOut> = {}): AttendanceDiffOut {
  return {
    date: "2026-08-10",
    compared: 0,
    matched: 0,
    rows: [],
    synced_at: "2026-08-10T23:59:00Z",
    sync_state: "idle",
    sync_error: null,
    remote_present: 40,
    remote_review: 3,
    remote_rejected: 1,
    remote_absent: 70,
    remote_came: 43,
    remote_total: 114,
    local_present: 43,
    local_total: 116,
    ...overrides,
  };
}

beforeEach(() => {
  vi.clearAllMocks();
  getPeriodSummary.mockResolvedValue({
    date: "2026-08-10",
    period: "day",
    date_from: "2026-08-10",
    date_to: "2026-08-10",
    groups: [],
    total_present: 43,
    total_absent: 2,
    total_payment: "0",
  });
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
  getAttendanceDiff.mockResolvedValue(diff());
});

describe("bosh sahifadagi Davlat tizimi bo'limi", () => {
  it("to'rt holatni ko'rsatadi", async () => {
    render(<DashboardPage />);

    expect(await screen.findByText("Davlat tizimi")).toBeInTheDocument();
    expect(screen.getByText("Tekshiruvda")).toBeInTheDocument();
    expect(screen.getByText("Qabul qilinmagan")).toBeInTheDocument();
    expect(screen.getByText("Bo'lmagan")).toBeInTheDocument();
  });

  it("kunlik yakun mos kelsa buni aytadi", async () => {
    render(<DashboardPage />);

    expect(await screen.findByText(/ikkala tizimda bir xil/)).toBeInTheDocument();
  });

  it("yakun farq qilsa nechtaga farq qilishini aytadi", async () => {
    getAttendanceDiff.mockResolvedValue(diff({ remote_came: 43, local_present: 45 }));
    render(<DashboardPage />);

    expect(await screen.findByText(/2 taga farq qiladi/)).toBeInTheDocument();
    expect(screen.getByText(/bizda ko'proq/)).toBeInTheDocument();
  });

  it("nusxa olinmagan bo'lsa bo'lim umuman chiqmaydi", async () => {
    // Integratsiya sozlanmagan bog'chada bosh sahifada javobsiz bo'sh
    // kartochka qolmasligi kerak.
    getAttendanceDiff.mockResolvedValue(diff({ synced_at: null }));
    render(<DashboardPage />);

    await waitFor(() => expect(getAttendanceDiff).toHaveBeenCalled());
    expect(screen.queryByText("Davlat tizimi")).not.toBeInTheDocument();
  });

  it("so'rov sinsa bosh sahifa xato ko'rsatmaydi", async () => {
    getAttendanceDiff.mockRejectedValue(new Error("sozlanmagan"));
    render(<DashboardPage />);

    await waitFor(() => expect(getAttendanceDiff).toHaveBeenCalled());
    expect(screen.queryByText("Davlat tizimi")).not.toBeInTheDocument();
    expect(screen.queryByText(/xatolik/i)).not.toBeInTheDocument();
  });

  it("davlat tizimiga so'rov yubormaydi", async () => {
    // Bosh sahifa har ochilganda begona serverga chiqmasligi kerak —
    // u yerga chiqish har kecha bir marta bo'ladi.
    render(<DashboardPage />);

    await waitFor(() => expect(getAttendanceDiff).toHaveBeenCalled());
    expect(syncNodavlat).not.toHaveBeenCalled();
  });
});
