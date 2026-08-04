"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef } from "react";

/** Manzildagi `?id=...` bo'yicha tegishli yozuvning panelini ochadi.
 *
 * Boshqa bo'limdan bitta yozuvga o'tish shu orqali ishlaydi: masalan bola
 * kartochkasidan ota-onaning ustiga bosilganda `/parents?id=...` ga o'tiladi
 * va o'sha ota-onaning paneli darhol ochiladi. Ilgari bunday o'tish alohida
 * to'liq sahifaga olib borardi — u boshqacha ko'rinar va yon menyu noto'g'ri
 * bo'limni yoqib turardi.
 *
 * Qaytaradigan funksiya panel yopilganda chaqiriladi: `?id=` manzilda qolsa,
 * sahifa yangilanganda panel o'z-o'zidan qayta ochilardi.
 */
export function usePanelFromQuery(
  basePath: string,
  open: (id: string) => void | Promise<void>,
  ready: boolean,
): () => void {
  const router = useRouter();
  const searchParams = useSearchParams();
  // Bir marta ochilgandan keyin qayta ochilmasin: foydalanuvchi panelni
  // yopgach, effekt yana ishga tushib uni ochib yubormasligi kerak.
  const ochilgan = useRef<string | null>(null);

  useEffect(() => {
    const id = searchParams.get("id");
    if (!ready || !id || ochilgan.current === id) return;
    ochilgan.current = id;
    void open(id);
  }, [ready, searchParams, open]);

  return useCallback(() => {
    if (searchParams.get("id")) router.replace(basePath);
  }, [searchParams, router, basePath]);
}
