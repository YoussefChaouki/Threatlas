/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  output: "standalone",
  // Compression would buffer the event stream.
  compress: false,
  typedRoutes: true,
};

export default nextConfig;
