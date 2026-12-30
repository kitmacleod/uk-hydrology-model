declare module "*.md" {
  /** HTML, made at build time by vite.config.ts. */
  const html: string;
  export default html;
}
