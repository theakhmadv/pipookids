"use client";

import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { ApiError, type UserDetailOut, getUser } from "@/lib/api";
import { ROLE_LABELS } from "@/lib/roles";
import { useCurrentUser } from "@/lib/useCurrentUser";

export default function StaffDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user, token, loading } = useCurrentUser();
  const [person, setPerson] = useState<UserDetailOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      setPerson(await getUser(token, id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, id]);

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
        <AppHeader active="/staff" role={user.role} />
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
      <AppHeader active="/staff" role={user.role} />

      <main className="mx-auto max-w-2xl px-6 py-10">
        <button
          onClick={() => router.push("/staff")}
          className="mb-4 text-sm text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-50"
        >
          ← Xodimlar ro&apos;yxatiga qaytish
        </button>

        {error && (
          <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
            {error}
          </p>
        )}

        {person && (
          <>
            <section className="rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
              <h2 className="text-base font-medium text-zinc-950 dark:text-zinc-50">
                {person.first_name} {person.last_name}
              </h2>
              <dl className="mt-4 grid grid-cols-2 gap-y-3 text-sm">
                <dt className="text-zinc-500 dark:text-zinc-400">Rol</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">{ROLE_LABELS[person.role] ?? person.role}</dd>

                <dt className="text-zinc-500 dark:text-zinc-400">Tug&apos;ilgan sana</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">{person.birth_date ?? "—"}</dd>

                <dt className="text-zinc-500 dark:text-zinc-400">Email</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">{person.email ?? "—"}</dd>

                <dt className="text-zinc-500 dark:text-zinc-400">Telefon</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">{person.phone ?? "—"}</dd>

                <dt className="text-zinc-500 dark:text-zinc-400">Pasport seriya raqami</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">{person.passport_series ?? "—"}</dd>

                <dt className="text-zinc-500 dark:text-zinc-400">PINFL</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">{person.pinfl ?? "—"}</dd>

                {person.role === "teacher" && (
                  <>
                    <dt className="text-zinc-500 dark:text-zinc-400">Guruh</dt>
                    <dd className="text-zinc-900 dark:text-zinc-100">{person.group_name ?? "—"}</dd>
                  </>
                )}
              </dl>
            </section>

            {person.role === "parent" && (
              <section className="mt-6 rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
                <h2 className="text-base font-medium text-zinc-950 dark:text-zinc-50">Farzandlari</h2>
                <ul className="mt-3 flex flex-col gap-2">
                  {person.children.map((c) => (
                    <li key={c.id} className="text-sm text-zinc-900 dark:text-zinc-100">
                      {c.first_name} {c.last_name}
                    </li>
                  ))}
                  {person.children.length === 0 && (
                    <li className="text-sm text-zinc-400">Bog&apos;langan farzand yo&apos;q</li>
                  )}
                </ul>
              </section>
            )}
          </>
        )}
      </main>
    </div>
  );
}
