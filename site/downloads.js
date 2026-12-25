import { start } from "./language.js"

// marks the reader's own system in the list and the table; phones match none
const agent = navigator.userAgent
const system = /Android|iPhone|iPad/.test(agent) ? "" : /Windows/.test(agent) ? "windows" : /Mac/.test(agent) ? "mac" : /Linux/.test(agent) ? "linux" : ""
for (const e of document.querySelectorAll(`[data-system="${system}"]`)) e.classList.add("yours")

start()
