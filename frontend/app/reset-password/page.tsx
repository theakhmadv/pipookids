"use client";

import { GraduationCap } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { ApiError, confirmPasswordReset } from "@/lib/api";

function ResetPasswordForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const token = searchParams.get("token") ?? "";

  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);

    if (newPassword !== confirmPassword) {
      setError("Parollar mos kelmadi");
      return;
    }

    setLoading(true);
    try {
      await confirmPasswordReset(token, newPassword);
      setDone(true);
      setTimeout(() => router.push("/sign-in"), 2000);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Parolni tiklashda xatolik yuz berdi");
    } finally {
      setLoading(false);
    }
  }

  if (!token) {
    return (
      <p className="mt-4 text-sm text-[var(--color-danger)]">
        Havola yaroqsiz. Qaytadan{" "}
        <Link href="/forgot-password" className="text-[var(--color-brand)] underline">
          parolni tiklash
        </Link>{" "}
        so&apos;rovini yuboring.
      </p>
    );
  }

  if (done) {
    return (
      <p className="mt-4 text-sm text-[var(--color-muted)]">
        Parolingiz muvaffaqiyatli yangilandi. Kirish sahifasiga yo&apos;naltirilmoqdasiz...
      </p>
    );
  }

  return (
    <form onSubmit={handleSubmit} className="mt-6 flex flex-col gap-4">
      <div className="flex flex-col gap-1.5">
        <label htmlFor="newPassword" className="text-sm font-medium text-black dark:text-zinc-200">
          Yangi parol
        </label>
        <input
          id="newPassword"
          type="password"
          required
          minLength={8}
          value={newPassword}
          onChange={(e) => setNewPassword(e.target.value)}
          className="rounded-lg border border-[var(--color-panel-border)] px-3 py-2 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          placeholder="••••••••"
        />
      </div>

      <div className="flex flex-col gap-1.5">
        <label htmlFor="confirmPassword" className="text-sm font-medium text-black dark:text-zinc-200">
          Yangi parolni takrorlang
        </label>
        <input
          id="confirmPassword"
          type="password"
          required
          minLength={8}
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          className="rounded-lg border border-[var(--color-panel-border)] px-3 py-2 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
          placeholder="••••••••"
        />
      </div>

      {error && <p className="text-sm text-[var(--color-danger)]">{error}</p>}

      <button
        type="submit"
        disabled={loading}
        className="mt-2 rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
      >
        {loading ? "Saqlanmoqda..." : "Parolni yangilash"}
      </button>
    </form>
  );
}

export default function ResetPasswordPage() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-[var(--color-panel)] px-4 dark:bg-black">
      <div className="animate-page-in w-full max-w-sm rounded-2xl border border-[var(--color-panel-border)] bg-white p-8 shadow-sm dark:border-zinc-800 dark:bg-zinc-950">
        <div className="flex items-center gap-3">
          <GraduationCap className="size-8 shrink-0 text-black dark:text-white" strokeWidth={1.75} />
          <h1 className="text-2xl font-bold text-black dark:text-white">Yangi parol o&apos;rnatish</h1>
        </div>
        <Suspense fallback={null}>
          <ResetPasswordForm />
        </Suspense>
      </div>
    </div>
  );
}
