/** @type {import('next').NextConfig} */

// Where the FastAPI backend lives. The browser always calls same-origin /api/*,
// and Next.js proxies it here, so no CORS setup or public backend URL is needed.
// Accepts a full URL or a bare host (Render's `fromService.host` gives a bare host).
function backendUrl() {
  const raw = process.env.BACKEND_URL || process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
  const withScheme = /^https?:\/\//.test(raw) ? raw : `https://${raw}`;
  return withScheme.replace(/\/+$/, '');
}

const nextConfig = {
  reactStrictMode: true,
  // Self-contained server bundle for the Docker image; ignored by Vercel.
  output: 'standalone',
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: `${backendUrl()}/api/:path*`,
      },
    ];
  },
};

module.exports = nextConfig;
