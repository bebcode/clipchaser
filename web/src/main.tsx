import { StrictMode } from "react"
import { createRoot } from "react-dom/client"

import "./index.css"
import App from "./App"

// a file dropped beside its place must not open instead of the panel
for (const event of ["dragover", "drop"] as const)
  window.addEventListener(event, (e) => {
    if (e.dataTransfer?.types.includes("Files")) e.preventDefault()
  })

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>
)
