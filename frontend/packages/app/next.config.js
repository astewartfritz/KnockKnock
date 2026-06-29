/** @type {import('next').NextConfig} */
const nextConfig = {
  transpilePackages: ["@knock/shared"],
  images: {
    remotePatterns: [
      { protocol: "https", hostname: "**" },
    ],
  },
};

module.exports = nextConfig;
