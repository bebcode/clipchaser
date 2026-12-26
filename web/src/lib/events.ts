import { useEffect } from "react"

import {
  queryClient,
  type ClipDetail,
  type Stream,
  type StreamDetail,
  type Task,
} from "./api"

type Event =
  | { type: "task"; task: Task }
  | { type: "stream"; id: string }
  | { type: "clip"; id: string; stream_id: string }

function putTask(tasks: Task[], task: Task) {
  return tasks.some((t) => t.id === task.id)
    ? tasks.map((t) => (t.id === task.id ? task : t))
    : [...tasks, task]
}

function apply(event: Event) {
  if (event.type === "task") {
    const { task } = event
    if (task.kind === "scan")
      queryClient.setQueryData<Stream[]>(["/streams"], (list) =>
        list?.map((s) => (s.id === task.stream_id ? { ...s, scan: task } : s))
      )
    queryClient.setQueryData<StreamDetail>(
      [`/streams/${task.stream_id}`],
      (s) =>
        s && {
          ...s,
          tasks: putTask(s.tasks, task),
          scan: task.kind === "scan" ? task : s.scan,
        }
    )
    if (task.clip_id)
      queryClient.setQueryData<ClipDetail>(
        [`/clips/${task.clip_id}`],
        (c) => c && { ...c, tasks: putTask(c.tasks, task) }
      )
    return
  }
  const stream = event.type === "stream" ? event.id : event.stream_id
  queryClient.invalidateQueries({ queryKey: [`/streams/${stream}`] })
  queryClient.invalidateQueries({ queryKey: ["/streams"] })
  queryClient.invalidateQueries({ queryKey: ["/videos"] })
  if (event.type === "clip")
    queryClient.invalidateQueries({ queryKey: [`/clips/${event.id}`] })
}

/** Keeps every open page in step with the engine. */
export function useEngineEvents(onConnection: (up: boolean) => void) {
  useEffect(() => {
    const source = new EventSource("/api/events")
    let lost = false
    source.onopen = () => {
      onConnection(true)
      if (lost) queryClient.invalidateQueries()
      lost = false
    }
    source.onerror = () => {
      lost = true
      onConnection(false)
    }
    source.onmessage = (e) => apply(JSON.parse(e.data))
    return () => source.close()
  }, [onConnection])
}
