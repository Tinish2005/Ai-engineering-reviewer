import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: [
      // Recharts depends on decimal.js-light, whose UMD build checks for a global AMD `define`.
      // Monaco's loader installs one, so if the chart chunk first runs after Monaco has loaded,
      // the library exports nothing and the whole app unmounts. The ESM build has no such check.
      { find: /^decimal\.js-light$/, replacement: 'decimal.js-light/decimal.mjs' },
    ],
  },
})
