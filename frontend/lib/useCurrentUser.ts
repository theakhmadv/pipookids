"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { getMe, onAccessTokenChange, refreshAccessToken, type UserOut } from "@/lib/api";
import { clearTokens, getAccessToken, setAccessToken } from "@/lib/auth";

export function useCurrentUser() {
  const router = useRouter();
  const [user, setUser] = useState<UserOut | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      // Access token faqat xotirada — sahifa yangilanganda yo'qoladi. Uni
      // httpOnly cookie'dagi refresh token orqali tiklaymiz; cookie ham
      // bo'lmasa (yoki eskirgan bo'lsa) foydalanuvchi kirmagan hisoblanadi.
      let accessToken = getAccessToken();
      if (!accessToken) {
        try {
          const { access_token } = await refreshAccessToken();
          setAccessToken(access_token);
          accessToken = access_token;
        } catch {
          if (cancelled) return;
          clearTokens();
          setLoading(false);
          router.replace("/sign-in");
          return;
        }
      }

      try {
        const me = await getMe(accessToken);
        if (cancelled) return;
        setToken(accessToken);
        setUser(me);
      } catch {
        // getMe ichida 401 bo'lsa api.ts allaqachon bir marta yangilashga urinib
        // ko'rgan — bu yerga yetib kelgani sessiya haqiqatan tugaganini bildiradi.
        if (cancelled) return;
        clearTokens();
        router.replace("/sign-in");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    load();

    // api.ts token eskirganda uni o'zi yangilaydi — shu yerda yangi tokenni olib
    // qo'ymasak, sahifalar eski tokenni ushlab qolib, har bir so'rovda ortiqcha
    // yangilashga majbur qilardi. Yangilab bo'lmasa (null) sessiya tugagan.
    const unsubscribe = onAccessTokenChange((fresh) => {
      if (cancelled) return;
      if (fresh) {
        setToken(fresh);
        return;
      }
      clearTokens();
      router.replace("/sign-in");
    });

    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [router]);

  return { user, token, loading };
}
