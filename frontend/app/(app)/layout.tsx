"use client";

import { usePathname } from "next/navigation";
import { AppShell } from "@/components/AppShell";
import { AuthProvider, useAuth } from "@/components/AuthProvider";
import { PullToRefresh } from "@/components/PullToRefresh";
import { TelegramViewport } from "@/components/TelegramViewport";

function AppShellGate({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, loading } = useAuth();

  if (loading) return null;
  if (!user) return null;

  return (
    <AppShell active={pathname} user={user}>
      {children}
    </AppShell>
  );
}

export default function AppGroupLayout({ children }: { children: React.ReactNode }) {
  return (
    <AuthProvider>
      {/* Yangilangandan keyin Telegram oynasi sozlamasini tiklaydi. */}
      <TelegramViewport />
      {/* Barcha ichki sahifalarda ishlaydi — yangilash bitta bo'limga emas,
          ilovaning o'ziga tegishli ishora. */}
      <PullToRefresh />
      <AppShellGate>{children}</AppShellGate>
    </AuthProvider>
  );
}
