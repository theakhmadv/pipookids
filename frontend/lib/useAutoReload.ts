"use client";

import { useEffect } from "react";

/**
 * `reload` ni komponent ochilganda va uning bog'liqliklari o'zgarganda chaqiradi.
 *
 * Deyarli har bir sahifa bir xil narsani yozardi:
 *
 *     const reload = useCallback(async () => { ...setState... }, [token]);
 *     useEffect(() => { reload(); }, [reload]);
 *
 * Bunday yozuvda `reload()` effektning o'zidan sinxron chaqiriladi va React'ning
 * `set-state-in-effect` qoidasi uni ushlaydi: effektdan boshlangan holat
 * o'zgarishi ortiqcha render zanjirini keltirib chiqarishi mumkin. Yuklash
 * `await` ortida bo'lgani uchun bu yerda zanjir amalda yuzaga kelmaydi, lekin
 * qoida buni ajrata olmaydi — va 13 ta sahifada takrorlangan xato qoidani
 * butunlay foydasiz qilib qo'ygan edi: haqiqiy buzilish ham shu shovqin ichida
 * ko'rinmay ketardi.
 *
 * Yuklashni effekt ichida e'lon qilingan funksiyaga o'rash zanjirni ochiq
 * ravishda uzadi va qoidani o'z ishida qoldiradi.
 *
 * `reload` ni `useCallback` ga o'rash shart — aks holda u har renderda yangi
 * funksiya bo'lib, cheksiz yuklash halqasi hosil qiladi.
 */
export function useAutoReload(reload: () => Promise<void>): void {
  useEffect(() => {
    async function run() {
      try {
        await reload();
      } catch (err) {
        // Sahifalarning `reload` funksiyalari xatoni o'zi ushlab, ekranga
        // chiqaradi. Lekin umumiy hook shunga tayanmasligi kerak: biri
        // unutilsa, ushlanmagan promise rad etilishi paydo bo'lardi — u
        // konsolda ko'rinadi-yu, hech qayerda qayd etilmaydi.
        console.error("Ma'lumotni yuklashda ushlanmagan xatolik", err);
      }
    }
    run();
  }, [reload]);
}
