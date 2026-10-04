import type { NextConfig } from "next";

// One .env for the whole repository. In a container the settings come from outside.
try {
  process.loadEnvFile("../.env");
} catch {}

const config: NextConfig = {
  poweredByHeader: false,
  output: "standalone",
  agentRules: false,
  experimental: { agentUpgrade: false },
  // Browser and API share one address, so the session cookie needs no exceptions.
  // Behind Caddy these requests never get here, see deploy/Caddyfile.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${process.env.API_URL ?? "http://localhost:8000"}/:path*` }];
  },
  async redirects() {
    return [{ source: "/dashboard/payment-methods", destination: "/dashboard/payouts", permanent: true }];
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          // Share links and reset links must not reach other sites
          { key: "Referrer-Policy", value: "same-origin" },
        ],
      },
    ];
  },
};

export default config;
