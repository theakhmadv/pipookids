"use client";

import { Sidebar } from "@/components/Sidebar";
import { Topbar } from "@/components/Topbar";
import type { UserOut } from "@/lib/api";

export function AppShell({
  active,
  user,
  children,
}: {
  active?: string;
  user: UserOut;
  children: React.ReactNode;
}) {
  return (
    <div className="min-h-screen bg-white dark:bg-black">
      <Sidebar active={active} role={user.role} />
      <div className="lg:pl-[280px]">
        <Topbar user={user} />
        <main className="animate-page-in px-4 py-6 sm:px-6 lg:px-8">{children}</main>
      </div>
    </div>
  );
}
