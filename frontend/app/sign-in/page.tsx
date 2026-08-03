"use client";

import { GraduationCap } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { PhoneInput } from "@/components/PhoneInput";
import { ApiError, getTelegramBotUsername, login, requestOtp, verifyLoginCode, verifyOtp } from "@/lib/api";
import { setAccessToken } from "@/lib/auth";
import { BRAND_NAME } from "@/lib/brand";

type Mode = "phone" | "admin";

export default function SignInPage() {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("phone");

  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [otpSent, setOtpSent] = useState(false);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [adminCode, setAdminCode] = useState("");
  const [adminVerificationRequired, setAdminVerificationRequired] = useState(false);
  // Kod yaratildi, lekin pochtaga ketmadi. Bunda kod ekrani baribir ochiladi —
  // aks holda pochta xizmati o'chgan paytda adminlar tizimga umuman kira
  // olmasdi. Foydalanuvchi kodni behuda kutmasligi uchun sabab ko'rsatiladi.
  const [codeDelivered, setCodeDelivered] = useState(true);

  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [botLink, setBotLink] = useState<string | null>(null);

  useEffect(() => {
    getTelegramBotUsername()
      .then((res) => setBotLink(`https://t.me/${res.username}`))
      .catch(() => {});
  }, []);

  async function handleRequestOtp(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await requestOtp(phone);
      setOtpSent(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Kod yuborishda xatolik yuz berdi");
    } finally {
      setLoading(false);
    }
  }

  async function handleVerifyOtp(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const tokens = await verifyOtp(phone, code);
      setAccessToken(tokens.access_token);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Tasdiqlashda xatolik yuz berdi");
    } finally {
      setLoading(false);
    }
  }

  async function handleAdminLogin(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const result = await login(email, password);
      if (result.status === "verification_required") {
        setCodeDelivered(result.code_delivered !== false);
        setAdminVerificationRequired(true);
      } else if (result.access_token && result.refresh_token) {
        setAccessToken(result.access_token);
        router.push("/dashboard");
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Kirishda xatolik yuz berdi");
    } finally {
      setLoading(false);
    }
  }

  async function handleVerifyAdminCode(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const tokens = await verifyLoginCode(email, adminCode);
      setAccessToken(tokens.access_token);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Tasdiqlashda xatolik yuz berdi");
    } finally {
      setLoading(false);
    }
  }

  function switchMode(next: Mode) {
    setMode(next);
    setError(null);
    setOtpSent(false);
    setCode("");
    setAdminVerificationRequired(false);
    setAdminCode("");
    setCodeDelivered(true);
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[var(--color-panel)] px-4 dark:bg-black">
      <div className="animate-page-in w-full max-w-sm rounded-2xl border border-[var(--color-panel-border)] bg-white p-8 shadow-sm dark:border-zinc-800 dark:bg-zinc-950">
        <div className="flex items-center gap-3">
          <GraduationCap className="size-8 shrink-0 text-black dark:text-white" strokeWidth={1.75} />
          <h1 className="text-2xl font-bold text-black dark:text-white">{BRAND_NAME}</h1>
        </div>
        <p className="mt-1 text-sm text-[var(--color-muted)]">Tizimga kirish</p>

        {mode === "phone" ? (
          <>
            {!otpSent ? (
              <>
                {botLink && (
                  <p className="mt-4 rounded-lg bg-[var(--color-panel)] px-3 py-2 text-xs text-[var(--color-muted)] dark:bg-zinc-900 dark:text-zinc-400">
                    Birinchi marta kirayotgan bo&apos;lsangiz, avval{" "}
                    <a
                      href={botLink}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-[var(--color-brand)] underline"
                    >
                      Telegram botga
                    </a>{" "}
                    o&apos;ting, /start bosing va telefon raqamingizni ulashing — kirish kodlari shu yerga keladi.
                  </p>
                )}
                <form onSubmit={handleRequestOtp} className="mt-4 flex flex-col gap-4">
                  <div className="flex flex-col gap-1.5">
                    <label htmlFor="phone" className="text-sm font-medium text-black dark:text-zinc-200">
                      Telefon raqam
                    </label>
                    <PhoneInput
                      id="phone"
                      required
                      value={phone}
                      onChange={setPhone}
                      className="flex items-center rounded-lg border border-[var(--color-panel-border)] px-3 py-2 text-sm focus-within:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900"
                    />
                  </div>

                  {error && <p className="text-sm text-[var(--color-danger)]">{error}</p>}

                  <button
                    type="submit"
                    disabled={loading}
                    className="mt-2 rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
                  >
                    {loading ? "Yuborilmoqda..." : "Kod olish (Telegram orqali)"}
                  </button>
                </form>
              </>
            ) : (
              <form onSubmit={handleVerifyOtp} className="mt-6 flex flex-col gap-4">
                <p className="text-sm text-zinc-500 dark:text-zinc-400">
                  {phone} raqamiga Telegram orqali yuborilgan kodni kiriting
                </p>
                <div className="flex flex-col gap-1.5">
                  <label htmlFor="code" className="text-sm font-medium text-black dark:text-zinc-200">
                    Tasdiqlash kodi
                  </label>
                  <input
                    id="code"
                    inputMode="numeric"
                    required
                    value={code}
                    onChange={(e) => setCode(e.target.value)}
                    className="rounded-lg border border-[var(--color-panel-border)] px-3 py-2 text-sm tracking-widest outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                    placeholder="123456"
                  />
                </div>

                {error && <p className="text-sm text-[var(--color-danger)]">{error}</p>}

                <button
                  type="submit"
                  disabled={loading}
                  className="mt-2 rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
                >
                  {loading ? "Tekshirilmoqda..." : "Tasdiqlash"}
                </button>

                <button
                  type="button"
                  onClick={() => setOtpSent(false)}
                  className="text-sm text-[var(--color-muted)] hover:text-black dark:hover:text-zinc-50"
                >
                  Raqamni o&apos;zgartirish
                </button>
              </form>
            )}

            <p className="mt-6 text-center text-sm text-zinc-500 dark:text-zinc-400">
              <button
                type="button"
                onClick={() => switchMode("admin")}
                className="font-medium text-[var(--color-brand)] underline"
              >
                Email va parol bilan kirish (admin)
              </button>
            </p>
          </>
        ) : !adminVerificationRequired ? (
          <>
            <form onSubmit={handleAdminLogin} className="mt-6 flex flex-col gap-4">
              <div className="flex flex-col gap-1.5">
                <label htmlFor="email" className="text-sm font-medium text-black dark:text-zinc-200">
                  Email
                </label>
                <input
                  id="email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="rounded-lg border border-[var(--color-panel-border)] px-3 py-2 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                  placeholder="admin@bogcha.uz"
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="password" className="text-sm font-medium text-black dark:text-zinc-200">
                  Parol
                </label>
                <input
                  id="password"
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="rounded-lg border border-[var(--color-panel-border)] px-3 py-2 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                  placeholder="••••••••"
                />
              </div>

              {error && <p className="text-sm text-[var(--color-danger)]">{error}</p>}

              <button
                type="submit"
                disabled={loading}
                className="mt-2 rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
              >
                {loading ? "Kirilmoqda..." : "Kirish"}
              </button>
            </form>

            <p className="mt-4 text-center text-sm text-zinc-500 dark:text-zinc-400">
              <Link href="/forgot-password" className="text-[var(--color-brand)] underline">
                Parolni unutdingizmi?
              </Link>
            </p>

            <p className="mt-2 text-center text-sm text-zinc-500 dark:text-zinc-400">
              <button
                type="button"
                onClick={() => switchMode("phone")}
                className="font-medium text-[var(--color-brand)] underline"
              >
                Telefon raqam bilan kirish
              </button>
            </p>
          </>
        ) : (
          <form onSubmit={handleVerifyAdminCode} className="mt-6 flex flex-col gap-4">
            {codeDelivered ? (
              <p className="text-sm text-zinc-500 dark:text-zinc-400">
                {email} manziliga yuborilgan tasdiqlash kodini kiriting
              </p>
            ) : (
              <p className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900 dark:bg-amber-950 dark:text-amber-200">
                Kodni <strong>{email}</strong>{" "}
                manziliga yuborib bo&apos;lmadi — pochta xizmatida muammo bor. Kodni
                kutmang: tizim ta&apos;minotchingizga murojaat qiling, u kodni ayta
                oladi. Kod 5 daqiqa amal qiladi.
              </p>
            )}
            <div className="flex flex-col gap-1.5">
              <label htmlFor="adminCode" className="text-sm font-medium text-black dark:text-zinc-200">
                Tasdiqlash kodi
              </label>
              <input
                id="adminCode"
                inputMode="numeric"
                required
                value={adminCode}
                onChange={(e) => setAdminCode(e.target.value)}
                className="rounded-lg border border-[var(--color-panel-border)] px-3 py-2 text-sm tracking-widest outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                placeholder="123456"
              />
            </div>

            {error && <p className="text-sm text-[var(--color-danger)]">{error}</p>}

            <button
              type="submit"
              disabled={loading}
              className="mt-2 rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-4 py-2 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
            >
              {loading ? "Tekshirilmoqda..." : "Tasdiqlash"}
            </button>

            <button
              type="button"
              onClick={() => setAdminVerificationRequired(false)}
              className="text-sm text-[var(--color-muted)] hover:text-black dark:hover:text-zinc-50"
            >
              Orqaga qaytish
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
