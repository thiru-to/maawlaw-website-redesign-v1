// @ts-check
import { defineConfig } from 'astro/config';
import tailwindcss from "@tailwindcss/vite";
import cloudflare from '@astrojs/cloudflare';
import sitemap from '@astrojs/sitemap';
import icon from 'astro-icon';

// https://astro.build/config
export default defineConfig({
  site: 'https://www.maawlaw.com',
  trailingSlash: 'ignore',
  adapter: cloudflare({
    // Resize/optimize images at build time (Sharp) instead of deferring to
    // Cloudflare's Images runtime binding — the site is fully static, so
    // there's no need for per-request transforms or an Images account/quota.
    imageService: 'compile',
  }),
  integrations: [sitemap(), icon()],
  vite: {
    plugins: [tailwindcss()],
  },
});
