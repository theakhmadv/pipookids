"use client";

import { useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { ApiError, type AuditLogOut, listAuditLogs } from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

const ACTION_LABELS: Record<string, string> = {
  "invoice.cancel": "Invoys bekor qilindi",
  "invoice.update_amount": "Invoys summasi o'zgartirildi",
  "invoice.record_payment": "To'lov qayd etildi",
  "invoice.confirm_payment": "To'lov tasdiqlandi",
  "invoice.reject_payment": "To'lov rad etildi",
  "child.create": "Bola qo'shildi",
  "child.update": "Bola ma'lumotlari o'zgartirildi",
  "child.delete": "Bola o'chirildi",
  "user.create_teacher": "Tarbiyachi qo'shildi",
  "user.create_parent": "Ota-ona qo'shildi",
  "user.update": "Foydalanuvchi o'zgartirildi",
  "user.delete": "Foydalanuvchi o'chirildi",
};

function formatDateTime(value: string): string {
  return new Date(value).toLocaleString("uz-UZ", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function AuditLogsPage() {
  const { user, token, loading } = useCurrentUser();
  const [logs, setLogs] = useState<AuditLogOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [fetching, setFetching] = useState(true);

  useEffect(() => {
    if (!token) return;
    listAuditLogs(token)
      .then(setLogs)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Tarixni yuklashda xatolik yuz berdi"))
      .finally(() => setFetching(false));
  }, [token]);

  if (loading || !user) return null;

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-black">
      <AppHeader active="/audit-logs" role={user.role} />

      <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
        <h1 className="text-xl font-semibold text-zinc-950 dark:text-zinc-50">Amallar tarixi</h1>
        <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
          Moliyaviy va boshqa muhim amallar bo&apos;yicha kim, qachon, nima qilgani.
        </p>

        {error && <p className="mt-4 text-sm text-red-600 dark:text-red-400">{error}</p>}

        {fetching ? (
          <p className="mt-6 text-sm text-zinc-500 dark:text-zinc-400">Yuklanmoqda...</p>
        ) : logs.length === 0 ? (
          <p className="mt-6 text-sm text-zinc-500 dark:text-zinc-400">Hozircha yozuvlar yo&apos;q.</p>
        ) : (
          <div className="mt-6 flex flex-col gap-2">
            {logs.map((log) => (
              <div
                key={log.id}
                className="rounded-xl border border-zinc-200 bg-white p-4 text-sm dark:border-zinc-800 dark:bg-zinc-950"
              >
                <div className="flex items-center justify-between gap-4">
                  <span className="font-medium text-zinc-950 dark:text-zinc-50">
                    {ACTION_LABELS[log.action] ?? log.action}
                  </span>
                  <span className="whitespace-nowrap text-xs text-zinc-500 dark:text-zinc-400">
                    {formatDateTime(log.created_at)}
                  </span>
                </div>
                <p className="mt-1 text-zinc-500 dark:text-zinc-400">
                  {log.actor_name ?? "Noma'lum foydalanuvchi"}
                </p>
                {log.details && (
                  <p className="mt-2 break-words text-xs text-zinc-400 dark:text-zinc-500">
                    {Object.entries(log.details)
                      .filter(([, v]) => v !== null && v !== undefined && v !== "")
                      .map(([k, v]) => `${k}: ${v}`)
                      .join(" · ")}
                  </p>
                )}
              </div>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
