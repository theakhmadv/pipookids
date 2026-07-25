"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { ApiError, type AuditLogOut, listAuditLogs } from "@/lib/api";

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

const PAGE_SIZE = 100;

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
  const { user, token, loading } = useAuth();
  const [logs, setLogs] = useState<AuditLogOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [fetching, setFetching] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [hasMore, setHasMore] = useState(false);

  useEffect(() => {
    if (!token) return;
    listAuditLogs(token, { limit: PAGE_SIZE })
      .then((data) => {
        setLogs(data);
        setHasMore(data.length === PAGE_SIZE);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Tarixni yuklashda xatolik yuz berdi"))
      .finally(() => setFetching(false));
  }, [token]);

  async function loadMore() {
    if (!token) return;
    setLoadingMore(true);
    try {
      const data = await listAuditLogs(token, { limit: PAGE_SIZE, offset: logs.length });
      setLogs((prev) => [...prev, ...data]);
      setHasMore(data.length === PAGE_SIZE);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Tarixni yuklashda xatolik yuz berdi");
    } finally {
      setLoadingMore(false);
    }
  }

  if (loading || !user) return null;

  return (
    <>
      <div className="pb-4">
        <h1 className="text-2xl font-medium text-black dark:text-white">Amallar tarixi</h1>
        <p className="mt-1 text-sm text-[var(--color-muted)]">
          Moliyaviy va boshqa muhim amallar bo&apos;yicha kim, qachon, nima qilgani.
        </p>
      </div>

      {error && (
        <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
          {error}
        </p>
      )}

      {fetching ? (
        <p className="text-sm text-[var(--color-muted)]">Yuklanmoqda...</p>
      ) : logs.length === 0 ? (
        <p className="text-sm text-[var(--color-muted)]">Hozircha yozuvlar yo&apos;q.</p>
      ) : (
        <div className="flex flex-col gap-2">
          {logs.map((log) => (
            <div
              key={log.id}
              className="rounded-2xl border border-[var(--color-panel-border)] bg-white p-4 text-sm dark:border-zinc-800 dark:bg-zinc-950"
            >
              <div className="flex items-center justify-between gap-4">
                <span className="font-medium text-black dark:text-white">
                  {ACTION_LABELS[log.action] ?? log.action}
                </span>
                <span className="whitespace-nowrap text-xs text-[var(--color-muted)]">
                  {formatDateTime(log.created_at)}
                </span>
              </div>
              <p className="mt-1 text-[var(--color-muted)]">
                {log.actor_name ?? "Noma'lum foydalanuvchi"}
              </p>
              {log.details && (
                <p className="mt-2 break-words text-xs text-[var(--color-muted)]">
                  {Object.entries(log.details)
                    .filter(([, v]) => v !== null && v !== undefined && v !== "")
                    .map(([k, v]) => `${k}: ${v}`)
                    .join(" · ")}
                </p>
              )}
            </div>
          ))}
          {hasMore && (
            <button
              onClick={loadMore}
              disabled={loadingMore}
              className="mt-2 self-center rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              {loadingMore ? "Yuklanmoqda..." : "Yana ko'rsatish"}
            </button>
          )}
        </div>
      )}
    </>
  );
}
