import { useQuery } from "@tanstack/react-query"
import { Copy, Mail } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"

import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Button, buttonVariants } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { get } from "@/lib/api"
import { errorText, t } from "@/lib/i18n"

const ADDRESS = "info@bebcode.com"

/** Nothing is sent from here: the mail program of the streamer does that, after they have seen the text. */
export function ReportButton() {
  const [open, setOpen] = useState(false)
  const [what, setWhat] = useState("")
  const { data, error } = useQuery({
    ...get<{ text: string }>("/report"),
    enabled: open,
    staleTime: 0,
  })
  const text = [what.trim(), data?.text].filter(Boolean).join("\n\n")
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text)
      toast.success(t("reportCopied"))
    } catch {
      toast.error(t("reportNoCopy"))
    }
  }
  // Windows cuts long mail links off: the report itself is pasted
  const mail = `mailto:${ADDRESS}?subject=${encodeURIComponent("ClipChaser")}&body=${encodeURIComponent(`${what.trim()}\n\n${t("reportPaste")}\n`)}`
  return (
    <AlertDialog open={open} onOpenChange={setOpen}>
      <AlertDialogTrigger render={<Button variant="secondary" />}>
        {t("report")}
      </AlertDialogTrigger>
      <AlertDialogContent className="max-h-[calc(100svh-2rem)] overflow-y-auto sm:max-w-lg!">
        <AlertDialogHeader>
          <AlertDialogTitle>{t("report")}</AlertDialogTitle>
          <AlertDialogDescription>
            {t("reportText", { a: ADDRESS })}
          </AlertDialogDescription>
        </AlertDialogHeader>
        <div>
          <Label htmlFor="report-what">{t("reportWhat")}</Label>
          <Textarea
            id="report-what"
            rows={3}
            maxLength={400}
            className="mt-2"
            value={what}
            onChange={(e) => setWhat(e.target.value)}
          />
        </div>
        <div>
          <Label htmlFor="report-details">{t("reportDetails")}</Label>
          <Textarea
            id="report-details"
            rows={8}
            readOnly
            className="mt-2 max-h-48 font-mono text-xs"
            value={error ? errorText(error) : (data?.text ?? "")}
          />
        </div>
        <AlertDialogFooter>
          <AlertDialogCancel>{t("cancel")}</AlertDialogCancel>
          <Button variant="secondary" disabled={!data} onClick={copy}>
            <Copy /> {t("reportCopy")}
          </Button>
          <a
            href={mail}
            target="_blank"
            rel="noreferrer"
            className={buttonVariants()}
            onClick={copy}
          >
            <Mail /> {t("reportMail")}
          </a>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
