/**
 * Bekor qilish menyusi uchun testlar.
 *
 * Hamshira ro'yxatni tez to'ldiradi va kelmagan bolaga adashib teri yoki
 * harorat qo'yib yuborishi mumkin. Menyu ko'rinmay qolsa yoki bo'sh qatorda
 * ham chiqaversa — ikkalasi ham ko'z bilan darrov sezilmaydi, chunki sahifa
 * qolgan hamma ishini bajaraveradi.
 */

import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import HealthPage from "./page";

const NURSE = { id: "u1", role: "nurse", first_name: "Hamshira" };

vi.mock("@/components/AuthProvider", () => ({
  useAuth: () => ({ user: NURSE, token: "test-token", loading: false }),
}));

vi.mock("@/lib/useAutoReload", () => ({
  useAutoReload: (reload: () => void) => {
    // Sahifa odatda ko'rinadigan bo'lganda qayta yuklaydi; testda bir marta
    // chaqirish yetarli.
    vi.waitFor(() => undefined);
    reload();
  },
}));

const { listGroups, listChildren, listHealthChecks, listPresentChildren, clearHealthCheck } =
  vi.hoisted(() => ({
    listGroups: vi.fn(),
    listChildren: vi.fn(),
    listHealthChecks: vi.fn(),
    listPresentChildren: vi.fn(),
    clearHealthCheck: vi.fn(),
  }));

vi.mock("@/lib/api", () => ({
  ApiError: class ApiError extends Error {},
  FEVER_THRESHOLD: 37.0,
  MIN_TEMPERATURE: 34.0,
  MAX_TEMPERATURE: 42.0,
  listGroups,
  listChildren,
  listHealthChecks,
  listPresentChildren,
  clearHealthCheck,
  markHealthCheck: vi.fn(),
  markHealthCheckBulk: vi.fn(),
}));

function todayIso(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

const CHILD = {
  id: "c1",
  first_name: "Test",
  last_name: "Bola",
  middle_name: null,
  group_id: "g1",
  pinfl: null,
  birth_date: null,
  created_at: "2026-01-01T00:00:00",
  is_active: true,
};

beforeEach(() => {
  vi.clearAllMocks();
  listGroups.mockResolvedValue([{ id: "g1", name: "Kichik guruh", age_range: null, teacher_id: null }]);
  listChildren.mockResolvedValue([CHILD]);
  listHealthChecks.mockResolvedValue([]);
  // Davomat belgilangan va bola kelgan — ro'yxat cheklovi yo'lda turmasin.
  listPresentChildren.mockResolvedValue({ date: todayIso(), child_ids: ["c1"], marked_total: 1 });
  clearHealthCheck.mockResolvedValue(null);
});

function healthRecord(fields: Record<string, unknown>) {
  return [
    {
      id: "h1",
      child_id: "c1",
      date: todayIso(),
      skin_status: null,
      temperature: null,
      temperature_status: null,
      comment: null,
      marked_by: "u1",
      ...fields,
    },
  ];
}

describe("bekor qilish menyusi", () => {
  it("belgilanmagan bolada umuman chiqmaydi", async () => {
    // Bo'sh qatorda uch nuqta turishi ro'yxatni shovqinga to'ldirardi va
    // bosilganda hech narsa qilmasdi.
    render(<HealthPage />);

    await waitFor(() => expect(listChildren).toHaveBeenCalled());
    expect(screen.queryByLabelText("Amallar")).not.toBeInTheDocument();
  });

  it("teri belgilangan bo'lsa chiqadi", async () => {
    listHealthChecks.mockResolvedValue(healthRecord({ skin_status: "clean" }));
    render(<HealthPage />);

    await waitFor(() => expect(screen.getAllByLabelText("Amallar").length).toBeGreaterThan(0));
  });

  it("faqat harorat kiritilgan bo'lsa ham chiqadi", async () => {
    listHealthChecks.mockResolvedValue(
      healthRecord({ temperature: "36.6", temperature_status: "normal" })
    );
    render(<HealthPage />);

    await waitFor(() => expect(screen.getAllByLabelText("Amallar").length).toBeGreaterThan(0));
  });

  it("bosilganda yozuvni bekor qiladi", async () => {
    listHealthChecks.mockResolvedValue(
      healthRecord({ skin_status: "clean", temperature: "36.6", temperature_status: "normal" })
    );
    render(<HealthPage />);

    await waitFor(() => expect(screen.getAllByLabelText("Amallar").length).toBeGreaterThan(0));
    fireEvent.click(screen.getAllByLabelText("Amallar")[0]);
    fireEvent.click(await screen.findByText("Bekor qilish"));

    await waitFor(() =>
      expect(clearHealthCheck).toHaveBeenCalledWith("test-token", {
        child_id: "c1",
        date: todayIso(),
      })
    );
  });
});
