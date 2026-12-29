import { defineConfig } from "vite";

// Relative addresses, so that the site works under any path.
export default defineConfig({
  base: "./",
  build: { outDir: "../_site", emptyOutDir: true, target: "es2022", chunkSizeWarningLimit: 1200 },
});
