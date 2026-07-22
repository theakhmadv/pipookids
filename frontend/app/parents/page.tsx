"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { ApiError, type UserOut, listUsers } from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

export default function ParentsPage() {
  const router = useRouter();
  const { user, token, loading } = useCurrentUser();
  const [parents, setParents] = useState<UserOut[]>([]);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      const usersData = await listUsers(token, "parent");
      setParents(usersData);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token]);

  useEffect(() => {
    reload();
  }, [reload]);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-zinc-50 dark:bg-black">
        <p className="text-sm text-zinc-500 dark:text-zinc-400">Yuklanmoqda...</p>
      </div>
    );
  }
  if (!user) return null;

  if (user.role !== "tenant_admin") {
    return (
      <div className="min-h-screen bg-zinc-50 dark:bg-black">
        <AppHeader active="/parents" role={user.role} />
        <main className="mx-auto max-w-2xl px-6 py-10">
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            Bu bo&apos;lim faqat bog&apos;cha admin uchun mavjud.
          </p>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-black">
      <AppHeader active="/parents" role={user.role} />

      <main className="mx-auto max-w-2xl px-6 py-10">
        {error && (
          <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
            {error}
          </p>
        )}

        <section className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Ota-onalar</h2>
          <table className="mt-3 w-full text-left text-sm">
            <thead>
              <tr className="text-zinc-500 dark:text-zinc-400">
                <th className="pb-2 font-medium">F.I.Sh.</th>
                <th className="pb-2 font-medium">Telefon</th>
                <th className="pb-2 font-medium">PINFL</th>
              </tr>
            </thead>
            <tbody>
              {parents.map((p) => (
                <tr
                  key={p.id}
                  onClick={() => router.push(`/staff/${p.id}`)}
                  className="cursor-pointer border-t border-zinc-100 hover:bg-zinc-50 dark:border-zinc-900 dark:hover:bg-zinc-900"
                >
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">
                    {[p.first_name, p.middle_name, p.last_name].filter(Boolean).join(" ") || "—"}
                  </td>
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">{p.phone ?? "—"}</td>
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">{p.pinfl ?? "—"}</td>
                </tr>
              ))}
              {parents.length === 0 && (
                <tr>
                  <td colSpan={3} className="py-4 text-center text-zinc-400">
                    Hozircha ota-ona yo&apos;q
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </section>
      </main>
    </div>
  );
}
