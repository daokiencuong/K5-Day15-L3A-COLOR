const apiUrl = process.env.API_URL?.trim();

if (!apiUrl) {
  throw new Error("Set API_URL to the public backend HTTPS URL in Vercel Environment Variables.");
}

const backend = new URL(apiUrl);
if (
  backend.protocol !== "https:" ||
  backend.username ||
  backend.password ||
  backend.pathname !== "/" ||
  backend.search ||
  backend.hash
) {
  throw new Error("API_URL must be a public HTTPS origin without a path or credentials.");
}

export const config = {
  framework: null,
  buildCommand: null,
  outputDirectory: "public",
  rewrites: [
    { source: "/:path*", destination: `${backend.origin}/:path*` },
  ],
};
