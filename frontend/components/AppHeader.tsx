"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { clearTokens } from "@/lib/auth";

const LINKS = [
  { href: "/dashboard", label: "Bosh sahifa", adminOnly: false },
  { href: "/children", label: "Bolalar", adminOnly: false },
  { href: "/attendance", label: "Davomat", adminOnly: false },
  { href: "/messages", label: "Xabarlar", adminOnly: false },
  { href: "/staff", label: "Xodimlar", adminOnly: true },
];

export function AppHeader({ active, role }: { active?: string; role?: string }) {
  const router = useRouter();

  function handleSignOut() {
    clearTokens();
    router.replace("/sign-in");
  }

  const links = LINKS.filter((link) => !link.adminOnly || role === "tenant_admin");

  return (
    <header className="flex items-center justify-between border-b border-zinc-200 bg-white px-6 py-4 dark:border-zinc-800 dark:bg-zinc-950">
      <div className="flex items-center gap-6">
        <h1 className="text-lg font-semibold text-zinc-950 dark:text-zinc-50">PipooKids</h1>
        <nav className="flex gap-4">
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
        className="text-sm font-medium text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-50"
      >
        Chiqish
      </button>
    </header>
  );
}
