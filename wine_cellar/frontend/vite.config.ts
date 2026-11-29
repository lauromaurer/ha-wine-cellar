import { svelte } from "@sveltejs/vite-plugin-svelte";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [svelte()],
  // Relative asset URLs: Home Assistant serves the app under a changing
  // Ingress prefix (/api/hassio_ingress/<token>/), so nothing may start with "/".
  base: "./",
  server: {
    proxy: { "/api": "http://localhost:8099" },
  },
});
