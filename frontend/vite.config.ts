import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const target = env.VITE_API_TARGET || "http://127.0.0.1:18761";
  return {
    plugins: [react()],
    server: {
      host: "127.0.0.1",
      port: 18762,
      strictPort: true,
      proxy: {
        "/api": {
          target,
          changeOrigin: true,
        },
      },
    },
    preview: {
      host: "127.0.0.1",
      port: 18762,
      strictPort: true,
    },
  };
});
