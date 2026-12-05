import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  images: {
    // BGG serves game images from this CDN.
    remotePatterns: [{ protocol: "https", hostname: "cf.geekdo-images.com" }],
  },
};

export default nextConfig;
