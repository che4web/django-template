import { defineConfig } from "vite";

// Vite отдаёт исходники, а Django — страницы, API и медиа.
export default defineConfig({
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "^/(?!@vite/|@id/|@fs/|node_modules/|blog\\.js(?:\\?|$))": {
        target: process.env.VITE_PROXY_TARGET || "http://127.0.0.1:8000",
        changeOrigin: false,
      },
    },
  },
});
