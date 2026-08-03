/** Guvohnoma raqamini o'qishga qulay ko'rinishda qaytaradi: "I-SR1234567" → "I-SR 1234567".
 *
 * Bazada seriya va raqam bo'shliqsiz saqlanadi (backend shu ko'rinishni kutadi),
 * shuning uchun bo'shliq faqat ekranga chiqarishda qo'yiladi. Kutilmagan
 * ko'rinishdagi qiymat bo'lsa o'zgartirilmasdan qaytariladi.
 */
export function formatCertificate(value: string | null | undefined): string | null {
  if (!value) return null;
  const trimmed = value.trim();
  const parts = trimmed.match(/^(\D+?)\s*(\d+)$/);
  return parts ? `${parts[1]} ${parts[2]}` : trimmed;
}

/** Foydalanuvchi kiritgan guvohnoma raqamini backend kutgan ko'rinishga keltiradi.
 *
 * Ekranda bo'shliq bilan ko'rinadigan bo'lgani uchun tahrirlashda ham bo'shliq
 * bilan yozilishi tabiiy — bunda so'rov 422 bilan qaytmasligi kerak.
 *
 * `№` ham olib tashlanadi: guvohnomada u "raqam" degan so'zning qisqartmasi va
 * hujjatda ("TN № 45689115") hamda boshqa tizimlarda shunday yoziladi, lekin
 * bazada seriya va raqamning o'zi saqlanadi. Bo'lmasa bir xil guvohnoma
 * ikki xil ko'rinishda yotib qolardi va qidiruv ularni topa olmasdi.
 */
export function normalizeCertificate(value: string): string {
  return value.replace(/[\s№]+/g, "").toUpperCase();
}
