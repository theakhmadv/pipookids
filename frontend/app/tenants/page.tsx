"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { ApiError, type TenantOut, createTenant, listTenants } from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

export default function TenantsPage() {
  const router = useRouter();
  const { user, token, loading } = useCurrentUser();
  const [tenants, setTenants] = useState<TenantOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [name, setName] = useState("");
  const [inn, setInn] = useState("");
  const [licenseNumber, setLicenseNumber] = useState("");
  const [address, setAddress] = useState("");
  const [phone, setPhone] = useState("");

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      setTenants(await listTenants(token));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token]);

  useEffect(() => {
    reload();
  }, [reload]);

  async function handleCreateTenant(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    try {
      await createTenant(token, {
        name,
        inn: inn || undefined,
        license_number: licenseNumber || undefined,
        address: address || undefined,
        phone: phone || undefined,
      });
      setName("");
      setInn("");
      setLicenseNumber("");
      setAddress("");
      setPhone("");
      setNotice("Bog'cha yaratildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Bog'cha yaratishda xatolik");
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-zinc-50 dark:bg-black">
        <p className="text-sm text-zinc-500 dark:text-zinc-400">Yuklanmoqda...</p>
      </div>
    );
  }
  if (!user) return null;

  if (user.role !== "super_admin") {
    return (
      <div className="min-h-screen bg-zinc-50 dark:bg-black">
        <AppHeader active="/tenants" role={user.role} />
        <main className="mx-auto max-w-2xl px-6 py-10">
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            Bu bo&apos;lim faqat super-admin uchun mavjud.
          </p>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-black">
      <AppHeader active="/tenants" role={user.role} />

      <main className="mx-auto max-w-2xl px-6 py-10">
        {error && (
          <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
            {error}
          </p>
        )}
        {notice && (
          <p className="mb-4 rounded-lg bg-emerald-50 px-4 py-2 text-sm text-emerald-700 dark:bg-emerald-950 dark:text-emerald-400">
            {notice}
          </p>
        )}

        <section className="mb-8 rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Bog&apos;cha qo&apos;shish</h2>
          <form onSubmit={handleCreateTenant} className="mt-3 flex flex-col gap-2">
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Bog'cha nomi"
              className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
            />
            <input
              value={inn}
              onChange={(e) => setInn(e.target.value)}
              placeholder="INN (STIR)"
              className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
            />
            <input
              value={licenseNumber}
              onChange={(e) => setLicenseNumber(e.target.value)}
              placeholder="Litsenziya raqami"
              className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
            />
            <input
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              placeholder="Manzil"
              className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
            />
            <input
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="Telefon raqami"
              className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
            />
            <button className="mt-1 rounded-lg bg-zinc-950 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200">
              Yaratish
            </button>
          </form>
        </section>

        <section className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Bog&apos;chalar</h2>
          <table className="mt-3 w-full text-left text-sm">
            <thead>
              <tr className="text-zinc-500 dark:text-zinc-400">
                <th className="pb-2 font-medium">Nomi</th>
                <th className="pb-2 font-medium">INN</th>
                <th className="pb-2 font-medium">Holat</th>
                <th className="pb-2 font-medium">Tarif</th>
              </tr>
            </thead>
            <tbody>
              {tenants.map((t) => (
                <tr
                  key={t.id}
                  onClick={() => router.push(`/tenants/${t.id}`)}
                  className="cursor-pointer border-t border-zinc-100 hover:bg-zinc-50 dark:border-zinc-900 dark:hover:bg-zinc-900"
                >
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">{t.name}</td>
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">{t.inn ?? "—"}</td>
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">{t.status}</td>
                  <td className="py-2 text-zinc-900 dark:text-zinc-100">{t.plan}</td>
                </tr>
              ))}
              {tenants.length === 0 && (
                <tr>
                  <td colSpan={4} className="py-4 text-center text-zinc-400">
                    Hozircha bog&apos;chalar yo&apos;q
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
