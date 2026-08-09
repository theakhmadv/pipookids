"use client";

import {
  Baby,
  Boxes,
  Building2,
  ClipboardList,
  GraduationCap,
  History,
  IdCard,
  Inbox,
  Landmark,
  LayoutGrid,
  LogOut,
  Menu,
  ScanFace,
  Stethoscope,
  Users,
  X,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { logout } from "@/lib/api";
import { clearTokens, getAccessToken } from "@/lib/auth";
import { BRAND_NAME } from "@/lib/brand";

const LINKS = [
  { href: "/dashboard", label: "Bosh sahifa", icon: LayoutGrid, roles: null },
  { href: "/tenants", label: "Bog'chalar", icon: Building2, roles: ["super_admin"] },
  { href: "/children", label: "Bolalar", icon: Baby, roles: ["tenant_admin", "teacher", "nurse", "parent"] },
  { href: "/groups", label: "Guruhlar", icon: Boxes, roles: ["tenant_admin"] },
  { href: "/staff", label: "Xodimlar", icon: IdCard, roles: ["tenant_admin"] },
  { href: "/parents", label: "Ota-onalar", icon: Users, roles: ["tenant_admin"] },
  { href: "/invoices", label: "To'lovlar", icon: Landmark, roles: ["tenant_admin", "teacher", "parent"] },
  { href: "/attendance", label: "Davomat", icon: ClipboardList, roles: ["tenant_admin", "teacher", "parent"] },
  { href: "/health", label: "Ko'rik", icon: Stethoscope, roles: ["tenant_admin", "nurse", "teacher"] },
  { href: "/messages", label: "Xabarlar", icon: Inbox, roles: ["tenant_admin", "teacher", "parent"] },
  { href: "/nodavlat", label: "Davlat tizimi", icon: ScanFace, roles: ["tenant_admin"] },
  { href: "/audit-logs", label: "Tarix", icon: History, roles: ["tenant_admin"] },
];

function SidebarContent({ active, role, onNavigate }: { active?: string; role?: string; onNavigate?: () => void }) {
  const router = useRouter();
  const links = LINKS.filter((link) => link.roles === null || (role && link.roles.includes(role)));

  async function handleSignOut() {
    // Serverdagi sessiya ham tugatiladi. So'rov muvaffaqiyatsiz bo'lsa ham
    // foydalanuvchi baribir chiqariladi — chiqishni tarmoq to'sib qo'ymasligi kerak.
    const token = getAccessToken();
    if (token) {
      await logout(token).catch(() => undefined);
    }
    clearTokens();
    router.replace("/sign-in");
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 p-6">
        <GraduationCap className="size-8 shrink-0 text-black dark:text-white" strokeWidth={1.75} />
        <p className="text-2xl font-bold text-black dark:text-white">{BRAND_NAME}</p>
      </div>

      <div className="h-px w-full bg-[var(--color-panel-border)] dark:bg-zinc-800" />

      <nav className="flex flex-1 flex-col gap-1 overflow-y-auto p-6">
        {links.map((link) => {
          const Icon = link.icon;
          const isActive = active === link.href || active?.startsWith(`${link.href}/`);
          return (
            <Link
              key={link.href}
              href={link.href}
              onClick={onNavigate}
              className={`flex items-center gap-4 rounded-lg px-4 py-2 text-base font-medium transition-colors ${
                isActive
                  ? "bg-white text-black shadow-sm dark:bg-zinc-800 dark:text-white"
                  : "text-black hover:bg-white/60 dark:text-zinc-200 dark:hover:bg-zinc-800/60"
              }`}
            >
              <Icon className="size-5 shrink-0" strokeWidth={1.75} />
              {link.label}
            </Link>
          );
        })}
      </nav>

      <div className="p-6 pt-0">
        <button
          onClick={handleSignOut}
          className="flex w-full items-center justify-between rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-base font-medium text-white hover:brightness-110"
        >
          Chiqish
          <LogOut className="size-[18px]" strokeWidth={1.75} />
        </button>
      </div>
    </div>
  );
}

export function Sidebar({ active, role }: { active?: string; role?: string }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [mobileRendered, setMobileRendered] = useState(false);
  const [mobileVisible, setMobileVisible] = useState(false);

  // Holat effektda emas, render paytida moslanadi — sabab Modal.tsx da
  // tushuntirilgan (effektdagi setState ortiqcha render zanjirini beradi).
  if (mobileOpen && !mobileRendered) setMobileRendered(true);
  if (!mobileOpen && mobileVisible) setMobileVisible(false);

  useEffect(() => {
    if (mobileOpen) {
      // Bir kadr kutiladi, aks holda menyu animatsiyasiz "sakrab" chiqadi.
      const id = requestAnimationFrame(() => setMobileVisible(true));
      return () => cancelAnimationFrame(id);
    }
    const timeout = setTimeout(() => setMobileRendered(false), 250);
    return () => clearTimeout(timeout);
  }, [mobileOpen]);

  return (
    <>
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-[280px] border-r border-[var(--color-panel-border)] bg-[var(--color-panel)] pt-safe lg:block dark:border-zinc-800 dark:bg-zinc-950">
        <SidebarContent active={active} role={role} />
      </aside>

      {/* Mobile top bar with menu toggle.
          Yopishib turadi: hamshira 150 bolali ro'yxatni pastga surganda menyu
          tugmasi ekrandan chiqib ketardi va boshqa bo'limga o'tish uchun avval
          ro'yxatning boshiga qaytish kerak bo'lardi.
          `pt-safe` — Telegram to'liq ekranida tepadagi band joy uchun. */}
      <div className="sticky top-0 z-30 border-b border-[var(--color-panel-border)] bg-white pt-safe lg:hidden dark:border-zinc-800 dark:bg-zinc-950">
        <div className="flex items-center justify-between px-4 py-3">
          <div className="flex items-center gap-2">
            <GraduationCap className="size-6 text-black dark:text-white" strokeWidth={1.75} />
            <p className="text-lg font-bold text-black dark:text-white">{BRAND_NAME}</p>
          </div>
          <button
            onClick={() => setMobileOpen(true)}
            aria-label="Menyu"
            className="flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--color-panel-border)] text-black dark:border-zinc-700 dark:text-zinc-200"
          >
            <Menu className="size-5" />
          </button>
        </div>
      </div>

      {/* Mobile drawer */}
      {mobileRendered && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div
            className={`absolute inset-0 bg-black/40 transition-opacity duration-[250ms] ${
              mobileVisible ? "opacity-100" : "opacity-0"
            }`}
            onClick={() => setMobileOpen(false)}
          />
          <div
            className={`absolute inset-y-0 left-0 flex w-[280px] flex-col bg-[var(--color-panel)] pt-safe-device shadow-xl transition-transform duration-[250ms] ease-out dark:bg-zinc-950 ${
              mobileVisible ? "translate-x-0" : "-translate-x-full"
            }`}
          >
            {/* Yopish tugmasi ostidan logotip keladi va ikkalasi ham o'z
                ichki chekkasiga ega — birgalikda ular menyuni keraksiz
                pastga surardi. Bu yerdagi chekka shuning uchun eng kichigi. */}
            <div className="flex shrink-0 justify-end px-4 pt-2">
              <button
                onClick={() => setMobileOpen(false)}
                aria-label="Yopish"
                className="flex h-8 w-8 items-center justify-center rounded-lg text-black dark:text-zinc-200"
              >
                <X className="size-5" />
              </button>
            </div>
            <div className="min-h-0 flex-1">
              <SidebarContent active={active} role={role} onNavigate={() => setMobileOpen(false)} />
            </div>
          </div>
        </div>
      )}
    </>
  );
}
