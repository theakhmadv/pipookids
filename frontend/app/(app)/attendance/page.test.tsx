import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import AttendancePage from "./page";

const TEACHER = { id: "u1", role: "teacher", first_name: "Tarbiyachi" };

vi.mock("@/components/AuthProvider", () => ({
  useAuth: () => ({ user: TEACHER, token: "test-token", loading: false }),
}));

vi.mock("@/lib/useAutoReload", () => ({
  useAutoReload: (reload: () => void) => {
    vi.waitFor(() => undefined);
    reload();
  },
}));

const { listGroups, listChildren, listAttendance } = vi.hoisted(() => ({
  listGroups: vi.fn(),
  listChildren: vi.fn(),
  listAttendance: vi.fn(),
}));

vi.mock("@/lib/api", () => ({
  ApiError: class ApiError extends Error {},
  listGroups,
  listChildren,
  listAttendance,
  markAttendance: vi.fn(),
  markAttendanceBulk: vi.fn(),
}));

const ACTIVE_CHILD = {
  id: "c1",
  first_name: "Faol",
  last_name: "Bola",
  middle_name: null,
  group_id: "g1",
  pinfl: null,
  birth_date: null,
  birth_certificate_number: null,
  created_at: "2026-01-01T00:00:00",
  is_active: true,
};

const INACTIVE_CHILD = {
  id: "c2",
  first_name: "Nofaol",
  last_name: "Bola",
  middle_name: null,
  group_id: "g1",
  pinfl: null,
  birth_date: null,
  birth_certificate_number: null,
  created_at: "2026-01-01T00:00:00",
  is_active: false,
};

beforeEach(() => {
  vi.clearAllMocks();
  listGroups.mockResolvedValue([]);
  listChildren.mockResolvedValue([ACTIVE_CHILD, INACTIVE_CHILD]);
  listAttendance.mockResolvedValue([]);
});

describe("Davomat sahifasi — faol bolalar", () => {
  it("serverdan faqat faol bolalarni so'raydi va ro'yxatda nofaol bolalarni ko'rsatmaydi", async () => {
    render(<AttendancePage />);

    await waitFor(() =>
      expect(listChildren).toHaveBeenCalledWith("test-token", {
        groupId: undefined,
        isActive: true,
        limit: 500,
      })
    );

    await screen.findAllByText("Faol Bola");
    expect(screen.queryAllByText("Nofaol Bola")).toHaveLength(0);
  });
});
