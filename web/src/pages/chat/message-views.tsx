import { useQuery } from "@tanstack/react-query";
import { Check, CheckCircle2, ChevronDown, Copy, Download, ExternalLink, FileText, ImageIcon, Loader2, ShieldQuestion, Square, Volume2, VolumeX, Wrench } from "lucide-react";
import { createContext, useContext, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { AllowFromNowOn } from "@/components/allow-from-now-on";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { api, type AllowRequest, type ApprovalChoices, type ApprovalPreview, type ArtifactRef, type ImageRef, type Message, type ReachOption } from "@/lib/api";
import { useT } from "@/i18n/i18n";
import { approvalRulesMessages } from "@/i18n/messages/approval-rules";
import { chatMessageViewsMessages } from "@/i18n/messages/chat-message-views";
import { commonMessages } from "@/i18n/messages/common";
import type { VoiceStatus } from "@/lib/synthesize";
import { Speaker } from "@/pages/voice/speaker";
import { cn, when } from "@/lib/utils";
import { ApprovalPreviewView } from "./approval-preview";
import { DocumentIcon } from "./document-icon";
import { DocumentPreviewView } from "./document-preview";
import { Markdown } from "./markdown";
import { SaveToStorage } from "./save-to-storage";

/** Where a message's images are read: the console by its cookie, an embedded chat
 * with its token (as a blob). None: images are not shown. */
export const ImageSource = createContext<((imageId: string) => Promise<string>) | null>(null);

function MessageImages({ images }: { images: ImageRef[] }) {
  return (
    <div className="flex max-w-[85%] flex-wrap justify-end gap-2 md:max-w-[70%]">
      {images.map((image) => (
        <MessageImage key={image.id} image={image} />
      ))}
    </div>
  );
}

function MessageImage({ image }: { image: ImageRef }) {
  const t = useT(chatMessageViewsMessages);
  const source = useContext(ImageSource);
  const [open, setOpen] = useState(false);
  const { data: url } = useQuery({
    queryKey: ["chat-image", image.id],
    queryFn: () => source!(image.id),
    enabled: !!source,
    staleTime: Infinity,
    gcTime: 10 * 60_000,
  });
  const box = "max-h-48 max-w-full rounded-xl border bg-muted/40";
  const ratio = { aspectRatio: `${image.width} / ${image.height}` };
  if (!url) return <div className={cn(box, "h-32")} style={ratio} />;
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} className="cursor-zoom-in">
        <img src={url} alt={t("imageAlt")} className={cn(box, "object-contain")} style={ratio} />
      </button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-[min(64rem,calc(100%-2rem))] p-2 sm:max-w-[min(64rem,calc(100%-2rem))] sm:p-2">
          <DialogTitle className="sr-only">{t("image")}</DialogTitle>
          <img src={url} alt={t("imageAlt")} className="max-h-[80dvh] w-full rounded-lg object-contain" />
        </DialogContent>
      </Dialog>
    </>
  );
}

export function MessageView({ message }: { message: Message }) {
  if (message.role === "activity") return <ActivityCard steps={message.text.split("\n")} running={false} />;
  if (message.role === "artifact" && message.artifact) return <ArtifactCard artifact={message.artifact} />;
  if (message.role === "user") {
    return (
      <div className="flex flex-col items-end gap-1">
        {message.images?.length ? <MessageImages images={message.images} /> : null}
        {message.text ? (
          <div className="max-w-[85%] rounded-2xl rounded-br-md bg-bubble px-4 py-2.5 text-bubble-foreground md:max-w-[70%]">
            <Markdown text={message.text} />
          </div>
        ) : null}
        <span className="px-1 text-[11px] text-muted-foreground">
          {message.author ? `${message.author} · ` : ""}
          {message.channel ? `${message.channel} · ` : ""}
          {when(message.created_at)}
        </span>
      </div>
    );
  }
  if (message.role === "tool") {
    return (
      <div className="flex items-start gap-2 rounded-lg border border-dashed px-3 py-2 text-xs text-muted-foreground">
        <Wrench className="mt-0.5 size-3.5 shrink-0" />
        <span className="min-w-0 break-words">{message.text}</span>
      </div>
    );
  }
  return (
    <div className="group flex flex-col gap-1">
      <div className="max-w-full md:max-w-[85%]">
        <Markdown text={message.text} />
      </div>
      <div className="flex h-6 items-center gap-1">
        {message.created_at ? <span className="text-[11px] text-muted-foreground">{when(message.created_at)}</span> : null}
        {message.text ? <CopyAnswer text={message.text} /> : null}
        {message.text ? <SpeakAnswer text={message.text} /> : null}
      </div>
    </div>
  );
}

