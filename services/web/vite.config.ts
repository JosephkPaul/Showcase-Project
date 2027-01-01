import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  // Small files stay files. Our nginx forbids everything that is written into the page itself.
  build: { assetsInlineLimit: 0 },
  test: { environment: "jsdom", include: ["{src,demo}/**/*.test.tsx"] },
});
