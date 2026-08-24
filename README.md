# MAAW LAW

Website for [MAAW LAW](https://www.maawlaw.com), a boutique international business and regulatory law firm in Toronto and New York.

Built with [Astro](https://astro.build), Tailwind CSS, and daisyUI. Deployed to Cloudflare.

## Local development

Requires Node 22.12 or newer.

```sh
bun install
bun astro dev --background
```

The site is served at `http://localhost:4321`.

| Command | Action |
| --- | --- |
| `bun astro dev` | Start the development server |
| `bun astro dev --background` | Start the server as a background process |
| `bun astro dev stop` | Stop the background server |
| `bun astro check` | Type-check the project |
| `bun run build` | Production build to `./dist/` |
| `bun run preview` | Preview the production build |
| `bun run deploy` | Build and deploy with Wrangler |

## Project structure

```text
src/
├── assets/images/   Brand, hero, and people photography
├── components/      Shared UI
├── content/         Articles, about, people, and services
├── data/            Navigation
├── layouts/         Page shell
└── pages/           Routes
```

Hero photographs are 16:9 WebP files. Re-encode replacements with:

```sh
bun scripts/optimize-heroes.mjs
```
