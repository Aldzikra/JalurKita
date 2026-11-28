import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Inter, Space_Grotesk } from "next/font/google";
import "./globals.css";
import "./md3.css";
import { SessionProvider } from "@/components/Session";
import { Header } from "@/components/Header";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const spaceGrotesk = Space_Grotesk({
  subsets: ["latin"],
  variable: "--font-space-grotesk",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "JalurKita — Audit Aksesibilitas Trotoar",
    template: "%s · JalurKita",
  },
  description:
    "Audit aksesibilitas trotoar dari foto: skor per ruas, peta prioritas, dan data untuk pemda.",
  icons: {
    icon: "/brand/jalurkita-icon.svg",
  },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="id" className={`${inter.variable} ${spaceGrotesk.variable}`}>
      <body>
        <SessionProvider>
          <Header />
          <main id="app">{children}</main>
        </SessionProvider>
      </body>
    </html>
  );
}
