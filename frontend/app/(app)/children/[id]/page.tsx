"use client";

import { useParams, useRouter } from "next/navigation";
import { useEffect } from "react";

/** Eski manzil — bolalar ro'yxatidagi panelga yo'naltiradi.
 *
 * Bu sahifa ilgari bolaning ma'lumotini alohida, boshqacha ko'rinishda
 * chiqarardi: amallar oddiy matn havola edi, ro'yxatlardagi panelga o'xshamasdi.
 * Ilova ichida bu yerga hech qanday havola qolmagan edi — aynan shuning uchun
 * u yangilanmay, eski uslubda qolib ketgan.
 *
 * Marshrutning o'zi saqlanadi: kimdir manzilni saqlab qo'ygan bo'lsa,
 * havola buzilmasdan o'sha bolaning paneli ochiladi.
 */
export default function ChildDetailRedirect() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();

  useEffect(() => {
    router.replace(`/children?id=${id}`);
  }, [router, id]);

  return <p className="text-sm text-[var(--color-muted)]">Ochilmoqda...</p>;
}
