import { marked } from "marked";
import { defineConfig, type Plugin } from "vite";

/** Import a Markdown file as HTML. */
const markdown: Plugin = {
  name: "markdown",
  transform(text, id) {
    if (!id.endsWith(".md")) return;
    const html = (marked.parse(text) as string)
      .replaceAll("<table>", '<div class="scroll"><table>').replaceAll("</table>", "</table></div>");
    return { code: `export default ${JSON.stringify(html)}`, map: null };
  },
};

// Relative addresses, so that the site works under any path.
export default defineConfig({
  base: "./",
  plugins: [markdown],
  server: { fs: { allow: [".."] } },
  build: { outDir: "../_site", emptyOutDir: true, target: "es2022", chunkSizeWarningLimit: 1200 },
});
