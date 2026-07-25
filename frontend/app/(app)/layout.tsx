"use client";

import { usePathname } from "next/navigation";
import { AppShell } from "@/components/AppShell";
import { AuthProvider, useAuth } from "@/components/AuthProvider";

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
      <AppShellGate>{children}</AppShellGate>
    </AuthProvider>
  );
}
