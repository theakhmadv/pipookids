"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { getMe, type UserOut } from "@/lib/api";
import { clearTokens, getAccessToken } from "@/lib/auth";

const ROLE_LABELS: Record<string, string> = {
  super_admin: "Super-admin",
  tenant_admin: "Bog'cha admin",
  teacher: "Tarbiyachi",
  parent: "Ota-ona",
};

export default function DashboardPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserOut | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = getAccessToken();
    if (!token) {
      router.replace("/sign-in");
      return;
    }

    getMe(token)
      .then(setUser)
      .catch(() => {
        clearTokens();
        router.replace("/sign-in");
      })
      .finally(() => setLoading(false));
  }, [router]);

  function handleSignOut() {
    clearTokens();
    router.replace("/sign-in");
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-zinc-50 dark:bg-black">
        <p className="text-sm text-zinc-500 dark:text-zinc-400">Yuklanmoqda...</p>
      </div>
    );
  }

  if (!user) return null;

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-black">
      <header className="flex items-center justify-between border-b border-zinc-200 bg-white px-6 py-4 dark:border-zinc-800 dark:bg-zinc-950">
        <h1 className="text-lg font-semibold text-zinc-950 dark:text-zinc-50">PipooKids</h1>
        <button
          onClick={handleSignOut}
          className="text-sm font-medium text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-50"
        >
          Chiqish
        </button>
      </header>

      <main className="mx-auto max-w-2xl px-6 py-10">
        <div className="rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="text-base font-medium text-zinc-950 dark:text-zinc-50">
            Xush kelibsiz, {user.email}
          </h2>
          <dl className="mt-4 grid grid-cols-2 gap-y-3 text-sm">
            <dt className="text-zinc-500 dark:text-zinc-400">Rol</dt>
            <dd className="text-zinc-900 dark:text-zinc-100">{ROLE_LABELS[user.role] ?? user.role}</dd>

            <dt className="text-zinc-500 dark:text-zinc-400">Telefon</dt>
            <dd className="text-zinc-900 dark:text-zinc-100">{user.phone ?? "—"}</dd>

            <dt className="text-zinc-500 dark:text-zinc-400">Tenant ID</dt>
            <dd className="truncate text-zinc-900 dark:text-zinc-100">{user.tenant_id ?? "—"}</dd>
          </dl>
        </div>
      </main>
    </div>
  );
}
