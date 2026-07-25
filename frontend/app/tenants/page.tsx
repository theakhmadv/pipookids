"use client";

import { Search } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { CountTabs } from "@/components/CountTabs";
import { RowActionsMenu } from "@/components/RowActionsMenu";
import { SidePanel } from "@/components/SidePanel";
import { StatusBadge } from "@/components/StatusBadge";
import {
  ApiError,
  type TenantAdminOut,
  type TenantDetailOut,
  type TenantSummaryOut,
  createTenant,
  createTenantAdmin,
  deleteTenant,
  deleteTenantAdmin,
  getTenant,
  listTenants,
  updateTenant,
  updateTenantAdmin,
  updateTenantStatus,
} from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

type Tab = "all" | "active" | "inactive";
type PanelMode = "view" | "edit-tenant" | "edit-admin";

const PLAN_LABELS: Record<string, string> = {
  trial: "Sinov",
  basic: "Basic",
  pro: "Pro",
};

const EMPTY_TENANT_EDIT_FORM = {
  name: "",
  inn: "",
  license_number: "",
  address: "",
  phone: "",
};

const EMPTY_ADMIN_CREATE_FORM = {
  first_name: "",
  last_name: "",
  email: "",
  password: "",
  phone: "",
};

const EMPTY_ADMIN_EDIT_FORM = {
  first_name: "",
  last_name: "",
  email: "",
  phone: "",
};

