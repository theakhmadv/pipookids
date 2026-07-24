"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { clearTokens } from "@/lib/auth";

const LINKS = [
  { href: "/dashboard", label: "Bosh sahifa", roles: null },
  { href: "/tenants", label: "Bog'chalar", roles: ["super_admin"] },
  { href: "/children", label: "Bolalar", roles: ["tenant_admin", "teacher", "parent"] },
  { href: "/attendance", label: "Davomat", roles: ["tenant_admin", "teacher", "parent"] },
  { href: "/messages", label: "Xabarlar", roles: ["tenant_admin", "teacher", "parent"] },
  { href: "/invoices", label: "To'lovlar", roles: ["tenant_admin", "teacher", "parent"] },
  { href: "/staff", label: "Xodimlar", roles: ["tenant_admin"] },
  { href: "/parents", label: "Ota-onalar", roles: ["tenant_admin"] },
  { href: "/audit-logs", label: "Tarix", roles: ["tenant_admin"] },
];

export function AppHeader({ active, role }: { active?: string; role?: string }) {
  const router = useRouter();
  const [menuOpen, setMenuOpen] = useState(false);

  function handleSignOut() {
    clearTokens();
    router.replace("/sign-in");
  }

  const links = LINKS.filter((link) => link.roles === null || (role && link.roles.includes(role)));

  return (
    <header className="border-b border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-950">
      <div className="flex items-center justify-between px-4 py-4 sm:px-6">
        <div className="flex items-center gap-6">
          <h1 className="text-lg font-semibold text-zinc-950 dark:text-zinc-50">PipooKids</h1>
          <nav className="hidden md:flex md:gap-4">
            {links.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                className={`text-sm font-medium ${
                  active === link.href
                    ? "text-zinc-950 dark:text-zinc-50"
                    : "text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-50"
                }`}
              >
                {link.label}
              </Link>
            ))}
          </nav>
        </div>

        <button
          onClick={handleSignOut}
          className="hidden text-sm font-medium text-zinc-500 hover:text-zinc-900 md:block dark:text-zinc-400 dark:hover:text-zinc-50"
        >
          Chiqish
        </button>

        <button
          onClick={() => setMenuOpen((v) => !v)}
          aria-label="Menyu"
          className="flex h-9 w-9 items-center justify-center rounded-lg border border-zinc-300 text-zinc-700 md:hidden dark:border-zinc-700 dark:text-zinc-300"
        >
          {menuOpen ? (
            <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2">
              <path strokeLinecap="round" strokeLinejoin="round" d="M6 18 18 6M6 6l12 12" />
            </svg>
          ) : (
            <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2">
              <path strokeLinecap="round" strokeLinejoin="round" d="M3.75 6.75h16.5M3.75 12h16.5M3.75 17.25h16.5" />
            </svg>
          )}
        </button>
      </div>

      {menuOpen && (
        <nav className="flex flex-col gap-1 border-t border-zinc-200 px-4 py-3 md:hidden dark:border-zinc-800">
          {links.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              onClick={() => setMenuOpen(false)}
              className={`rounded-lg px-3 py-2 text-sm font-medium ${
                active === link.href
                  ? "bg-zinc-100 text-zinc-950 dark:bg-zinc-900 dark:text-zinc-50"
                  : "text-zinc-500 hover:bg-zinc-50 dark:text-zinc-400 dark:hover:bg-zinc-900"
              }`}
            >
              {link.label}
            </Link>
          ))}
          <button
            onClick={handleSignOut}
            className="rounded-lg px-3 py-2 text-left text-sm font-medium text-zinc-500 hover:bg-zinc-50 dark:text-zinc-400 dark:hover:bg-zinc-900"
          >
            Chiqish
          </button>
        </nav>
      )}
    </header>
  );
}
