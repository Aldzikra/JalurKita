"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { getJson, type Pengguna } from "@/lib/api";

// Hanya id yang disimpan di browser; profil, poin, dan lencana selalu dibaca dari DB.
// ponytail: masuk tanpa kata sandi (cari email) sampai auth JWT di T12
const STORAGE_KEY = "jalurkita-sesi-v1";

type SessionValue = {
  user: Pengguna | null;
  hydrated: boolean;
  login: (email: string) => Promise<void>;
  logout: () => void;
  refresh: () => Promise<void>;
  setShowName: (value: boolean) => Promise<void>;
  /** Simpan sebagian profil; melempar Error berisi pesan backend (mis. username dipakai). */
  simpan: (patch: Partial<Pengguna>) => Promise<void>;
  unggahAvatar: (file: File) => Promise<void>;
};

const SessionContext = createContext<SessionValue | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Pengguna | null>(null);
  const [hydrated, setHydrated] = useState(false);

  const muat = useCallback(async (id: string) => {
    try {
      setUser(await getJson<Pengguna>(`/users/${id}`));
    } catch {
      // id lama tidak ada lagi di DB (mis. DB di-reset): keluar
      window.localStorage.removeItem(STORAGE_KEY);
      setUser(null);
    }
  }, []);

  useEffect(() => {
    const id = window.localStorage.getItem(STORAGE_KEY);
    (id ? muat(id) : Promise.resolve()).finally(() => setHydrated(true));
  }, [muat]);

  const login = useCallback(
    async (email: string) => {
      const { id } = await getJson<{ id: string }>(`/users/lookup?email=${encodeURIComponent(email)}`);
      window.localStorage.setItem(STORAGE_KEY, id);
      await muat(id);
    },
    [muat],
  );

  const logout = useCallback(() => {
    window.localStorage.removeItem(STORAGE_KEY);
    setUser(null);
  }, []);

  const refresh = useCallback(async () => {
    if (user) await muat(user.id);
  }, [user, muat]);

  const setShowName = useCallback(
    async (value: boolean) => {
      if (!user) return;
      await getJson(`/users/${user.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ show_name: value }),
      });
      setUser({ ...user, show_name: value });
    },
    [user],
  );

  const simpan = useCallback(
    async (patch: Partial<Pengguna>) => {
      if (!user) return;
      await getJson(`/users/${user.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(patch),
      });
      await muat(user.id);
    },
    [user, muat],
  );

  const unggahAvatar = useCallback(
    async (file: File) => {
      if (!user) return;
      const form = new FormData();
      form.append("foto", file);
      await getJson(`/users/${user.id}/avatar`, { method: "POST", body: form });
      await muat(user.id);
    },
    [user, muat],
  );

  const value = useMemo(
    () => ({ user, hydrated, login, logout, refresh, setShowName, simpan, unggahAvatar }),
    [user, hydrated, login, logout, refresh, setShowName, simpan, unggahAvatar],
  );
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionValue {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error("useSession harus dipakai di dalam SessionProvider");
  return ctx;
}
