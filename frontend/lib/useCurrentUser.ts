"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ApiError, getMe, refreshAccessToken, type UserOut } from "@/lib/api";
import { clearTokens, getAccessToken, getRefreshToken, setAccessToken } from "@/lib/auth";

export function useCurrentUser() {
  const router = useRouter();
  const [user, setUser] = useState<UserOut | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      const accessToken = getAccessToken();
      if (!accessToken) {
        router.replace("/sign-in");
        return;
      }

      try {
        const me = await getMe(accessToken);
        if (cancelled) return;
        setToken(accessToken);
        setUser(me);
      } catch (err) {
        if (!(err instanceof ApiError)) throw err;

        // Access token eskirgan bo'lishi mumkin — refresh token bilan qayta urinamiz,
        // shunda foydalanuvchi chiqish tugmasini bosmasa, qayta OTP kiritmasdan davom etadi.
        const refreshToken = getRefreshToken();
        if (!refreshToken) {
          clearTokens();
          router.replace("/sign-in");
          return;
        }

        try {
          const { access_token } = await refreshAccessToken(refreshToken);
          setAccessToken(access_token);
          const me = await getMe(access_token);
          if (cancelled) return;
          setToken(access_token);
          setUser(me);
        } catch {
          if (cancelled) return;
          clearTokens();
          router.replace("/sign-in");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, [router]);

  return { user, token, loading };
}
