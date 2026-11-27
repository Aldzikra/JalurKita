"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

const STORAGE_KEY = "jalurkita-demo-v1";
const STARTING_POINTS = 1240;

type DemoState = {
  user: string | null;
  points: number;
  extraReports: number;
  hasNewReport: boolean;
  showName: boolean;
};

const INITIAL_STATE: DemoState = {
  user: null,
  points: STARTING_POINTS,
  extraReports: 0,
  hasNewReport: false,
  showName: true,
};

type DemoContextValue = DemoState & {
  hydrated: boolean;
  login: (name: string) => void;
  logout: () => void;
  submitReport: () => void;
  setShowName: (value: boolean) => void;
};

const DemoContext = createContext<DemoContextValue | null>(null);

export function DemoProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<DemoState>(INITIAL_STATE);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as Partial<DemoState>;
        setState({ ...INITIAL_STATE, ...parsed });
      }
    } catch {
      // Data demo rusak atau localStorage tidak tersedia: pakai nilai awal.
    }
    setHydrated(true);
  }, []);

  useEffect(() => {
    if (!hydrated) return;
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch {
      // Mode privat atau kuota penuh: abaikan, demo tetap berjalan di memori.
    }
  }, [state, hydrated]);

  const login = useCallback((name: string) => {
    setState((current) => ({ ...current, user: name }));
  }, []);

  const logout = useCallback(() => {
    setState((current) => ({ ...current, user: null, points: STARTING_POINTS, hasNewReport: false }));
  }, []);

  const submitReport = useCallback(() => {
    setState((current) => ({
      ...current,
      extraReports: current.extraReports + 1,
      hasNewReport: current.user ? true : current.hasNewReport,
      points: current.user ? current.points + 25 : current.points,
    }));
  }, []);

  const setShowName = useCallback((value: boolean) => {
    setState((current) => ({ ...current, showName: value }));
  }, []);

  const value = useMemo<DemoContextValue>(
    () => ({ ...state, hydrated, login, logout, submitReport, setShowName }),
    [state, hydrated, login, logout, submitReport, setShowName],
  );

  return <DemoContext.Provider value={value}>{children}</DemoContext.Provider>;
}

export function useDemo(): DemoContextValue {
  const context = useContext(DemoContext);
  if (!context) {
    throw new Error("useDemo harus dipakai di dalam DemoProvider");
  }
  return context;
}
