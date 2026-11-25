/** The page calls /api/*; Next.js forwards those requests to the Python server (app.py). */
const API_URL = process.env.API_URL || "http://127.0.0.1:8000";

const nextConfig = {
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API_URL}/api/:path*` }];
  },
};

export default nextConfig;
