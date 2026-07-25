"use client";

import { createContext, useContext } from "react";
import type { UserOut } from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

type AuthState = {
  user: UserOut | null;
  token: string | null;
  loading: boolean;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const auth = useCurrentUser();
  return <AuthContext.Provider value={auth}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth AuthProvider ichida ishlatilishi kerak");
  }
  return ctx;
}
