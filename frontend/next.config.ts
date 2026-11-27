import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // proxy ke FastAPI agar browser tidak butuh CORS
  rewrites: async () => [
    { source: "/api/:path*", destination: `${process.env.API_URL ?? "http://localhost:8000"}/:path*` },
  ],
};

export default nextConfig;
