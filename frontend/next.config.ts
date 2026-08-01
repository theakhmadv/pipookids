import type { NextConfig } from "next";

/** Sahifaga begona skript kirsa nima qila olishini cheklaydi.
 *
 * Tokenlar endi `httpOnly` cookie'da bo'lgani uchun o'g'irlab bo'lmaydi, lekin
 * CSP undan oldingi qadam: begona skriptning umuman ishga tushishiga yo'l
 * qo'ymaydi. Sarlavha nginx'da emas, shu yerda turadi — shunda har bir yangi
 * bog'cha serveriga o'zi bilan birga boradi va lokal ishga tushirishda ham
 * sinaladi.
 */
const isDev = process.env.NODE_ENV !== "production";

/** Production'da API shu domenda (`pipookids.com/api/*`), ya'ni `'self'` yetarli.
 * Lokal ishga tushirishda esa u boshqa portda (`localhost:8000`) — o'sha manzil
 * qo'shilmasa, dev rejimida hamma so'rov bloklanadi. */
function apiOrigin(): string | null {
  const url = process.env.NEXT_PUBLIC_API_URL;
  if (!url) return "http://localhost:8000";
  try {
    return new URL(url).origin;
  } catch {
    // Nisbiy manzil (masalan "/api") — demak shu domenda.
    return null;
  }
}

const connectSources = ["'self'", apiOrigin()].filter(Boolean).join(" ");

const CSP = [
  "default-src 'self'",
  // Next.js sahifani jonlantirish uchun inline skript joylaydi; telegram.org —
  // bot ichidagi ilova uchun rasmiy SDK. React dev rejimida `eval()` ishlatadi,
  // production qurilmasida esa umuman ishlatmaydi — shuning uchun bu yumshatish
  // faqat lokal ishga tushirishda qo'shiladi.
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""} https://telegram.org`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  `connect-src ${connectSources}`,
  // Telegram Web mini-ilovani iframe ichida ochadi; boshqa hech kim saytni
  // o'z sahifasiga joylay olmaydi.
  "frame-ancestors 'self' https://web.telegram.org",
  "base-uri 'self'",
  "form-action 'self'",
  "object-src 'none'",
].join("; ");

const nextConfig: NextConfig = {
  // Build natijasi o'ziga kerakli node_modules bilan birga bitta papkaga
  // yig'iladi. Bunisiz production image ichida butun `node_modules` va manba
  // kodi qolib ketardi — image 997 MB edi. Har yangi bog'cha serveriga shu
  // image ko'chiriladi, shuning uchun hajm bevosita deploy vaqtiga ta'sir qiladi.
  output: "standalone",

  async headers() {
    return [
      {
        source: "/:path*",
        headers: [{ key: "Content-Security-Policy", value: CSP }],
      },
    ];
  },
};

export default nextConfig;
