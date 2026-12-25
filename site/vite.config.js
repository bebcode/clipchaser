import { readFileSync } from "node:fs"
import { defineConfig } from "vite"

export default defineConfig({
  build: { rolldownOptions: { input: ["index.html", "downloads/index.html"] } },
  plugins: [
    {
      // <!-- part: footer --> becomes parts/footer.html, so both pages share one header, footer and icon set
      name: "parts",
      transformIndexHtml: {
        order: "pre",
        handler: (html) => html.replace(/<!-- part: (\w+) -->/g, (_, name) => readFileSync(`${import.meta.dirname}/parts/${name}.html`, "utf8")),
      },
    },
  ],
})
