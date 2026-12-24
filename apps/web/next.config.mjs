// Optional sub-path, e.g. NEXT_PUBLIC_BASE_PATH=quantai/app for GitHub Pages. Empty = domain root (AWS, local).
const base = (process.env.NEXT_PUBLIC_BASE_PATH || "").replace(/^\/+|\/+$/g, "");

/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "export",
  basePath: base ? `/${base}` : "",
  trailingSlash: true,
  images: { unoptimized: true },
  eslint: { ignoreDuringBuilds: true },
  reactStrictMode: true,
};

export default nextConfig;
