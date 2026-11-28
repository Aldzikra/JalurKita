"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { SESI_HABIS, apiFetch, getJson, pesanGalat, refreshToken, setAccessToken, type Pengguna } from "@/lib/api";

// Identitas sepenuhnya dari JWT: saat dibuka, sesi dipulihkan lewat cookie refresh httpOnly.
// Tidak ada id pengguna yang disimpan atau dikirim dari browser.

export type DataDaftar = { email: string; password: string; full_name: string };

type SessionValue = {
  user: Pengguna | null;
  hydrated: boolean;
  /** true bila sesi baru saja berakhir (token kedaluwarsa & refresh gagal) */
  sesiHabis: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (data: DataDaftar) => Promise<void>;
  logout: () => Promise<void>;
  logoutSemua: () => Promise<void>;
  refresh: () => Promise<void>;
  simpan: (patch: Partial<Pengguna>) => Promise<void>;
  unggahAvatar: (file: File) => Promise<void>;
};

const SessionContext = createContext<SessionValue | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Pengguna | null>(null);
  const [hydrated, setHydrated] = useState(false);
  const [sesiHabis, setSesiHabis] = useState(false);

  const muatSaya = useCallback(async () => setUser(await getJson<Pengguna>("/me")), []);

  useEffect(() => {
    refreshToken()
      .then((t) => (t ? muatSaya() : undefined))
      .catch(() => setUser(null))
      .finally(() => setHydrated(true));
    const habis = () => {
      setAccessToken(null);
      setUser(null);
      setSesiHabis(true);
    };
    window.addEventListener(SESI_HABIS, habis);
    return () => window.removeEventListener(SESI_HABIS, habis);
  }, [muatSaya]);

  const masukDengan = useCallback(
    async (path: string, body: unknown) => {
      const res = await apiFetch(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) throw new Error(await pesanGalat(res));
      setAccessToken((await res.json()).access_token);
      setSesiHabis(false);
      await muatSaya();
    },
    [muatSaya],
  );

  const login = useCallback(
    (email: string, password: string) => masukDengan("/auth/login", { email, password }),
    [masukDengan],
  );
  const register = useCallback((data: DataDaftar) => masukDengan("/auth/register", data), [masukDengan]);

  const keluar = useCallback(async (path: string) => {
    await apiFetch(path, { method: "POST" }).catch(() => undefined);
    setAccessToken(null);
    setUser(null);
  }, []);
  const logout = useCallback(() => keluar("/auth/logout"), [keluar]);
  const logoutSemua = useCallback(() => keluar("/auth/logout-all"), [keluar]);

  const refresh = useCallback(async () => {
    if (user) await muatSaya();
  }, [user, muatSaya]);

  const simpan = useCallback(
    async (patch: Partial<Pengguna>) => {
      setUser(
        await getJson<Pengguna>("/me", {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(patch),
        }),
      );
    },
    [],
  );

  const unggahAvatar = useCallback(
    async (file: File) => {
      const form = new FormData();
      form.append("foto", file);
      await getJson("/me/avatar", { method: "POST", body: form });
      await muatSaya();
    },
    [muatSaya],
  );

  const value = useMemo(
    () => ({ user, hydrated, sesiHabis, login, register, logout, logoutSemua, refresh, simpan, unggahAvatar }),
    [user, hydrated, sesiHabis, login, register, logout, logoutSemua, refresh, simpan, unggahAvatar],
  );
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionValue {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error("useSession harus dipakai di dalam SessionProvider");
  return ctx;
}
