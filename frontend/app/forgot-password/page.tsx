"use client";

import { GraduationCap } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { ApiError, requestPasswordReset } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [sent, setSent] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await requestPasswordReset(email);
      setSent(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "So'rov yuborishda xatolik yuz berdi");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[var(--color-panel)] px-4 dark:bg-black">
      <div className="animate-page-in w-full max-w-sm rounded-2xl border border-[var(--color-panel-border)] bg-white p-8 shadow-sm dark:border-zinc-800 dark:bg-zinc-950">
        <div className="flex items-center gap-3">
          <GraduationCap className="size-8 shrink-0 text-black dark:text-white" strokeWidth={1.75} />
          <h1 className="text-2xl font-bold text-black dark:text-white">Parolni tiklash</h1>
        </div>

        {sent ? (
          <p className="mt-4 text-sm text-[var(--color-muted)]">
            Agar bu email tizimda ro&apos;yxatdan o&apos;tgan bo&apos;lsa, unga parolni tiklash havolasi yuborildi.
            Xatlar qutingizni tekshiring.
          </p>
        ) : (
          <>
            <p className="mt-1 text-sm text-[var(--color-muted)]">
              Admin emailingizni kiriting — tiklash havolasi shu emailga yuboriladi.
            </p>
            <form onSubmit={handleSubmit} className="mt-6 flex flex-col gap-4">
              <div className="flex flex-col gap-1.5">
                <label htmlFor="email" className="text-sm font-medium text-black dark:text-zinc-200">
                  Email
                </label>
                <input
                  id="email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="rounded-lg border border-[var(--color-panel-border)] px-3 py-2 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                  placeholder="admin@bogcha.uz"
                />
              </div>

              {error && <p className="text-sm text-[var(--color-danger)]">{error}</p>}

              <button
                type="submit"
                disabled={loading}
                className="mt-2 rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
              >
                {loading ? "Yuborilmoqda..." : "Tiklash havolasini yuborish"}
              </button>
            </form>
          </>
        )}

        <p className="mt-6 text-center text-sm text-[var(--color-muted)]">
          <Link href="/sign-in" className="font-medium text-[var(--color-brand)] underline">
            Kirish sahifasiga qaytish
          </Link>
        </p>
      </div>
    </div>
  );
}
