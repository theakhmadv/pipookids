"use client";

import Script from "next/script";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ApiError, telegramWebAppLogin } from "@/lib/api";
import { setAccessToken } from "@/lib/auth";
import { setupTelegramViewport } from "@/lib/telegram";

export default function TelegramAppPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);

  async function handleSdkLoad() {
    const webApp = window.Telegram?.WebApp;
    if (!webApp || !webApp.initData) {
      setError("Bu sahifa faqat Telegram bot ichidan ochilishi kerak.");
      return;
    }

    // Oyna shu yerda sozlanadi — ilovaning Telegram ichidagi yagona kirish
    // nuqtasi shu sahifa. Keyingi sahifalarga o'tish oynani qaytarmaydi:
    // yoyilgan holat sahifaga emas, Telegram konteyneriga tegishli.
    setupTelegramViewport(webApp);

    try {
      const tokens = await telegramWebAppLogin(webApp.initData);
      setAccessToken(tokens.access_token);
      router.replace("/dashboard");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Kirishda xatolik yuz berdi. Qaytadan urinib ko'ring."
      );
    }
  }

  return (
    <>
      <Script
        src="https://telegram.org/js/telegram-web-app.js"
        strategy="afterInteractive"
        onLoad={handleSdkLoad}
      />
      <div className="flex min-h-screen items-center justify-center bg-zinc-50 px-6 dark:bg-black">
        {error ? (
          <p className="max-w-sm text-center text-sm text-red-600 dark:text-red-400">{error}</p>
        ) : (
          <p className="text-sm text-zinc-500 dark:text-zinc-400">Kirilmoqda...</p>
        )}
      </div>
    </>
  );
}
