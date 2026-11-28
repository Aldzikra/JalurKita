import type { NextConfig } from "next";

const dev = process.env.NODE_ENV !== "production";
const PETA = "https://tiles.openfreemap.org";

// CSP: hanya sumber sendiri + basemap OpenFreeMap; MapLibre butuh worker blob:.
// 'unsafe-inline' untuk skrip bootstrap Next; 'unsafe-eval' hanya di mode dev (HMR).
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${dev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  `img-src 'self' data: blob: ${PETA}`,
  `connect-src 'self' ${PETA}${dev ? " ws:" : ""}`,
  `font-src 'self' data: ${PETA}`,
  "worker-src 'self' blob:",
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "object-src 'none'",
].join("; ");

const nextConfig: NextConfig = {
  // proxy ke FastAPI: same-origin, sehingga cookie refresh SameSite=Strict ikut terkirim
  rewrites: async () => [
    { source: "/api/:path*", destination: `${process.env.API_URL ?? "http://localhost:8000"}/:path*` },
  ],
  headers: async () => [
    {
      source: "/:path*",
      headers: [
        { key: "Content-Security-Policy", value: csp },
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "X-Frame-Options", value: "DENY" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        // GPS & kamera dipakai halaman unggah; lainnya dimatikan
        { key: "Permissions-Policy", value: "geolocation=(self), camera=(self), microphone=()" },
      ],
    },
  ],
};

export default nextConfig;
