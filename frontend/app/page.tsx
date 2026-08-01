"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

export default function Home() {
  const router = useRouter();

  useEffect(() => {
    // Sessiya bor-yo'qligini bu yerdan bilib bo'lmaydi: refresh token httpOnly
    // cookie'da va JavaScript uni ko'rmaydi. /dashboard ning o'zi cookie orqali
    // sessiyani tiklashga urinadi va uddalay olmasa kirish sahifasiga qaytaradi.
    router.replace("/dashboard");
  }, [router]);

  return null;
}