export default function TenantsPage() {
  const { user, token, loading } = useCurrentUser();
  const [tenants, setTenants] = useState<TenantSummaryOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("all");
  const [search, setSearch] = useState("");

  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState("");
  const [inn, setInn] = useState("");
  const [licenseNumber, setLicenseNumber] = useState("");
  const [address, setAddress] = useState("");
  const [phone, setPhone] = useState("");

  const [detailId, setDetailId] = useState<string | null>(null);
  const [detail, setDetail] = useState<TenantDetailOut | null>(null);
  const [panelMode, setPanelMode] = useState<PanelMode>("view");

  const [tenantEditForm, setTenantEditForm] = useState(EMPTY_TENANT_EDIT_FORM);
  const [savingTenant, setSavingTenant] = useState(false);

  const [adminCreateForm, setAdminCreateForm] = useState(EMPTY_ADMIN_CREATE_FORM);
  const [creatingAdmin, setCreatingAdmin] = useState(false);

  const [editingAdminId, setEditingAdminId] = useState<string | null>(null);
  const [adminEditForm, setAdminEditForm] = useState(EMPTY_ADMIN_EDIT_FORM);
  const [savingAdmin, setSavingAdmin] = useState(false);

  const [confirmDeleteAdminId, setConfirmDeleteAdminId] = useState<string | null>(null);
  const [deletingAdmin, setDeletingAdmin] = useState(false);

  const [confirmDeleteTenant, setConfirmDeleteTenant] = useState(false);
  const [deletingTenant, setDeletingTenant] = useState(false);

  const isSuperAdmin = user?.role === "super_admin";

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

  const counts = useMemo(
    () => ({
      all: tenants.length,
      active: tenants.filter((t) => t.status === "active").length,
      inactive: tenants.filter((t) => t.status !== "active").length,
    }),
    [tenants]
  );

  const filtered = useMemo(() => {
    let list = tenants;
    if (tab === "active") list = list.filter((t) => t.status === "active");
    if (tab === "inactive") list = list.filter((t) => t.status !== "active");
    const q = search.trim().toLowerCase();
    if (q) list = list.filter((t) => t.name.toLowerCase().includes(q));
    return list;
  }, [tenants, tab, search]);

  async function toggleStatus(id: string, nextActive: boolean) {
    if (!token) return;
    setError(null);
    try {
      await updateTenantStatus(token, id, nextActive ? "active" : "suspended");
      if (detailId === id) await openDetail(id);
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Holatni o'zgartirishda xatolik");
    }
  }

  async function handleCreateTenant(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    try {
      await createTenant(token, {
        name,
        inn,
        license_number: licenseNumber,
        address,
        phone: phone || undefined,
      });
      setName("");
      setInn("");
      setLicenseNumber("");
      setAddress("");
      setPhone("");
      setShowCreate(false);
      setNotice("Bog'cha yaratildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Bog'cha yaratishda xatolik");
    }
  }

  async function openDetail(id: string) {
    if (!token) return;
    setDetailId(id);
    setPanelMode("view");
    try {
      const d = await getTenant(token, id);
      setDetail(d);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Yuklashda xatolik");
      setDetailId(null);
    }
  }

  function closeDetail() {
    setDetailId(null);
    setDetail(null);
    setPanelMode("view");
  }

  function startEditTenant() {
    if (!detail) return;
    setTenantEditForm({
      name: detail.name,
      inn: detail.inn ?? "",
      license_number: detail.license_number ?? "",
      address: detail.address ?? "",
      phone: detail.phone ?? "",
    });
    setPanelMode("edit-tenant");
  }

  async function handleSaveTenant(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !detailId) return;
    setError(null);
    setSavingTenant(true);
    try {
      await updateTenant(token, detailId, {
        name: tenantEditForm.name,
        inn: tenantEditForm.inn,
        license_number: tenantEditForm.license_number,
        address: tenantEditForm.address,
        phone: tenantEditForm.phone || undefined,
      });
      setNotice("Bog'cha ma'lumotlari yangilandi");
      await openDetail(detailId);
      setPanelMode("view");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Saqlashda xatolik");
    } finally {
      setSavingTenant(false);
    }
  }

  async function handleCreateAdmin(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !detailId) return;
    setError(null);
    setCreatingAdmin(true);
    try {
      await createTenantAdmin(token, detailId, {
        first_name: adminCreateForm.first_name,
        last_name: adminCreateForm.last_name,
        email: adminCreateForm.email,
        password: adminCreateForm.password,
        phone: adminCreateForm.phone || undefined,
      });
      setAdminCreateForm(EMPTY_ADMIN_CREATE_FORM);
      setNotice("Admin biriktirildi");
      await openDetail(detailId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Admin yaratishda xatolik");
    } finally {
      setCreatingAdmin(false);
    }
  }

  async function toggleAdminStatus(adminId: string, nextActive: boolean) {
    if (!token || !detailId) return;
    setError(null);
    try {
      await updateTenantAdmin(token, detailId, adminId, { is_active: nextActive });
      await openDetail(detailId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Holatni o'zgartirishda xatolik");
    }
  }

  function openEditAdmin(admin: TenantAdminOut) {
    setEditingAdminId(admin.id);
    setAdminEditForm({
      first_name: admin.first_name ?? "",
      last_name: admin.last_name ?? "",
      email: admin.email ?? "",
      phone: "",
    });
    setPanelMode("edit-admin");
  }

  async function handleSaveAdmin(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !detailId || !editingAdminId) return;
    setError(null);
    setSavingAdmin(true);
    try {
      await updateTenantAdmin(token, detailId, editingAdminId, {
        first_name: adminEditForm.first_name,
        last_name: adminEditForm.last_name,
        email: adminEditForm.email,
        phone: adminEditForm.phone || undefined,
      });
      setNotice("Admin ma'lumotlari yangilandi");
      await openDetail(detailId);
      setPanelMode("view");
      setEditingAdminId(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Saqlashda xatolik");
    } finally {
      setSavingAdmin(false);
    }
  }

  async function handleDeleteAdmin(adminId: string) {
    if (!token || !detailId) return;
    setError(null);
    setDeletingAdmin(true);
    try {
      await deleteTenantAdmin(token, detailId, adminId);
      setNotice("Admin o'chirildi");
      await openDetail(detailId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "O'chirishda xatolik");
    } finally {
      setDeletingAdmin(false);
      setConfirmDeleteAdminId(null);
    }
  }

  async function handleDeleteTenant() {
    if (!token || !detailId) return;
    setError(null);
    setDeletingTenant(true);
    try {
      await deleteTenant(token, detailId);
      setNotice("Bog'cha o'chirildi");
      closeDetail();
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "O'chirishda xatolik");
    } finally {
      setDeletingTenant(false);
      setConfirmDeleteTenant(false);
    }
  }

  if (loading) return null;
  if (!user) return null;

  if (user.role !== "super_admin") {
    return (
      <AppShell active="/tenants" user={user}>
        <p className="text-sm text-[var(--color-muted)]">Bu bo&apos;lim faqat super-admin uchun mavjud.</p>
      </AppShell>
    );
  }

  const panelTitle =
    panelMode === "edit-tenant"
      ? "Bog'cha ma'lumotlarini tahrirlash"
      : panelMode === "edit-admin"
        ? "Adminni tahrirlash"
        : (detail?.name ?? "Bog'cha ma'lumotlari");

  return (
    <AppShell active="/tenants" user={user}>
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

      <div className="flex items-center justify-between pb-4">
        <div>
          <h1 className="text-2xl font-medium text-black dark:text-white">Bog&apos;chalar</h1>
          <p className="mt-1 text-sm text-[var(--color-muted)]">Platformadagi barcha bog&apos;chalar</p>
        </div>
        <button
          onClick={() => setShowCreate(true)}
          className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
        >
          Bog&apos;cha qo&apos;shish
        </button>
      </div>

      <CountTabs
        tabs={[
          { key: "all", label: "Barchasi", count: counts.all, badgeClassName: "bg-[var(--color-muted)]" },
          { key: "active", label: "Faol", count: counts.active, badgeClassName: "bg-[var(--color-success)]" },
          { key: "inactive", label: "Nofaol", count: counts.inactive, badgeClassName: "bg-[var(--color-danger)]" },
        ]}
        active={tab}
        onChange={setTab}
      />

      <div className="mt-4 overflow-hidden rounded-2xl border border-[var(--color-panel-border)] dark:border-zinc-800">
        <div className="flex items-center justify-between gap-4 px-4 pt-4">
          <div className="flex w-full max-w-[400px] items-center rounded-lg border border-[var(--color-panel-border)] py-2 pl-4 pr-2 dark:border-zinc-800">
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Nomi bo'yicha qidirish"
              className="w-full bg-transparent text-sm outline-none placeholder:text-[var(--color-muted)] dark:text-zinc-50"
            />
            <Search className="size-5 shrink-0 text-[var(--color-muted)]" strokeWidth={1.75} />
          </div>
          <p className="shrink-0 text-sm text-[var(--color-muted)]">{filtered.length} ta natija</p>
        </div>

        <div className="mt-2 overflow-x-auto">
          <table className="w-full min-w-[820px] text-left text-sm">
            <thead>
              <tr className="border-b border-[var(--color-panel-border)] text-[var(--color-muted)] dark:border-zinc-800">
                <th className="px-4 py-2 font-normal">Nomi</th>
                <th className="px-4 py-2 font-normal">Xodimlar</th>
                <th className="px-4 py-2 font-normal">Bolalar</th>
                <th className="px-4 py-2 font-normal">Tarif</th>
                <th className="px-4 py-2 font-normal">Holat</th>
                <th className="px-4 py-2 font-normal">Amal</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((t) => (
                <tr
                  key={t.id}
                  className="border-b border-[var(--color-panel-border)] last:border-0 transition-colors hover:bg-zinc-50 dark:border-zinc-900 dark:hover:bg-zinc-900"
                >
                  <td className="px-4 py-3">
                    <p className="text-black dark:text-zinc-100">{t.name}</p>
                    <p className="text-xs text-[var(--color-muted)]">{t.inn ?? "—"}</p>
                  </td>
                  <td className="px-4 py-3 text-black dark:text-zinc-100">{t.staff_count}</td>
                  <td className="px-4 py-3 text-black dark:text-zinc-100">{t.children_count}</td>
                  <td className="px-4 py-3 text-black dark:text-zinc-100">{PLAN_LABELS[t.plan] ?? t.plan}</td>
                  <td className="px-4 py-3">
                    <StatusBadge active={t.status === "active"} />
                  </td>
                  <td className="px-4 py-3">
                    <RowActionsMenu
                      actions={[
                        { label: "Ko'rish", onClick: () => openDetail(t.id) },
                        {
                          label: t.status === "active" ? "Nofaol qilish" : "Faol qilish",
                          onClick: () => toggleStatus(t.id, t.status !== "active"),
                        },
                      ]}
                    />
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-[var(--color-muted)]">
                    Hozircha bog&apos;chalar yo&apos;q
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <SidePanel open={showCreate} onClose={() => setShowCreate(false)} title="Bog'cha qo'shish">
        <form onSubmit={handleCreateTenant} className="flex flex-col gap-4">
          <Field label="Bog'cha nomi" required>
            <input required value={name} onChange={(e) => setName(e.target.value)} className={inputClass} />
          </Field>
          <Field label="INN (STIR)" required>
            <input required value={inn} onChange={(e) => setInn(e.target.value)} className={inputClass} />
          </Field>
          <Field label="Litsenziya raqami" required>
            <input
              required
              value={licenseNumber}
              onChange={(e) => setLicenseNumber(e.target.value)}
              className={inputClass}
            />
          </Field>
          <Field label="Manzil" required>
            <input required value={address} onChange={(e) => setAddress(e.target.value)} className={inputClass} />
          </Field>
          <Field label="Telefon">
            <input
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className={inputClass}
            />
          </Field>
          <div className="mt-2 flex gap-2">
            <button className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110">
              Yaratish
            </button>
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              Bekor qilish
            </button>
          </div>
        </form>
      </SidePanel>

      <SidePanel open={detailId !== null} onClose={closeDetail} title={panelTitle}>
        {!detail ? (
          <p className="text-sm text-[var(--color-muted)]">Yuklanmoqda...</p>
        ) : panelMode === "edit-tenant" ? (
          <form onSubmit={handleSaveTenant} className="flex flex-col gap-4">
            <Field label="Bog'cha nomi" required>
              <input
                required
                value={tenantEditForm.name}
                onChange={(e) => setTenantEditForm({ ...tenantEditForm, name: e.target.value })}
                className={inputClass}
              />
            </Field>
            <Field label="INN (STIR)" required>
              <input
                required
                value={tenantEditForm.inn}
                onChange={(e) => setTenantEditForm({ ...tenantEditForm, inn: e.target.value })}
                className={inputClass}
              />
            </Field>
            <Field label="Litsenziya raqami" required>
              <input
                required
                value={tenantEditForm.license_number}
                onChange={(e) => setTenantEditForm({ ...tenantEditForm, license_number: e.target.value })}
                className={inputClass}
              />
            </Field>
            <Field label="Manzil" required>
              <input
                required
                value={tenantEditForm.address}
                onChange={(e) => setTenantEditForm({ ...tenantEditForm, address: e.target.value })}
                className={inputClass}
              />
            </Field>
            <Field label="Telefon">
              <input
                type="tel"
                value={tenantEditForm.phone}
                onChange={(e) => setTenantEditForm({ ...tenantEditForm, phone: e.target.value })}
                className={inputClass}
              />
            </Field>
            <div className="mt-2 flex gap-2">
              <button
                disabled={savingTenant}
                className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
              >
                {savingTenant ? "Saqlanmoqda..." : "Saqlash"}
              </button>
              <button
                type="button"
                onClick={() => setPanelMode("view")}
                className="rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
              >
                Bekor qilish
              </button>
            </div>
          </form>
        ) : panelMode === "edit-admin" ? (
          <form onSubmit={handleSaveAdmin} className="flex flex-col gap-4">
            <Field label="Ismi" required>
              <input
                required
                value={adminEditForm.first_name}
                onChange={(e) => setAdminEditForm({ ...adminEditForm, first_name: e.target.value })}
                className={inputClass}
              />
            </Field>
            <Field label="Familyasi" required>
              <input
                required
                value={adminEditForm.last_name}
                onChange={(e) => setAdminEditForm({ ...adminEditForm, last_name: e.target.value })}
                className={inputClass}
              />
            </Field>
            <Field label="Email" required>
              <input
                type="email"
                required
                value={adminEditForm.email}
                onChange={(e) => setAdminEditForm({ ...adminEditForm, email: e.target.value })}
                className={inputClass}
              />
            </Field>
            <Field label="Telefon">
              <input
                type="tel"
                value={adminEditForm.phone}
                onChange={(e) => setAdminEditForm({ ...adminEditForm, phone: e.target.value })}
                placeholder="O'zgartirmaslik uchun bo'sh qoldiring"
                className={inputClass}
              />
            </Field>
            <div className="mt-2 flex gap-2">
              <button
                disabled={savingAdmin}
                className="rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
              >
                {savingAdmin ? "Saqlanmoqda..." : "Saqlash"}
              </button>
              <button
                type="button"
                onClick={() => {
                  setPanelMode("view");
                  setEditingAdminId(null);
                }}
                className="rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
              >
                Bekor qilish
              </button>
            </div>
          </form>
        ) : (
          <>
            <div className="flex items-center gap-2">
              <StatusBadge active={detail.status === "active"} />
              <span className="text-sm text-[var(--color-muted)]">{PLAN_LABELS[detail.plan] ?? detail.plan}</span>
            </div>

            <div className="grid grid-cols-3 gap-3">
              <div className="rounded-xl border border-[var(--color-panel-border)] p-3 text-center dark:border-zinc-800">
                <p className="text-lg font-medium text-black dark:text-white">{detail.staff_count}</p>
                <p className="text-xs text-[var(--color-muted)]">Xodimlar</p>
              </div>
              <div className="rounded-xl border border-[var(--color-panel-border)] p-3 text-center dark:border-zinc-800">
                <p className="text-lg font-medium text-black dark:text-white">{detail.children_count}</p>
                <p className="text-xs text-[var(--color-muted)]">Bolalar</p>
              </div>
              <div className="rounded-xl border border-[var(--color-panel-border)] p-3 text-center dark:border-zinc-800">
                <p className="text-lg font-medium text-black dark:text-white">{detail.parents_count}</p>
                <p className="text-xs text-[var(--color-muted)]">Ota-onalar</p>
              </div>
            </div>

            <div className="flex flex-col gap-3">
              <DetailRow label="Obuna holati" value={detail.subscription_status} />
              <DetailRow label="INN" value={detail.inn ?? "—"} />
              <DetailRow label="Litsenziya raqami" value={detail.license_number ?? "—"} />
              <DetailRow label="Manzil" value={detail.address ?? "—"} />
              <DetailRow label="Telefon" value={detail.phone ?? "—"} />
              <DetailRow label="Ro'yxatdan o'tgan sana" value={detail.created_at.slice(0, 10)} />
            </div>

            <div className="border-t border-[var(--color-panel-border)] pt-4 dark:border-zinc-800">
              <h3 className="text-sm font-medium text-black dark:text-white">Adminlar</h3>
              <ul className="mt-3 flex flex-col gap-1">
                {detail.admins.map((a) => (
                  <li key={a.id} className="flex items-center justify-between gap-3 rounded-lg px-2 py-2 text-sm">
                    <div className="flex min-w-0 items-center gap-2">
                      <span className="truncate text-black dark:text-zinc-100">
                        {a.first_name} {a.last_name}
                      </span>
                      <StatusBadge active={a.is_active} />
                    </div>
                    <div className="flex shrink-0 items-center gap-3">
                      <span className="hidden text-[var(--color-muted)] sm:inline">{a.email}</span>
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
                    </div>
                  </li>
                ))}
                {detail.admins.length === 0 && (
                  <li className="text-sm text-zinc-400">Hali admin biriktirilmagan</li>
                )}
              </ul>
            </div>

            <div className="border-t border-[var(--color-panel-border)] pt-4 dark:border-zinc-800">
              <h3 className="text-sm font-medium text-black dark:text-white">Admin biriktirish</h3>
              <form onSubmit={handleCreateAdmin} className="mt-3 flex flex-col gap-2">
                <input
                  required
                  value={adminCreateForm.first_name}
                  onChange={(e) => setAdminCreateForm({ ...adminCreateForm, first_name: e.target.value })}
                  placeholder="Ismi"
                  className={inputClass}
                />
                <input
                  required
                  value={adminCreateForm.last_name}
                  onChange={(e) => setAdminCreateForm({ ...adminCreateForm, last_name: e.target.value })}
                  placeholder="Familyasi"
                  className={inputClass}
                />
                <input
                  type="email"
                  required
                  value={adminCreateForm.email}
                  onChange={(e) => setAdminCreateForm({ ...adminCreateForm, email: e.target.value })}
                  placeholder="Login email"
                  className={inputClass}
                />
                <input
                  type="password"
                  required
                  minLength={8}
                  value={adminCreateForm.password}
                  onChange={(e) => setAdminCreateForm({ ...adminCreateForm, password: e.target.value })}
                  placeholder="Parol"
                  className={inputClass}
                />
                <input
                  type="tel"
                  value={adminCreateForm.phone}
                  onChange={(e) => setAdminCreateForm({ ...adminCreateForm, phone: e.target.value })}
                  placeholder="Telefon raqami (ixtiyoriy)"
                  className={inputClass}
                />
                <button
                  disabled={creatingAdmin}
                  className="mt-1 rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-3 py-1.5 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
                >
                  {creatingAdmin ? "Yaratilmoqda..." : "Yaratish"}
                </button>
              </form>
            </div>

            <div className="flex gap-2 border-t border-[var(--color-panel-border)] pt-6 dark:border-zinc-800">
              <button
                onClick={startEditTenant}
                className="flex-1 rounded-lg border border-[var(--color-panel-border)] bg-[var(--color-panel)] px-4 py-2 text-sm font-medium text-[var(--color-muted)] hover:bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-900"
              >
                Tahrirlash
              </button>
              <button
                onClick={() => toggleStatus(detail.id, detail.status !== "active")}
                className={`flex-1 rounded-lg border px-4 py-2 text-sm font-medium ${
                  detail.status === "active"
                    ? "border-[var(--color-danger)] bg-[rgba(232,39,40,0.15)] text-[var(--color-danger)]"
                    : "border-[var(--color-success)] bg-[rgba(0,201,80,0.15)] text-[var(--color-success)]"
                }`}
              >
                {detail.status === "active" ? "Nofaol qilish" : "Faol qilish"}
              </button>
              <button
                onClick={() => setConfirmDeleteTenant(true)}
                className="flex-1 rounded-lg bg-[var(--color-danger)] px-4 py-2 text-sm font-medium text-white hover:brightness-110"
              >
                O&apos;chirish
              </button>
            </div>
          </>
        )}
      </SidePanel>

      <ConfirmDialog
        open={confirmDeleteAdminId !== null}
        title="Adminni o'chirish"
        description="Bu amalni ortga qaytarib bo'lmaydi — admin hisobi butunlay o'chib ketadi va u tizimga kira olmaydi. Rostan ham o'chirmoqchimisiz?"
        loading={deletingAdmin}
        onConfirm={() => confirmDeleteAdminId && handleDeleteAdmin(confirmDeleteAdminId)}
        onCancel={() => setConfirmDeleteAdminId(null)}
      />

      <ConfirmDialog
        open={confirmDeleteTenant}
        title="Bog'chani o'chirish"
        description="Bu amalni ortga qaytarib bo'lmaydi — bog'cha, uning barcha xodimlari, bolalari, ota-onalari, guruhlari, to'lovlari, davomat va xabar yozuvlari butunlay o'chib ketadi. Rostan ham o'chirmoqchimisiz?"
        loading={deletingTenant}
        onConfirm={handleDeleteTenant}
        onCancel={() => setConfirmDeleteTenant(false)}
      />
    </AppShell>
  );
}

const inputClass =
  "rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50";

function Field({ label, required, children }: { label: string; required?: boolean; children: React.ReactNode }) {
  return (
    <label className="flex flex-col gap-1.5">
      <span className="text-sm text-black dark:text-zinc-200">
        {label}
        {required && <span className="text-[var(--color-danger)]"> *</span>}
      </span>
      {children}
    </label>
  );
}

function DetailRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-[var(--color-panel-border)] pb-3 dark:border-zinc-900">
      <span className="text-sm text-[var(--color-muted)]">{label}</span>
      <span className="text-sm font-semibold text-black dark:text-white">{value}</span>
    </div>
  );
}
