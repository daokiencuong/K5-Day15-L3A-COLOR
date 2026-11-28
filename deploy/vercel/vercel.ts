const railwayUrl = process.env.RAILWAY_URL?.trim();

if (!railwayUrl) {
  throw new Error("Set RAILWAY_URL to the public Railway HTTPS URL in Vercel Environment Variables.");
}

const railway = new URL(railwayUrl);
if (
  railway.protocol !== "https:" ||
  railway.username ||
  railway.password ||
  railway.pathname !== "/" ||
  railway.search ||
  railway.hash
) {
  throw new Error("RAILWAY_URL must be a public HTTPS origin without a path or credentials.");
}

export const config = {
  framework: null,
  buildCommand: null,
  outputDirectory: "public",
  rewrites: [
    { source: "/:path*", destination: `${railway.origin}/:path*` },
  ],
};
