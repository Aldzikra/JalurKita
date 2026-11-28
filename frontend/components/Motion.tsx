"use client";

import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { formatNumber } from "@/lib/format";

const tanpaGerak = () =>
  typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Muncul (fade + geser naik) saat masuk viewport. `delay` dalam ms untuk efek berurutan. */
export function Reveal({
  children,
  delay = 0,
  className = "",
  as: Tag = "div",
}: {
  children: ReactNode;
  delay?: number;
  className?: string;
  as?: "div" | "section" | "article";
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [tampil, setTampil] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([e]) => {
        if (e.isIntersecting) {
          setTampil(true);
          io.disconnect();
        }
      },
      { threshold: 0.12 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  return (
    <Tag
      ref={ref}
      className={`reveal${tampil ? " in" : ""} ${className}`}
      style={{ "--delay": `${delay}ms` } as CSSProperties}
    >
      {children}
    </Tag>
  );
}

/** Angka yang menghitung naik dari nilai sebelumnya ke `value` (easeOutCubic). */
export function CountUp({ value, durasi = 900, suffix = "" }: { value: number; durasi?: number; suffix?: string }) {
  const [tampil, setTampil] = useState(0);
  const dari = useRef(0);

  useEffect(() => {
    const d = tanpaGerak() ? 0 : durasi; // reduced motion: langsung nilai akhir di frame pertama
    const awal = dari.current;
    const t0 = performance.now();
    let id = 0;
    const langkah = (t: number) => {
      const p = d ? Math.min(1, (t - t0) / d) : 1;
      const v = awal + (value - awal) * (1 - (1 - p) ** 3);
      setTampil(v);
      if (p < 1) id = requestAnimationFrame(langkah);
      else dari.current = value;
    };
    id = requestAnimationFrame(langkah);
    return () => cancelAnimationFrame(id);
  }, [value, durasi]);

  return (
    <>
      {formatNumber(Math.round(tampil))}
      {suffix}
    </>
  );
}
