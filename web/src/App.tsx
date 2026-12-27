import { QueryClientProvider, useQuery } from "@tanstack/react-query"
import { useEffect, useState } from "react"
import { flushSync } from "react-dom"
import {
  Route,
  Router,
  Switch,
  useLocation,
  type AroundNavHandler,
} from "wouter"

import { Crash } from "@/components/crash"
import { NewVersion } from "@/components/new-version"
import { ReportDialog } from "@/components/report"
import { SiteHeader } from "@/components/site-header"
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
import { StreamsPage } from "@/pages/streams"
import { VideosPage } from "@/pages/videos"

const SETTINGS = "/ayarlar"

/** Pages flow into each other where the browser can do it. */
const flow: AroundNavHandler = (navigate, to, options) => {
  // from one section to the next only the section changes, not the page
  const within = [location.pathname, to].every((p) => p.startsWith(SETTINGS))
  if (within || !document.startViewTransition) return navigate(to, options)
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
  const editing = path.startsWith("/klip/") // it has a bar of its own
  const [up, setUp] = useState(true)
  useEngineEvents(setUp)
  useTabTitle()
  return (
    <>
      {!editing && <SiteHeader path={path} />}
      <Appear show={!up}>
        <p
          role="alert"
          className="bg-destructive/15 px-4 py-2 text-center text-sm"
        >
          {t("offlineBar")}
        </p>
      </Appear>
      {!editing && <NewVersion />}
      <main>
        <Crash path={path}>
          <Switch>
            <Route path="/" component={Home} />
            <Route path="/yayinlar" component={StreamsPage} />
            <Route path="/yayin/:id">
              {({ id }) => <StreamPage key={id} id={id} />}
            </Route>
            <Route path="/videolar" component={VideosPage} />
            <Route path="/klip/:id">{({ id }) => <EditorPage id={id} />}</Route>
            <Route path="/ayarlar/:section?">
              {({ section }) => <SettingsPage section={section} />}
            </Route>
            <Route>
              <p className="px-4 py-16 text-center text-muted-foreground">
                {t("notFoundPage")}
              </p>
            </Route>
          </Switch>
        </Crash>
      </main>
      <Welcome />
      <ReportDialog />
      <WindowBar />
      <Toaster position="bottom-center" offset={{ top: 72, bottom: 24 }} />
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
