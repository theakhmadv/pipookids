/**
 * Bog'chaning brend nomi.
 *
 * Har bog'cha o'z nomi bilan sotiladi, shuning uchun nom kodda emas, build
 * paytida beriladigan o'zgaruvchida turadi (`BRAND_NAME` → docker-compose →
 * `NEXT_PUBLIC_BRAND_NAME`). Sozlanmagan bo'lsa standart nom ishlatiladi.
 */
export const BRAND_NAME = process.env.NEXT_PUBLIC_BRAND_NAME || "PipooKids";
