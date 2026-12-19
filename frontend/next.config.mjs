
/** @type {import('next').NextConfig} */
const nextConfig = {
  // Allow ngrok domain for dev
  allowedDevOrigins: ['unflowering-unexplicitly-scarlet.ngrok-free.dev'],

  // Hide the dev indicator (N button) in development
  devIndicators: false,

  images: {
    remotePatterns: [
      {
        protocol: 'https',
        hostname: 'storage.googleapis.com',
        pathname: '/attendx-572c8.firebasestorage.app/**',
      },
    ],
  },

  async headers() {
    return [
      {
        source: '/:path*',
        headers: [
          // No other site may show this one inside a frame.
          { key: 'X-Frame-Options', value: 'DENY' },
          { key: 'Content-Security-Policy', value: "frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self'" },
          // Files are used only as the type they are served as.
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
          // The camera and location are for this site alone; the microphone is never used.
          { key: 'Permissions-Policy', value: 'camera=(self), geolocation=(self), microphone=()' },
        ],
      },
    ];
  },
};

export default nextConfig;
