"use client";

import { useCallback, useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import {
  ApiError,
  type GroupOut,
  type MessageOut,
  createMessage,
  listGroups,
  listMessages,
} from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

const SCOPE_LABELS: Record<string, string> = {
  tenant: "Umumiy e'lon",
  group: "Guruhga",
  individual: "Bitta ota-onaga",
};

export default function MessagesPage() {
  const { user, token, loading } = useCurrentUser();
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [messages, setMessages] = useState<MessageOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const canSendTenantWide = user?.role === "tenant_admin";
  const canSend = user?.role === "tenant_admin" || user?.role === "teacher";

  const [scope, setScope] = useState<string>("group");
  const [content, setContent] = useState("");
  const [groupId, setGroupId] = useState("");
  const [parentPhone, setParentPhone] = useState("");

  function groupName(groupId: string | null) {
    return groups.find((g) => g.id === groupId)?.name ?? "—";
  }

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      const [groupsData, messagesData] = await Promise.all([
        canSend ? listGroups(token) : Promise.resolve<GroupOut[]>([]),
        listMessages(token),
      ]);
      setGroups(groupsData);
      setMessages(messagesData);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, canSend]);

  useEffect(() => {
    reload();
  }, [reload]);

  async function handleSend(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setError(null);
    try {
      await createMessage(token, {
        scope,
        content,
        target_group_id: scope === "group" ? groupId : undefined,
        target_parent_phone: scope === "individual" ? parentPhone : undefined,
      });
      setContent("");
      setParentPhone("");
      setNotice("Xabar yuborildi");
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Xabar yuborishda xatolik");
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-zinc-50 dark:bg-black">
        <p className="text-sm text-zinc-500 dark:text-zinc-400">Yuklanmoqda...</p>
      </div>
    );
  }
  if (!user) return null;

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-black">
      <AppHeader active="/messages" role={user.role} />

      <main className="mx-auto max-w-2xl px-6 py-10">
        {error && (
          <p className="mb-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
            {error}
          </p>
        )}
        {notice && (
          <p className="mb-4 rounded-lg bg-emerald-50 px-4 py-2 text-sm text-emerald-700 dark:bg-emerald-950 dark:text-emerald-400">
            {notice}
          </p>
        )}

        {canSend && (
          <section className="mb-8 rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
            <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Xabar yuborish</h2>
            <form onSubmit={handleSend} className="mt-3 flex flex-col gap-2">
              <select
                value={scope}
                onChange={(e) => setScope(e.target.value)}
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              >
                <option value="group">Guruhga</option>
                <option value="individual">Bitta ota-onaga</option>
                {canSendTenantWide && <option value="tenant">Umumiy e'lon</option>}
              </select>

              {scope === "group" && (
                <select
                  required
                  value={groupId}
                  onChange={(e) => setGroupId(e.target.value)}
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                >
                  <option value="">Guruhni tanlang</option>
                  {groups.map((g) => (
                    <option key={g.id} value={g.id}>
                      {g.name}
                    </option>
                  ))}
                </select>
              )}

              {scope === "individual" && (
                <input
                  type="tel"
                  required
                  value={parentPhone}
                  onChange={(e) => setParentPhone(e.target.value)}
                  placeholder="Ota-ona telefon raqami"
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                />
              )}

              <textarea
                required
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="Xabar matni"
                rows={3}
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm outline-none focus:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />

              <button className="mt-1 self-start rounded-lg bg-zinc-950 px-3 py-1.5 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-50 dark:text-zinc-950 dark:hover:bg-zinc-200">
                Yuborish
              </button>
            </form>
          </section>
        )}

        <section className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="text-sm font-medium text-zinc-950 dark:text-zinc-50">Xabarlar</h2>
          <ul className="mt-3 flex flex-col gap-3">
            {messages.map((m) => (
              <li key={m.id} className="rounded-lg border border-zinc-100 p-3 dark:border-zinc-900">
                <div className="flex items-center justify-between text-xs text-zinc-500 dark:text-zinc-400">
                  <span>
                    {SCOPE_LABELS[m.scope] ?? m.scope}
                    {m.scope === "group" && m.target_group_id ? ` · ${groupName(m.target_group_id)}` : ""}
                  </span>
                  <span>{new Date(m.sent_at).toLocaleString("uz-UZ")}</span>
                </div>
                <p className="mt-1 text-sm text-zinc-900 dark:text-zinc-100">{m.content}</p>
              </li>
            ))}
            {messages.length === 0 && (
              <li className="py-4 text-center text-sm text-zinc-400">Hozircha xabarlar yo&apos;q</li>
            )}
          </ul>
        </section>
      </main>
    </div>
  );
}
