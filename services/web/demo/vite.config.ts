import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

/** The page without its servers, as plain files for GitHub Pages: npm run demo */
export default defineConfig({
  root: import.meta.dirname,
  // The site lives in a folder, so no address may begin with a slash.
  base: "./",
  publicDir: "../public",
  plugins: [react()],
  // Small files stay files, because index.html forbids everything that is written into the page.
  build: { outDir: "../dist-demo", emptyOutDir: true, assetsInlineLimit: 0 },
});
