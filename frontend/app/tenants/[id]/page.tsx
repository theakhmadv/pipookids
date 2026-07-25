"use client";

import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { RowActionsMenu } from "@/components/RowActionsMenu";
import { SidePanel } from "@/components/SidePanel";
import { StatusBadge } from "@/components/StatusBadge";
import {
  ApiError,
  type TenantAdminOut,
  type TenantDetailOut,
  createTenantAdmin,
  deleteTenantAdmin,
  getTenant,
  updateTenant,
  updateTenantAdmin,
  updateTenantStatus,
} from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

const PLAN_LABELS: Record<string, string> = {
  trial: "Sinov",
  basic: "Basic",
  pro: "Pro",
};

const inputClass =
  "rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50";

export default function TenantDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user, token, loading } = useCurrentUser();
  const [tenant, setTenant] = useState<TenantDetailOut | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [phone, setPhone] = useState("");

  const [editingTenant, setEditingTenant] = useState(false);
  const [tenantName, setTenantName] = useState("");
  const [tenantInn, setTenantInn] = useState("");
  const [tenantLicense, setTenantLicense] = useState("");
  const [tenantAddress, setTenantAddress] = useState("");
  const [tenantPhone, setTenantPhone] = useState("");
  const [savingTenant, setSavingTenant] = useState(false);

  const [editingAdmin, setEditingAdmin] = useState<TenantAdminOut | null>(null);
  const [adminFirstName, setAdminFirstName] = useState("");
  const [adminLastName, setAdminLastName] = useState("");
  const [adminEmail, setAdminEmail] = useState("");
  const [adminPhone, setAdminPhone] = useState("");
  const [savingAdmin, setSavingAdmin] = useState(false);
  const [confirmDeleteAdminId, setConfirmDeleteAdminId] = useState<string | null>(null);
  const [deletingAdmin, setDeletingAdmin] = useState(false);

  const isSuperAdmin = user?.role === "super_admin";

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      setTenant(await getTenant(token, id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, id]);

  useEffect(() => {
    reload();
  }, [reload]);

  async function handleCreateAdmin(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    try {
      await createTenantAdmin(token, id, {
        first_name: firstName,
        last_name: lastName,
        email,
        password,
        phone: phone || undefined,
      });
      setFirstName("");
      setLastName("");
      setEmail("");
      setPassword("");
      setPhone("");
      setNotice("Admin biriktirildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Admin yaratishda xatolik");
    }
  }

  async function toggleTenantStatus() {
    if (!token || !tenant) return;
    setError(null);
    try {
      await updateTenantStatus(token, id, tenant.status === "active" ? "suspended" : "active");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Holatni o'zgartirishda xatolik");
    }
  }

  function startEditTenant() {
    if (!tenant) return;
    setTenantName(tenant.name);
    setTenantInn(tenant.inn ?? "");
    setTenantLicense(tenant.license_number ?? "");
    setTenantAddress(tenant.address ?? "");
    setTenantPhone(tenant.phone ?? "");
    setEditingTenant(true);
  }

  async function handleSaveTenant(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    setSavingTenant(true);
    try {
      await updateTenant(token, id, {
        name: tenantName,
        inn: tenantInn,
        license_number: tenantLicense,
        address: tenantAddress,
        phone: tenantPhone || undefined,
      });
      setEditingTenant(false);
      setNotice("Bog'cha ma'lumotlari yangilandi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Saqlashda xatolik");
    } finally {
      setSavingTenant(false);
    }
  }

  async function toggleAdminStatus(adminId: string, nextActive: boolean) {
    if (!token) return;
    setError(null);
    try {
      await updateTenantAdmin(token, id, adminId, { is_active: nextActive });
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Holatni o'zgartirishda xatolik");
    }
  }

  function openEditAdmin(admin: TenantAdminOut) {
    setEditingAdmin(admin);
    setAdminFirstName(admin.first_name ?? "");
    setAdminLastName(admin.last_name ?? "");
    setAdminEmail(admin.email ?? "");
    setAdminPhone("");
  }

  async function handleSaveAdmin(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !editingAdmin) return;
    setError(null);
    setSavingAdmin(true);
    try {
      await updateTenantAdmin(token, id, editingAdmin.id, {
        first_name: adminFirstName,
        last_name: adminLastName,
        email: adminEmail,
        phone: adminPhone || undefined,
      });
      setEditingAdmin(null);
      setNotice("Admin ma'lumotlari yangilandi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Saqlashda xatolik");
    } finally {
      setSavingAdmin(false);
    }
  }

  async function handleDeleteAdmin(adminId: string) {
    if (!token) return;
    setError(null);
    setDeletingAdmin(true);
    try {
      await deleteTenantAdmin(token, id, adminId);
      setNotice("Admin o'chirildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "O'chirishda xatolik");
    } finally {
      setDeletingAdmin(false);
      setConfirmDeleteAdminId(null);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--color-panel)] dark:bg-black">
        <p className="text-sm text-[var(--color-muted)]">Yuklanmoqda...</p>
      </div>
    );
  }
  if (!user) return null;

  return (
    <AppShell active={isSuperAdmin ? "/tenants" : "/dashboard"} user={user}>
      <div className="mx-auto max-w-2xl">
        {isSuperAdmin && (
          <button
            onClick={() => router.push("/tenants")}
            className="mb-4 text-sm text-[var(--color-muted)] hover:text-black dark:hover:text-zinc-50"
          >
            ← Bog&apos;chalar ro&apos;yxatiga qaytish
          </button>
        )}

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

        {tenant && !editingTenant && (
          <>
            <section className="rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <h2 className="text-base font-medium text-black dark:text-white">{tenant.name}</h2>
                  <StatusBadge active={tenant.status === "active"} />
                </div>
                {isSuperAdmin && (
                  <div className="flex gap-3">
                    <button
                      onClick={startEditTenant}
                      className="text-sm font-medium text-[var(--color-muted)] hover:text-black dark:hover:text-zinc-50"
                    >
                      Tahrirlash
                    </button>
                    <button
                      onClick={toggleTenantStatus}
                      className="text-sm font-medium text-[var(--color-muted)] hover:text-black dark:hover:text-zinc-50"
                    >
                      {tenant.status === "active" ? "Nofaol qilish" : "Faol qilish"}
                    </button>
                  </div>
                )}
              </div>

              <div className="mt-4 grid grid-cols-3 gap-3">
                <div className="rounded-xl border border-[var(--color-panel-border)] p-3 text-center dark:border-zinc-800">
                  <p className="text-lg font-medium text-black dark:text-white">{tenant.staff_count}</p>
                  <p className="text-xs text-[var(--color-muted)]">Xodimlar</p>
                </div>
                <div className="rounded-xl border border-[var(--color-panel-border)] p-3 text-center dark:border-zinc-800">
                  <p className="text-lg font-medium text-black dark:text-white">{tenant.children_count}</p>
                  <p className="text-xs text-[var(--color-muted)]">Bolalar</p>
                </div>
                <div className="rounded-xl border border-[var(--color-panel-border)] p-3 text-center dark:border-zinc-800">
                  <p className="text-lg font-medium text-black dark:text-white">{tenant.parents_count}</p>
                  <p className="text-xs text-[var(--color-muted)]">Ota-onalar</p>
                </div>
              </div>

              <dl className="mt-4 grid grid-cols-2 gap-y-3 text-sm">
                <dt className="text-[var(--color-muted)]">Tarif</dt>
                <dd className="text-black dark:text-zinc-100">{PLAN_LABELS[tenant.plan] ?? tenant.plan}</dd>

                <dt className="text-[var(--color-muted)]">Obuna holati</dt>
                <dd className="text-black dark:text-zinc-100">{tenant.subscription_status}</dd>

                <dt className="text-[var(--color-muted)]">INN</dt>
                <dd className="text-black dark:text-zinc-100">{tenant.inn ?? "—"}</dd>

                <dt className="text-[var(--color-muted)]">Litsenziya raqami</dt>
                <dd className="text-black dark:text-zinc-100">{tenant.license_number ?? "—"}</dd>

                <dt className="text-[var(--color-muted)]">Manzil</dt>
                <dd className="text-black dark:text-zinc-100">{tenant.address ?? "—"}</dd>

                <dt className="text-[var(--color-muted)]">Telefon</dt>
                <dd className="text-black dark:text-zinc-100">{tenant.phone ?? "—"}</dd>

                <dt className="text-[var(--color-muted)]">Ro&apos;yxatdan o&apos;tgan sana</dt>
                <dd className="text-black dark:text-zinc-100">{tenant.created_at.slice(0, 10)}</dd>
              </dl>
            </section>

            <section className="mt-6 rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
              <h2 className="text-base font-medium text-black dark:text-white">Adminlar</h2>
              <ul className="mt-3 flex flex-col gap-1">
                {tenant.admins.map((a) => (
                  <li
                    key={a.id}
                    className="flex items-center justify-between gap-3 rounded-lg px-2 py-2 text-sm"
                  >
                    <div className="flex min-w-0 items-center gap-2">
                      <span className="truncate text-black dark:text-zinc-100">
                        {a.first_name} {a.last_name}
                      </span>
                      <StatusBadge active={a.is_active} />
                    </div>
                    <div className="flex shrink-0 items-center gap-3">
                      <span className="hidden text-[var(--color-muted)] sm:inline">{a.email}</span>
                      {isSuperAdmin && (
                        <RowActionsMenu
                          actions={[
                            { label: "Tahrirlash", onClick: () => openEditAdmin(a) },
                            {
                              label: a.is_active ? "Nofaol qilish" : "Faol qilish",
                              onClick: () => toggleAdminStatus(a.id, !a.is_active),
                            },
                            { label: "O'chirish", onClick: () => setConfirmDeleteAdminId(a.id), danger: true },
                          ]}
                        />
                      )}
                    </div>
                  </li>
                ))}
                {tenant.admins.length === 0 && (
                  <li className="text-sm text-zinc-400">Hali admin biriktirilmagan</li>
                )}
              </ul>
            </section>

            {isSuperAdmin && (
              <section className="mt-6 rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
                <h2 className="text-base font-medium text-black dark:text-white">Admin biriktirish</h2>
                <form onSubmit={handleCreateAdmin} className="mt-3 flex flex-col gap-2">
                  <input
                    required
                    value={firstName}
                    onChange={(e) => setFirstName(e.target.value)}
                    placeholder="Ismi"
                    className={inputClass}
                  />
                  <input
                    required
                    value={lastName}
                    onChange={(e) => setLastName(e.target.value)}
                    placeholder="Familyasi"
                    className={inputClass}
                  />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="Login email"
                    className={inputClass}
                  />
                  <input
                    type="password"
                    required
                    minLength={8}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Parol"
                    className={inputClass}
                  />
                  <input
                    type="tel"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="Telefon raqami (ixtiyoriy)"
                    className={inputClass}
                  />
                  <button className="mt-1 rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-3 py-1.5 text-sm font-medium text-white hover:brightness-110">
                    Yaratish
                  </button>
                </form>
              </section>
            )}
          </>
        )}

        {tenant && editingTenant && (
          <section className="rounded-2xl border border-[var(--color-panel-border)] bg-white p-6 dark:border-zinc-800 dark:bg-zinc-950">
            <h2 className="text-base font-medium text-black dark:text-white">Bog&apos;cha ma&apos;lumotlarini tahrirlash</h2>
            <form onSubmit={handleSaveTenant} className="mt-4 flex flex-col gap-2">
              <input
                required
                value={tenantName}
                onChange={(e) => setTenantName(e.target.value)}
                placeholder="Bog'cha nomi"
                className={inputClass}
              />
              <input
                required
                value={tenantInn}
                onChange={(e) => setTenantInn(e.target.value)}
                placeholder="INN (STIR)"
                className={inputClass}
              />
              <input
                required
                value={tenantLicense}
                onChange={(e) => setTenantLicense(e.target.value)}
                placeholder="Litsenziya raqami"
                className={inputClass}
              />
              <input
                required
                value={tenantAddress}
                onChange={(e) => setTenantAddress(e.target.value)}
                placeholder="Manzil"
                className={inputClass}
              />
              <input
                type="tel"
                value={tenantPhone}
                onChange={(e) => setTenantPhone(e.target.value)}
                placeholder="Telefon raqami (ixtiyoriy)"
                className={inputClass}
              />
              <div className="mt-2 flex gap-2">
                <button
                  type="submit"
                  disabled={savingTenant}
                  className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-3 py-1.5 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
                >
                  {savingTenant ? "Saqlanmoqda..." : "Saqlash"}
                </button>
                <button
                  type="button"
                  onClick={() => setEditingTenant(false)}
                  className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
                >
                  Bekor qilish
                </button>
              </div>
            </form>
          </section>
        )}
      </div>

      <SidePanel open={editingAdmin !== null} onClose={() => setEditingAdmin(null)} title="Adminni tahrirlash">
        <form onSubmit={handleSaveAdmin} className="flex flex-col gap-4">
          <label className="flex flex-col gap-1.5">
            <span className="text-sm text-black dark:text-zinc-200">
              Ismi<span className="text-[var(--color-danger)]"> *</span>
            </span>
            <input
              required
              value={adminFirstName}
              onChange={(e) => setAdminFirstName(e.target.value)}
              className={inputClass}
            />
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-sm text-black dark:text-zinc-200">
              Familyasi<span className="text-[var(--color-danger)]"> *</span>
            </span>
            <input
              required
              value={adminLastName}
              onChange={(e) => setAdminLastName(e.target.value)}
              className={inputClass}
            />
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-sm text-black dark:text-zinc-200">
              Email<span className="text-[var(--color-danger)]"> *</span>
            </span>
            <input
              type="email"
              required
              value={adminEmail}
              onChange={(e) => setAdminEmail(e.target.value)}
              className={inputClass}
            />
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-sm text-black dark:text-zinc-200">Telefon</span>
            <input
              type="tel"
              value={adminPhone}
              onChange={(e) => setAdminPhone(e.target.value)}
              placeholder="O'zgartirmaslik uchun bo'sh qoldiring"
              className={inputClass}
            />
          </label>
          <div className="mt-2 flex gap-2">
            <button
              type="submit"
              disabled={savingAdmin}
              className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
            >
              {savingAdmin ? "Saqlanmoqda..." : "Saqlash"}
            </button>
            <button
              type="button"
              onClick={() => setEditingAdmin(null)}
              className="rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              Bekor qilish
            </button>
          </div>
        </form>
      </SidePanel>

      <ConfirmDialog
        open={confirmDeleteAdminId !== null}
        title="Adminni o'chirish"
        description="Bu amalni ortga qaytarib bo'lmaydi — admin hisobi butunlay o'chib ketadi va u tizimga kira olmaydi. Rostan ham o'chirmoqchimisiz?"
        loading={deletingAdmin}
        onConfirm={() => confirmDeleteAdminId && handleDeleteAdmin(confirmDeleteAdminId)}
        onCancel={() => setConfirmDeleteAdminId(null)}
      />
    </AppShell>
  );
}
