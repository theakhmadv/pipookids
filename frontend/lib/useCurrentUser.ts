"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { getMe, type UserOut } from "@/lib/api";
import { clearTokens, getAccessToken } from "@/lib/auth";

export function useCurrentUser() {
  const router = useRouter();
  const [user, setUser] = useState<UserOut | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const accessToken = getAccessToken();
    if (!accessToken) {
      router.replace("/sign-in");
      return;
    }
    setToken(accessToken);
    getMe(accessToken)
      .then(setUser)
      .catch(() => {
        clearTokens();
        router.replace("/sign-in");
      })
      .finally(() => setLoading(false));
  }, [router]);

  return { user, token, loading };
}
