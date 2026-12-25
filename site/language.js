/** Every page exists in both languages, under / and /tr/ (vite.config.js). */
export const turkish = document.documentElement.lang === "tr"

// the choice is remembered, so vercel.json does not send the reader back by the language of the browser
document.querySelector("#language").addEventListener("click", (e) => {
  document.cookie = `language=${e.currentTarget.hreflang}; path=/; max-age=31536000; samesite=lax; secure`
})
