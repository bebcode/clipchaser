import { resolve } from "node:path"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"

const engine = process.env.CLIPCHASER_ENGINE ?? "http://127.0.0.1:4747"

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": resolve(import.meta.dirname, "./src") } },
  // the engine serves the built panel, so users need no Node
  build: { outDir: "../engine/clipchaser/web", emptyOutDir: true },
  server: { proxy: { "/api": engine } },
})
