import type { NextConfig } from "next";

const api = process.env.API_ORIGIN ?? "http://127.0.0.1:8000";

const config: NextConfig = {
  poweredByHeader: false,
  // Headers for everything this app serves itself; the Python API sets its own.
  async headers() {
    const headers = Object.entries({
      "x-content-type-options": "nosniff",
      "referrer-policy": "strict-origin-when-cross-origin",
      "cross-origin-resource-policy": "same-origin",
      "permissions-policy": "camera=(), microphone=(), geolocation=()",
    }).map(([key, value]) => ({ key, value }));
    return [{ source: "/((?!api/(?!auth/)).*)", headers }];
  },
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
