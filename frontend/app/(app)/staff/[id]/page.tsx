"use client";

import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { getUser } from "@/lib/api";

/** Eski manzil — foydalanuvchini o'z bo'limidagi panelga yo'naltiradi.
 *
 * Bu sahifa har qanday foydalanuvchini ko'rsatardi, shu sababli ota-ona ham
 * xodimlar bo'limida ochilardi: yon menyu "Xodimlar" ni yoqib turar, ko'rinishi
 * esa ro'yxatlardagi paneldan farq qilardi. Ilova ichida bu yerga havola
 * qolmagan edi — shuning uchun u eski uslubda qotib qolgan.
 *
 * Rolni bilish uchun avval foydalanuvchi so'raladi: tarbiyachi "Xodimlar"ga,
 * ota-ona "Ota-onalar"ga boradi. So'rov muvaffaqiyatsiz bo'lsa xodimlar
 * ro'yxatiga qaytariladi — bo'sh ekranda qolib ketmasin.
 */
export default function StaffDetailRedirect() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { token, loading } = useAuth();
  const [xato, setXato] = useState(false);

  useEffect(() => {
    if (loading || !token) return;
    let bekor = false;
    getUser(token, id)
      .then((u) => {
        if (bekor) return;
        router.replace(u.role === "parent" ? `/parents?id=${id}` : `/staff?id=${id}`);
      })
      .catch(() => {
        if (bekor) return;
        setXato(true);
        router.replace("/staff");
      });
    return () => {
      bekor = true;
    };
  }, [loading, token, id, router]);

  return (
    <p className="text-sm text-[var(--color-muted)]">
      {xato ? "Foydalanuvchi topilmadi" : "Ochilmoqda..."}
    </p>
  );
}
