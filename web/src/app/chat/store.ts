// Saved chats live in this browser only (localStorage), one list per account.
export type Msg = { role: "user" | "assistant"; content: string };
export type Chat = { id: string; title: string; updated: number; messages: Msg[] };

const key = (uid: string) => `grandpa.chats.${uid}`;

export function loadChats(uid: string): Chat[] {
  try {
    const raw = localStorage.getItem(key(uid));
    const list = raw ? (JSON.parse(raw) as Chat[]) : [];
    return Array.isArray(list) ? list.sort((a, b) => b.updated - a.updated) : [];
  } catch {
    return [];
  }
}

export function saveChats(uid: string, chats: Chat[]): void {
  try {
    localStorage.setItem(key(uid), JSON.stringify(chats.slice(0, 200)));
  } catch {
    // Storage full or blocked: chats still work for this visit.
  }
}

export function newChat(): Chat {
  return { id: crypto.randomUUID(), title: "New chat", updated: Date.now(), messages: [] };
}

export function titleFrom(text: string): string {
  const t = text.replace(/\s+/g, " ").trim();
  return t.length > 48 ? t.slice(0, 47) + "…" : t || "New chat";
}

export function pref(name: string): string | null {
  try {
    return localStorage.getItem(`grandpa.${name}`);
  } catch {
    return null;
  }
}

export function setPref(name: string, value: string): void {
  try {
    localStorage.setItem(`grandpa.${name}`, value);
  } catch {}
}
