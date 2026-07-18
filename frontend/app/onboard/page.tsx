"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ApiError, onboardTenant } from "@/lib/api";
import { storeTokens } from "@/lib/auth";

export default function OnboardPage() {
  const router = useRouter();
  const [tenantName, setTenantName] = useState("");
  const [adminEmail, setAdminEmail] = useState("");
  const [adminPhone, setAdminPhone] = useState("");
  const [adminPassword, setAdminPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const result = await onboardTenant({
        tenant_name: tenantName,
        admin_email: adminEmail,
        admin_phone: adminPhone || undefined,
        admin_password: adminPassword,
      });
      storeTokens(result.access_token, result.refresh_token);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ro'yxatdan o'tishda xatolik yuz berdi");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-zinc-50 px-4 dark:bg-black">
      <div className="w-full max-w-sm rounded-2xl border border-zinc-200 bg-white p-8 shadow-sm dark:border-zinc-800 dark:bg-zinc-950">
        <h1 className="text-2xl font-semibold text-zinc-950 dark:text-zinc-50">PipooKids</h1>
        <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">Bog&apos;changizni ro&apos;yxatdan o&apos;tkazing</p>

        <form onSubmit={handleSubmit} className="mt-6 flex flex-col gap-4">
          <div className="flex flex-col gap-1.5">
            <label htmlFor="tenantName" className="text-sm font-medium text-zinc-700 dark:text-zinc-300">
              Bog&apos;cha nomi
            </label>
            <input
              id="tenantName"
              required
              value={tenantName}
              onChange={(e) => setTenantName(e.target.value)}
              className="rounded-lg border border-zinc-300 px-3 py-2 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              placeholder="Quyosh bog'chasi"
            />
          </div>

          <div className="flex flex-col gap-1.5">
            <label htmlFor="adminEmail" className="text-sm font-medium text-zinc-700 dark:text-zinc-300">
              Admin email
            </label>
            <input
              id="adminEmail"
              type="email"
              required
              value={adminEmail}
              onChange={(e) => setAdminEmail(e.target.value)}
              className="rounded-lg border border-zinc-300 px-3 py-2 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              placeholder="admin@bogcha.uz"
            />
          </div>

          <div className="flex flex-col gap-1.5">
            <label htmlFor="adminPhone" className="text-sm font-medium text-zinc-700 dark:text-zinc-300">
              Telefon (ixtiyoriy)
            </label>
            <input
              id="adminPhone"
              value={adminPhone}
              onChange={(e) => setAdminPhone(e.target.value)}
              className="rounded-lg border border-zinc-300 px-3 py-2 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              placeholder="+998 90 123 45 67"
            />
          </div>

          <div className="flex flex-col gap-1.5">
            <label htmlFor="adminPassword" className="text-sm font-medium text-zinc-700 dark:text-zinc-300">
              Parol
            </label>
            <input
              id="adminPassword"
              type="password"
              required
              minLength={8}
              value={adminPassword}
              onChange={(e) => setAdminPassword(e.target.value)}
              className="rounded-lg border border-zinc-300 px-3 py-2 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              placeholder="Kamida 8 ta belgi"
            />
          </div>

          {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}

          <button
            type="submit"
            disabled={loading}
            className="mt-2 rounded-lg bg-zinc-950 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-zinc-800 disabled:opacity-50 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200"
          >
            {loading ? "Yaratilmoqda..." : "Ro'yxatdan o'tish"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-zinc-500 dark:text-zinc-400">
          Hisobingiz bormi?{" "}
          <Link href="/sign-in" className="font-medium text-zinc-900 underline dark:text-zinc-100">
            Kirish
          </Link>
        </p>
      </div>
    </div>
  );
}
