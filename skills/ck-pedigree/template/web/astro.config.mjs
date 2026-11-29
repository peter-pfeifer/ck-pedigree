import { defineConfig } from 'astro/config';

export default defineConfig({
  trailingSlash: 'always',
  build: { format: 'directory' },
  // náhľad z iného počítača (Tailscale, VM): povolené názvy stroja – reference/web.md, Náhľad z iného počítača
  // vite: {
  //   preview: { allowedHosts: ['nazov-stroja', '.ts.net'] },
  //   server: { allowedHosts: ['nazov-stroja', '.ts.net'] },
  // },
});
