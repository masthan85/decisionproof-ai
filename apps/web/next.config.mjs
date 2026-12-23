/** Security headers for every page. The API sets its own. */
const csp = [
  "default-src 'self'",
  "script-src 'self' 'unsafe-inline'" + (process.env.NODE_ENV === "development" ? " 'unsafe-eval'" : ""),
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob: " + (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"),
  "connect-src 'self' " + (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"),
  "font-src 'self' data:",
  "frame-ancestors 'none'",
].join("; ");
export default {
  reactStrictMode: true,
  devIndicators: false,
  transpilePackages: ["@decisionproof/ui"],
  poweredByHeader: false,
  distDir: process.env.NEXT_DIST_DIR || ".next",
  async headers() {
    return [{ source: "/(.*)", headers: [
      { key: "Content-Security-Policy", value: csp },
      { key: "X-Content-Type-Options", value: "nosniff" },
      { key: "Referrer-Policy", value: "no-referrer" },
    ] }];
  },
};
