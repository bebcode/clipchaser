import { QueryClientProvider, useQuery } from "@tanstack/react-query"
import { Clapperboard, Settings } from "lucide-react"
import { useEffect, useState } from "react"
import { flushSync } from "react-dom"
import {
  Link,
  Route,
  Router,
  Switch,
  useLocation,
  type AroundNavHandler,
} from "wouter"

import { NewVersion } from "@/components/new-version"
import { Welcome } from "@/components/welcome"
import { WindowBar } from "@/components/window-bar"
import { Appear } from "@/components/ui/appear"
import { Toaster } from "@/components/ui/sonner"
import { active, get, queryClient, type Stream } from "@/lib/api"
import { useEngineEvents } from "@/lib/events"
import { t, useLocale } from "@/lib/i18n"
import { EditorPage } from "@/pages/editor"
import { Home } from "@/pages/home"
import { SettingsPage } from "@/pages/settings"
import { StreamPage } from "@/pages/stream"

const tab =
  "flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm text-muted-foreground outline-none transition-colors hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 aria-[current=page]:text-foreground"

/** Pages flow into each other where the browser can do it. */
const flow: AroundNavHandler = (navigate, to, options) => {
  if (!document.startViewTransition) return navigate(to, options)
  document.startViewTransition(() => {
    flushSync(() => navigate(to, options))
    // in our own window the page scrolls, not the document
    for (const e of [document.documentElement, document.querySelector("main")])
      e?.scrollTo({ top: 0, behavior: "instant" })
  })
}

/** A scan can take half an hour: the browser tab tells how far it is, and that it is done. */
function useTabTitle() {
  const { data } = useQuery(get<Stream[]>("/streams"))
  const locale = useLocale()
  const running = data?.find((s) => active(s.scan))
  const [watched, setWatched] = useState<string>()
  if (running && running.id !== watched) setWatched(running.id)
  const finished = running
    ? undefined
    : data?.find((s) => s.id === watched && s.scan?.state === "done")
  const percent = running && Math.round(running.scan!.progress * 100)
  const name = running?.title
  useEffect(() => {
    if (percent !== undefined) {
      document.title = `${t("percent", { n: percent })} · ${name || "ClipChaser"}`
      return
    }
    const rest = () => {
      if (!document.hidden) document.title = "ClipChaser"
    }
    if (finished && document.hidden)
      document.title = `${t("scanReady")} · ${finished.title}`
    else rest()
    document.addEventListener("visibilitychange", rest)
    return () => document.removeEventListener("visibilitychange", rest)
  }, [percent, name, finished, locale])
}

function Shell() {
  useLocale()
  const [path] = useLocation()
  const [up, setUp] = useState(true)
  useEngineEvents(setUp)
  useTabTitle()
  return (
    <>
      {/* the editor has a bar of its own */}
      <header className={path.startsWith("/klip/") ? "hidden" : "drag"}>
        <div className="mx-auto flex h-14 max-w-6xl items-center gap-6 px-4 own-window:max-w-none own-window:pr-36">
          <Link
            href="/"
            className="flex items-center gap-2 rounded-md font-semibold outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            <img src="/icon.svg" alt="" className="size-6" />
            ClipChaser
          </Link>
          <nav className="ml-auto flex">
            <Link
              href="/"
              className={tab}
              aria-current={path === "/" ? "page" : undefined}
            >
              <Clapperboard className="size-4" /> {t("streams")}
            </Link>
            <Link
              href="/ayarlar"
              className={tab}
              aria-current={path === "/ayarlar" ? "page" : undefined}
            >
              <Settings className="size-4" /> {t("settings")}
            </Link>
          </nav>
        </div>
      </header>
      <Appear show={!up}>
        <p
          role="alert"
          className="bg-destructive/15 px-4 py-2 text-center text-sm"
        >
          {t("offlineBar")}
        </p>
      </Appear>
      {!path.startsWith("/klip/") && <NewVersion />}
      <main>
        <Switch>
          <Route path="/" component={Home} />
          <Route path="/yayin/:id">
            {({ id }) => <StreamPage key={id} id={id} />}
          </Route>
          <Route path="/klip/:id">{({ id }) => <EditorPage id={id} />}</Route>
          <Route path="/ayarlar" component={SettingsPage} />
          <Route>
            <p className="px-4 py-16 text-center text-muted-foreground">
              {t("notFoundPage")}
            </p>
          </Route>
        </Switch>
      </main>
      <Welcome />
      <WindowBar />
      <Toaster position="bottom-center" />
    </>
  )
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <Router aroundNav={flow}>
        <Shell />
      </Router>
    </QueryClientProvider>
  )
}