/** Copies an answer as the agent wrote it (Markdown). Shown on hover on a desktop,
 * always on a touch screen, which has no hover. */
function CopyAnswer({ text }: { text: string }) {
  const t = useT(chatMessageViewsMessages);
  const [done, setDone] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setDone(true);
      setTimeout(() => setDone(false), 1500);
    } catch {
      toast.error(t("copyFailed"));
    }
  };
  return (
    <Button
      size="icon-sm"
      variant="ghost"
      className="copy-answer size-6 text-muted-foreground"
      onClick={() => void copy()}
      aria-label={t("copy")}
      title={t("copy")}
    >
      {done ? <Check /> : <Copy />}
    </Button>
  );
}

/** Splits a message into clips short enough for the speech service, at sentence
 * boundaries, so a long answer plays progressively. */
const SENTENCE_SPLIT = /(?<=[.!?…:])\s+|\n+/;
function chunkForSpeech(text: string, max = 600): string[] {
  const parts = text.split(SENTENCE_SPLIT).map((s) => s.trim()).filter(Boolean);
  const chunks: string[] = [];
  let buffer = "";
  for (const part of parts) {
    if (buffer && buffer.length + part.length + 1 > max) {
      chunks.push(buffer);
      buffer = "";
    }
    buffer = buffer ? `${buffer} ${part}` : part;
  }
  if (buffer) chunks.push(buffer);
  return chunks;
}

/** Reads an answer aloud with the server's voice. Shown only where a server voice is
 * set up (Settings → Speech output) and the reader has the voice right. */
function SpeakAnswer({ text }: { text: string }) {
  const t = useT(chatMessageViewsMessages);
  const { data: status } = useQuery({
    queryKey: ["voice"],
    queryFn: () => api<VoiceStatus>("GET", "/api/voice"),
    retry: false,
    staleTime: 5 * 60_000,
  });
  const speaker = useRef<Speaker | null>(null);
  const [playing, setPlaying] = useState(false);
  useEffect(() => () => speaker.current?.cancel(), []);
  if (!status?.speech) return null;
  const toggle = () => {
    if (playing) {
      speaker.current?.cancel();
      setPlaying(false);
      return;
    }
    const s = (speaker.current ??= new Speaker());
    s.cancel();
    s.unlock();
    s.useServerVoice(Speaker.serverVoiceChoice(status.voice));
    s.beginReply();
    for (const chunk of chunkForSpeech(text)) s.say(chunk);
    setPlaying(true);
    s.whenIdle(() => setPlaying(false));
  };
  return (
    <Button
      size="icon-sm"
      variant="ghost"
      className="copy-answer size-6 text-muted-foreground"
      onClick={toggle}
      aria-label={playing ? t("stopSpeaking") : t("speak")}
      title={playing ? t("stopSpeaking") : t("speak")}
    >
      {playing ? <VolumeX /> : <Volume2 />}
    </Button>
  );
}

const DOCUMENT_LABELS: Record<string, string> = { pdf: "PDF", xlsx: "Excel", docx: "Word", pptx: "PowerPoint", csv: "CSV", txt: "Text" };

/** A page, text or picture an agent made. A page runs in a sandbox of its own origin
 * (the server's policy says so too), so it cannot reach the console or its session. */
