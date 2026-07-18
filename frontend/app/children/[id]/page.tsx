"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { ApiError, type ChildDetailOut, getChild } from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

export default function ChildDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user, token, loading } = useCurrentUser();
  const [child, setChild] = useState<ChildDetailOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      setChild(await getChild(token, id));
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

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-black">
      <AppHeader active="/children" role={user.role} />

      <main className="mx-auto max-w-2xl px-6 py-10">
        <button
          onClick={() => router.push("/children")}
          className="mb-4 text-sm text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-50"
        >
          ← Bolalar ro&apos;yxatiga qaytish
        </button>

        {error && (
          <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
            {error}
          </p>
        )}

        {child && (
          <>
            <section className="rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
              <h2 className="text-base font-medium text-zinc-950 dark:text-zinc-50">
                {child.first_name} {child.last_name}
              </h2>
              <dl className="mt-4 grid grid-cols-2 gap-y-3 text-sm">
                <dt className="text-zinc-500 dark:text-zinc-400">Tug&apos;ilgan sana</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">{child.birth_date ?? "—"}</dd>

                <dt className="text-zinc-500 dark:text-zinc-400">Guruh</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">{child.group_name ?? "—"}</dd>

                <dt className="text-zinc-500 dark:text-zinc-400">Guvohnoma raqami</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">{child.birth_certificate_number ?? "—"}</dd>

                <dt className="text-zinc-500 dark:text-zinc-400">PINFL</dt>
                <dd className="text-zinc-900 dark:text-zinc-100">{child.pinfl ?? "—"}</dd>
              </dl>
            </section>

            <section className="mt-6 rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
              <h2 className="text-base font-medium text-zinc-950 dark:text-zinc-50">Ota-onalar</h2>
              <ul className="mt-3 flex flex-col gap-2">
                {child.parents.map((p) => (
                  <li key={p.id} className="flex justify-between text-sm">
                    <span className="text-zinc-900 dark:text-zinc-100">
                      {p.first_name} {p.last_name}
                    </span>
                    <span className="text-zinc-500 dark:text-zinc-400">{p.phone ?? "—"}</span>
                  </li>
                ))}
                {child.parents.length === 0 && (
                  <li className="text-sm text-zinc-400">Bog&apos;langan ota-ona yo&apos;q</li>
                )}
              </ul>
            </section>

            {user.role === "tenant_admin" && (
              <p className="mt-4 text-sm text-zinc-500 dark:text-zinc-400">
                Ota-onani bog&apos;lash uchun{" "}
                <Link href="/children" className="underline">
                  Bolalar
                </Link>{" "}
                sahifasidagi formadan foydalaning.
              </p>
            )}
          </>
        )}
      </main>
    </div>
  );
}
