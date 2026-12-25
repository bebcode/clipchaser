import { readFileSync } from "node:fs"
import { defineConfig } from "vite"

const SITE = "https://clipchaser.vercel.app" // a new domain is changed here and in public/robots.txt
const PAGES = { "index.html": "/", "downloads/index.html": "/downloads/" }

const part = (name) => readFileSync(`${import.meta.dirname}/parts/${name}.html`, "utf8")

/** Addresses, language links and the preview picture: the same for every page. */
function head(path, turkish) {
  const at = (tr) => SITE + (tr ? "/tr" : "") + path
  return `<link rel="canonical" href="${at(turkish)}" />
    <link rel="alternate" hreflang="en" href="${at(false)}" />
    <link rel="alternate" hreflang="tr" href="${at(true)}" />
    <link rel="alternate" hreflang="x-default" href="${at(false)}" />
    <meta property="og:url" content="${at(turkish)}" />
    <meta property="og:type" content="website" />
    <meta property="og:site_name" content="ClipChaser" />
    <meta property="og:locale" content="${turkish ? "tr_TR" : "en_US"}" />
    <meta property="og:image" content="${SITE}/${turkish ? "og-tr" : "og"}.png" />
    <meta property="og:image:width" content="1200" />
    <meta property="og:image:height" content="630" />
    <meta name="twitter:card" content="summary_large_image" />
    <link rel="icon" type="image/svg+xml" href="/icon.svg" />
    <link rel="apple-touch-icon" href="/apple-touch-icon.png" />`
}
const switcher = (path, turkish) =>
  turkish
    ? `<a class="quiet" id="language" href="${path}" hreflang="en" lang="en" aria-label="EN: Read in English">EN</a>`
    : `<a class="quiet" id="language" href="/tr${path}" hreflang="tr" lang="tr" aria-label="TR: Türkçe oku">TR</a>`

const ATTRIBUTES = String.raw`(?:\s+[\w:-]+(?:="[^"]*")?)*`
/** English is in the page and Turkish beside it: this keeps one of the two. */
function translate(html, turkish) {
  if (turkish) {
    html = html.replace(new RegExp(String.raw`<(\w+)(${ATTRIBUTES}\s+data-tr="([^"]*)"${ATTRIBUTES})\s*>[\s\S]*?</\1>`, "g"), "<$1$2>$3</$1>")
    for (const name of ["aria-label", "content"])
      html = html.replace(new RegExp(String.raw`(\s${name}=)"[^"]*"(\s+data-tr-${name}=)("[^"]*")`, "g"), "$1$3$2$3")
    html = html
      .replace('<html lang="en">', '<html lang="tr">')
      .replace(/href="\/"/g, 'href="/tr/"')
      .replace(/href="\/downloads\/"/g, 'href="/tr/downloads/"')
  }
  return html.replace(/\s+data-tr(?:-[\w-]+)?="[^"]*"/g, "")
}
const page = (html, path, turkish) =>
  translate(html, turkish).replace("<!-- head -->", () => head(path, turkish)).replace("<!-- language -->", () => switcher(path, turkish))

const sitemap = () => {
  const links = Object.values(PAGES).map(
    (path) => `<xhtml:link rel="alternate" hreflang="en" href="${SITE}${path}"/><xhtml:link rel="alternate" hreflang="tr" href="${SITE}/tr${path}"/>`,
  )
  const urls = Object.values(PAGES).flatMap((path, i) => ["", "/tr"].map((tr) => `<url><loc>${SITE}${tr}${path}</loc>${links[i]}</url>`))
  return `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n${urls.join("\n")}\n</urlset>\n`
}

export default defineConfig(({ command }) => ({
  build: { rolldownOptions: { input: [...Object.keys(PAGES), "404.html"] } },
  worker: { format: "es" },
  plugins: [
    {
      // <!-- part: footer --> becomes parts/footer.html, so all pages share one header, footer and icon set
      name: "parts",
      transformIndexHtml: { order: "pre", handler: (html) => html.replace(/<!-- part: (\w+) -->/g, (_, name) => part(name)) },
    },
    {
      // the dev server shows English only; the build writes every page a second time in Turkish, under /tr/
      name: "languages",
      enforce: "post",
      transformIndexHtml: (html, { path }) => (command === "serve" ? page(html, path.replace("index.html", ""), false) : html),
      generateBundle(_, files) {
        for (const [file, path] of Object.entries(PAGES)) {
          const html = files[file].source
          files[file].source = page(html, path, false)
          this.emitFile({ type: "asset", fileName: `tr/${file}`, source: page(html, path, true) })
        }
        files["404.html"].source = page(files["404.html"].source, "/", false)
        this.emitFile({ type: "asset", fileName: "sitemap.xml", source: sitemap() })
      },
    },
  ],
}))