export function ArtifactCard({ artifact }: { artifact: ArtifactRef }) {
  const t = useT(chatMessageViewsMessages);
  const src = `/api/artifacts/${encodeURIComponent(artifact.id)}`;
  const picture = artifact.format === "png";
  // A document (a file someone sent, or a workbook an agent made) is only ever
  // downloaded, never shown itself: opening its card shows a preview the server
  // made of it (none for a PDF). Closed at first, so nothing is read until asked.
  const downloadOnly = artifact.format in DOCUMENT_LABELS;
  const previewable = !downloadOnly || artifact.format !== "pdf";
  const [open, setOpen] = useState(!downloadOnly);
  const label = picture ? "PNG" : downloadOnly ? DOCUMENT_LABELS[artifact.format] : artifact.format === "html" ? "HTML" : "Markdown";
  return (
    <div className="w-full max-w-full overflow-hidden rounded-xl border md:max-w-[85%]">
      <div className="flex items-center gap-1 bg-muted/40 py-1 pl-3 pr-1">
        {downloadOnly ? <DocumentIcon of={artifact.format} className="size-4" /> : picture ? <ImageIcon className="size-4 shrink-0 text-muted-foreground" /> : <FileText className="size-4 shrink-0 text-muted-foreground" />}
        <button className="flex min-w-0 flex-1 items-center gap-2 py-1.5 text-left disabled:cursor-default" onClick={() => setOpen(!open)} disabled={!previewable}>
          <span className="truncate text-sm font-medium">{artifact.title}</span>
          <span className="shrink-0 text-[11px] uppercase text-muted-foreground">{label}</span>
          {previewable ? <ChevronDown className={cn("size-4 shrink-0 text-muted-foreground transition-transform", open ? "" : "-rotate-90")} /> : null}
        </button>
        {downloadOnly ? null : (
          <Button asChild size="icon-sm" variant="ghost" title={t("openInNewTab")}>
            <a href={src} target="_blank" rel="noopener noreferrer">
              <ExternalLink />
            </a>
          </Button>
        )}
        <Button asChild size="icon-sm" variant="ghost" title={t("download")}>
          <a href={`${src}?download=1`} download>
            <Download />
          </a>
        </Button>
        <SaveToStorage artifact={artifact} />
      </div>
      {open && downloadOnly && previewable ? <DocumentPreviewView id={artifact.id} /> : null}
      {open && !downloadOnly ? (
        picture ? (
          <a href={src} target="_blank" rel="noopener noreferrer" className="block border-t bg-muted/20">
            <img src={src} alt={artifact.title} className="mx-auto block max-h-[70vh] w-auto max-w-full" />
          </a>
        ) : artifact.format === "html" ? (
          <iframe
            src={src}
            title={artifact.title}
            sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox allow-modals"
            className="block h-[32rem] max-h-[70vh] w-full border-t bg-white"
          />
        ) : (
          <MarkdownArtifact src={src} />
        )
      ) : null}
    </div>
  );
}

function MarkdownArtifact({ src }: { src: string }) {
  const { data, error } = useQuery({
    queryKey: ["artifact", src],
    queryFn: async () => {
      const response = await fetch(src, { credentials: "same-origin" });
      if (!response.ok) throw new Error(`${response.status} ${await response.text()}`);
      return response.text();
    },
    staleTime: Infinity,
  });
  return (
    <div className="max-h-[70vh] overflow-auto border-t px-4 py-3">
      {error ? <span className="text-sm text-destructive">{(error as Error).message}</span> : data === undefined ? <Loader2 className="size-4 animate-spin" /> : <Markdown text={data} />}
    </div>
  );
}

export function StreamingView({ text }: { text: string }) {
  return (
    <div className="max-w-full md:max-w-[85%]">
      <Markdown text={text} />
      <span className="ml-0.5 inline-block h-4 w-1.5 animate-pulse rounded-sm bg-foreground/60 align-middle" />
    </div>
  );
}

