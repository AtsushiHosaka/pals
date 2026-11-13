/** @type {import('next').NextConfig} */
const nextConfig = {
  allowedDevOrigins: ["127.0.0.1", "localhost"],
  devIndicators: false,
  output: "standalone",
  poweredByHeader: false,
  reactStrictMode: true
};

export default nextConfig;
