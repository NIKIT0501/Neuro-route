import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

/* Local, on-device accounts. There is no server login: the point is to keep each person's projects and
   preferences separate in this browser. The passcode is hashed (PBKDF2) but this is NOT strong security. */

export interface User { id: string; name: string; email: string; role: string; startPage: "overview" | "projects"; guest: boolean; salt: string; hash: string | null; createdAt: string }
const USERS = "neuroroute.users.v1", SESSION = "neuroroute.session.v1";

const read = <T,>(k: string, d: T): T => { try { const v = localStorage.getItem(k); return v ? (JSON.parse(v) as T) : d; } catch { return d; } };
const write = (k: string, v: unknown) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* storage unavailable */ } };
const rnd = () => Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, "0")).join("");

async function hash(pass: string, salt: string): Promise<string> {
  if (!globalThis.crypto?.subtle) { let h = 5381; for (const c of salt + pass) h = ((h << 5) + h + c.charCodeAt(0)) | 0; return "x" + (h >>> 0).toString(16); }
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(pass), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: new TextEncoder().encode(salt), iterations: 60000 }, key, 256);
  return Array.from(new Uint8Array(bits), (b) => b.toString(16).padStart(2, "0")).join("");
}

interface Ctx {
  user: User | null;
  signUp: (p: { name: string; email: string; role: string; pass: string }) => Promise<string | null>;
  signIn: (email: string, pass: string) => Promise<string | null>;
  guest: () => void;
  signOut: () => void;
  update: (p: Partial<Pick<User, "name" | "role" | "startPage">>) => void;
}
const C = createContext<Ctx | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [users, setUsers] = useState<User[]>(() => read<User[]>(USERS, []));
  const [uid, setUid] = useState<string | null>(() => read<string | null>(SESSION, null));
  const user = users.find((u) => u.id === uid) ?? null;
  const save = (u: User[]) => { setUsers(u); write(USERS, u); };
  const login = (id: string) => { setUid(id); write(SESSION, id); };

  const signUp: Ctx["signUp"] = useCallback(async ({ name, email, role, pass }) => {
    const mail = email.trim().toLowerCase();
    if (users.some((u) => !u.guest && u.email === mail)) return "An account with this email already exists on this device.";
    const salt = rnd(), u: User = { id: "u_" + rnd(), name: name.trim(), email: mail, role: role.trim(), startPage: "overview", guest: false, salt, hash: await hash(pass, salt), createdAt: new Date().toISOString() };
    save([...users, u]); login(u.id); return null;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [users]);
  const signIn: Ctx["signIn"] = useCallback(async (email, pass) => {
    const u = users.find((x) => !x.guest && x.email === email.trim().toLowerCase());
    if (!u || u.hash !== (await hash(pass, u.salt))) return "Email or passcode is not correct.";
    login(u.id); return null;
  }, [users]);
  const guest = useCallback(() => {
    const g = users.find((u) => u.guest);
    if (g) return login(g.id);
    const u: User = { id: "u_" + rnd(), name: "Guest", email: "", role: "", startPage: "overview", guest: true, salt: "", hash: null, createdAt: new Date().toISOString() };
    save([...users, u]); login(u.id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [users]);
  const signOut = useCallback(() => { setUid(null); write(SESSION, null); }, []);
  const update: Ctx["update"] = useCallback((p) => save(users.map((u) => (u.id === uid ? { ...u, ...p } : u))),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [users, uid]);
  const v = useMemo(() => ({ user, signUp, signIn, guest, signOut, update }), [user, signUp, signIn, guest, signOut, update]);
  return <C.Provider value={v}>{children}</C.Provider>;
}
export const useAuth = () => { const c = useContext(C); if (!c) throw new Error("AuthProvider missing"); return c; };
