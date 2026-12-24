import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const apiPort = process.env.JIMI_API_PORT ?? "8000";
const webPort = Number(process.env.JIMI_WEB_PORT ?? "5173");

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { dedupe: ["react", "react-dom", "i18next", "react-i18next"] },
  server: {
    host: "127.0.0.1",
    port: webPort,
    strictPort: true,
    // The API compares Origin with Host, so the browser's Host must reach it unchanged.
    // The short form of this option would replace it.
    proxy: { "/api": { target: `http://127.0.0.1:${apiPort}`, changeOrigin: false } },
  },
});
