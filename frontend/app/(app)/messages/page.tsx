"use client";

import { useCallback, useMemo, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { PhoneInput } from "@/components/PhoneInput";
import {
  ApiError,
  type GroupOut,
  type MessageOut,
  createMessage,
  listGroups,
  listMessages,
} from "@/lib/api";
import { useAutoReload } from "@/lib/useAutoReload";

const SCOPE_LABELS: Record<string, string> = {
  tenant: "Umumiy e'lon",
  group: "Guruhga",
  individual: "Bitta ota-onaga",
};

const PAGE_SIZE = 100;

export default function MessagesPage() {
  const { user, token, loading } = useAuth();
  const [groups, setGroups] = useState<GroupOut[]>([]);
  const [messages, setMessages] = useState<MessageOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const [hasMore, setHasMore] = useState(false);

  const canSendTenantWide = user?.role === "tenant_admin";
  const isTeacher = user?.role === "teacher";
  const canSend = user?.role === "tenant_admin" || isTeacher;

  const [scope, setScope] = useState<string>("group");
  const [content, setContent] = useState("");
  const [groupId, setGroupId] = useState("");
  const [parentPhone, setParentPhone] = useState("");
  const [sending, setSending] = useState(false);

  const ownGroup = useMemo(
    () => (isTeacher && user ? groups.find((g) => g.teacher_ids.includes(user.id)) : undefined),
    [isTeacher, user, groups]
  );

  function groupName(groupId: string | null) {
    return groups.find((g) => g.id === groupId)?.name ?? "—";
  }

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      const [groupsData, messagesData] = await Promise.all([
        canSend ? listGroups(token) : Promise.resolve<GroupOut[]>([]),
        listMessages(token, { limit: PAGE_SIZE }),
      ]);
      setGroups(groupsData);
      setMessages(messagesData);
      setHasMore(messagesData.length === PAGE_SIZE);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    }
  }, [token, canSend]);

  useAutoReload(reload);

  async function loadMoreMessages() {
    if (!token) return;
    setLoadingMore(true);
    try {
      const data = await listMessages(token, { limit: PAGE_SIZE, offset: messages.length });
      setMessages((prev) => [...prev, ...data]);
      setHasMore(data.length === PAGE_SIZE);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Ma'lumotlarni yuklashda xatolik");
    } finally {
      setLoadingMore(false);
    }
  }

  // Tarbiyachiga o'z guruhi avtomatik tanlanadi. Ilgari bu effektda edi: sahifa
  // avval "guruh tanlanmagan" holatida chizilib, keyin effekt ishlagach qayta
  // chizilardi. Render paytida to'g'irlansa, oraliq holat umuman ko'rinmaydi.
  if (ownGroup && !groupId) setGroupId(ownGroup.id);

  async function handleSend(e: React.FormEvent) {
    e.preventDefault();
    if (!token || sending) return;
    setError(null);
    setSending(true);
    try {
      await createMessage(token, {
        scope,
        content,
        target_group_id: scope === "group" ? groupId : undefined,
        target_parent_phone: scope === "individual" ? parentPhone : undefined,
      });
      setContent("");
      setParentPhone("");
      setNotice(
        scope === "individual"
          ? "Xabar yuborildi"
          : "Xabar qabul qilindi — ota-onalarga Telegram orqali yuborilmoqda."
      );
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Xabar yuborishda xatolik");
    } finally {
      setSending(false);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--color-panel)] dark:bg-black">
        <p className="text-sm text-[var(--color-muted)]">Yuklanmoqda...</p>
      </div>
    );
  }
  if (!user) return null;

  return (
    <div className="mx-auto max-w-2xl">
        <div className="pb-4">
          <h1 className="text-2xl font-medium text-black dark:text-white">Xabarlar</h1>
          <p className="mt-1 text-sm text-[var(--color-muted)]">
            {canSend ? "Guruhlarga yoki ota-onalarga xabar yuboring" : "Sizga yuborilgan xabarlar"}
          </p>
        </div>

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
          <section className="mb-8 rounded-2xl border border-[var(--color-panel-border)] bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
            <h2 className="text-sm font-medium text-black dark:text-white">Xabar yuborish</h2>
            <form onSubmit={handleSend} className="mt-3 flex flex-col gap-2">
              <select
                value={scope}
                onChange={(e) => setScope(e.target.value)}
                className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              >
                <option value="group">Guruhga</option>
                <option value="individual">Bitta ota-onaga</option>
                {canSendTenantWide && <option value="tenant">Umumiy e&apos;lon</option>}
              </select>

              {scope === "group" &&
                (isTeacher ? (
                  <p className="rounded-lg border border-[var(--color-panel-border)] bg-[var(--color-panel)] px-3 py-1.5 text-sm text-black dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50">
                    {ownGroup ? ownGroup.name : "Sizga guruh biriktirilmagan"}
                  </p>
                ) : (
                  <select
                    required
                    value={groupId}
                    onChange={(e) => setGroupId(e.target.value)}
                    className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
                  >
                    <option value="">Guruhni tanlang</option>
                    {groups.map((g) => (
                      <option key={g.id} value={g.id}>
                        {g.name}
                      </option>
                    ))}
                  </select>
                ))}

              {scope === "individual" && (
                <>
                  <PhoneInput required value={parentPhone} onChange={setParentPhone} />
                  {isTeacher && (
                    <p className="text-xs text-[var(--color-muted)]">
                      Faqat o&apos;z guruhingizdagi ota-onalarga yuborishingiz mumkin.
                    </p>
                  )}
                </>
              )}

              <textarea
                required
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="Xabar matni"
                rows={3}
                className="rounded-lg border border-[var(--color-panel-border)] px-3 py-1.5 text-sm outline-none focus:border-[var(--color-brand)] dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
              />

              <button
                disabled={sending}
                className="mt-1 self-start rounded-lg border border-[var(--color-brand-border)] bg-[var(--color-brand)] px-3 py-1.5 text-sm font-medium text-white hover:brightness-110 disabled:opacity-50"
              >
                {sending ? "Yuborilmoqda..." : "Yuborish"}
              </button>
            </form>
          </section>
        )}

        <section className="rounded-2xl border border-[var(--color-panel-border)] bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="text-sm font-medium text-black dark:text-white">Xabarlar</h2>
          <ul className="mt-3 flex flex-col gap-3">
            {messages.map((m) => (
              <li
                key={m.id}
                className="rounded-lg border border-[var(--color-panel-border)] p-3 dark:border-zinc-900"
              >
                <div className="flex items-center justify-between text-xs text-[var(--color-muted)]">
                  <span>
                    {SCOPE_LABELS[m.scope] ?? m.scope}
                    {m.scope === "group" && m.target_group_id ? ` · ${groupName(m.target_group_id)}` : ""}
                  </span>
                  <span>{new Date(m.sent_at).toLocaleString("uz-UZ")}</span>
                </div>
                <p className="mt-1 text-sm text-black dark:text-zinc-100">{m.content}</p>
              </li>
            ))}
            {messages.length === 0 && (
              <li className="py-4 text-center text-sm text-[var(--color-muted)]">Hozircha xabarlar yo&apos;q</li>
            )}
          </ul>
          {hasMore && (
            <button
              onClick={loadMoreMessages}
              disabled={loadingMore}
              className="mt-3 w-full rounded-lg border border-[var(--color-panel-border)] px-4 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              {loadingMore ? "Yuklanmoqda..." : "Yana ko'rsatish"}
            </button>
          )}
        </section>
      </div>
  );
}