/** The steps of one turn, like Slack's status message: live while it runs, then kept. */
export function ActivityCard({ steps, running, onStop }: { steps: string[]; running: boolean; onStop?: () => void }) {
  const t = useT(chatMessageViewsMessages);
  const common = useT(commonMessages);
  const [open, setOpen] = useState(running);
  const expanded = running || open;
  return (
    <div className={cn("w-fit max-w-full rounded-xl border text-sm", running ? "border-warning/60 bg-warning/5" : "bg-muted/40")}>
      <button className="flex w-full items-center gap-2 px-3 py-2 text-left" onClick={() => setOpen(!open)} disabled={running}>
        {running ? <Loader2 className="size-4 animate-spin" /> : <CheckCircle2 className="size-4 text-success" />}
        <span className="font-medium">{running ? t("working") : common("done")}</span>
        <span className="text-xs text-muted-foreground">{t("steps", { count: steps.length })}</span>
      </button>
      {expanded ? (
        <ul className="space-y-1 px-3 pb-2.5 pl-9 text-muted-foreground">
          {steps.map((step, i) => (
            <li key={i} className="break-words">
              {step}
            </li>
          ))}
        </ul>
      ) : null}
      {running && onStop ? (
        <div className="px-3 pb-3">
          <Button size="sm" variant="outline" onClick={onStop}>
            <Square className="size-3" /> {t("stop")}
          </Button>
        </div>
      ) : null}
    </div>
  );
}

export function AskCard({
  id,
  question,
  options,
  preview,
  context,
  answered: answeredElsewhere,
  onAnswered,
  send,
  choices,
  askedFor,
  reaches,
}: {
  id: string;
  question: string;
  options: string[];
  /** What is approved, laid out; without it the question is shown as Markdown. */
  preview?: ApprovalPreview | null;
  context?: React.ReactNode;
  /** An answer given another way, by voice for instance. */
  answered?: string | null;
  onAnswered?: (option: string) => void;
  /** Sends the answer; the console's approvals API unless an embedded chat has its own
   * (which offers no "allow from now on"). */
  send?: (option: string) => Promise<unknown>;
  /** "Allow from now on" and the like, where the approval offers them. */
  choices?: ApprovalChoices;
  /** The person it was asked for, when that is not the viewer. */
  askedFor?: string | null;
  /** Whose calls the viewer may let "allow from now on" cover. */
  reaches?: ReachOption[];
}) {
  const t = useT(chatMessageViewsMessages);
  const rules = useT(approvalRulesMessages);
  const [tapped, setAnswered] = useState<string | null>(null);
  const answered = answeredElsewhere ?? tapped;
  const post = (body: { answer: string; allow?: AllowRequest }) =>
    api("POST", `/api/approvals/${encodeURIComponent(id)}`, body);
  const answer = async (option: string) => {
    try {
      await (send ? send(option) : post({ answer: option }));
      setAnswered(option);
      onAnswered?.(option);
    } catch (error) {
      toast.error((error as Error).message);
    }
  };
  const allow = async (request: AllowRequest) => {
    try {
      const made = await post({ answer: "Yes", allow: request });
      // Yes was given either way; "allowed from now on" only once the rule was made.
      setAnswered((made as { rule_id?: string | null }).rule_id ? rules("allowed") : "Yes");
      onAnswered?.("Yes");
    } catch (error) {
      toast.error((error as Error).message);
    }
  };
  return (
    <div className="min-w-0 rounded-xl border border-warning/60 bg-warning/5 p-3">
      <div className="mb-1 flex items-center gap-2 text-xs font-medium text-muted-foreground">
        <ShieldQuestion className="size-4" /> {t.rich("asks", { context: context ?? null })}
        {askedFor ? <span className="font-normal">· {rules("askedFor", { name: askedFor })}</span> : null}
      </div>
      {preview ? <ApprovalPreviewView id={id} preview={preview} /> : <Markdown text={question} />}
      <div className="mt-3 flex flex-wrap gap-2">
        {answered ? (
          <span className="text-sm text-muted-foreground">→ {answered}</span>
        ) : (
          <>
            {options.map((option, i) => (
              <Button key={option} size="sm" variant={i === 0 ? "default" : "outline"} onClick={() => answer(option)}>
                {option}
              </Button>
            ))}
            {!send && choices?.allow?.length && options.includes("Yes") ? (
              <AllowFromNowOn id={id} choices={choices} reaches={reaches} onAllow={allow} />
            ) : null}
          </>
        )}
      </div>
    </div>
  );
}
