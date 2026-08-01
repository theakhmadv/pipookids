/** Access token faqat xotirada saqlanadi.
 *
 * Ilgari ikkala token ham `localStorage` da yotardi va sahifaga begona skript
 * kirsa (XSS) ularni o'qib olib, uzoq muddat kirib turishi mumkin edi. Endi:
 *
 * - refresh token — backend qo'yadigan `httpOnly` cookie'da, JavaScript uni
 *   umuman ko'rmaydi, ya'ni o'g'irlab chiqib bo'lmaydi;
 * - access token — shu yerda, oddiy o'zgaruvchida. U 30 daqiqada eskiradi va
 *   sahifa yangilanishi bilan yo'qoladi; o'rniga cookie orqali yangisi olinadi.
 *
 * Diskda hech narsa qolmaydi.
 */
let accessToken: string | null = null;

export function setAccessToken(token: string) {
  accessToken = token;
}

export function getAccessToken(): string | null {
  return accessToken;
}

export function clearTokens() {
  accessToken = null;
}
