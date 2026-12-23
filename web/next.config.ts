import type { NextConfig } from "next";

const api = process.env.API_ORIGIN ?? "http://127.0.0.1:8000";

const config: NextConfig = {
  poweredByHeader: false,
  compress: false, // compression would hold back the streamed answer
  // Locally, anything under /api that Next does not serve goes to the Python API.
  // On Vercel the same routing is done by vercel.json.
  async rewrites() {
    return {
      beforeFiles: [],
      afterFiles: [],
      fallback: [{ source: "/api/:path*", destination: `${api}/api/:path*` }],
    };
  },
};

export default config;
