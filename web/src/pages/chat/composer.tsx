import { ArrowUp, AudioLines, Loader2, Mic, Paperclip, Square, Upload, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { tr, useT } from "@/i18n/i18n";
import { chatComposerMessages } from "@/i18n/messages/chat-composer";
import { cn } from "@/lib/utils";
import { DocumentIcon } from "./document-icon";
import { isDocumentFile, MAX_FILE_MB, MAX_FILES, overTotal, type PendingFile, readDocument, tooLarge } from "./document-files";
import { isImage, MAX_IMAGES, type PendingImage, prepareImage } from "./image-files";
import { VoiceRecorder } from "./voice-recorder";

const coarse = () => window.matchMedia("(pointer: coarse)").matches;

/** Grows with its text. Enter sends on a keyboard; on a touch screen Enter is a new line
 * and the button sends, since a phone keyboard has no Shift+Enter.
 *
 * With `images`, a picture can be pasted, dropped or picked and goes with the text
 * (scaled down first); with `files`, a PDF or an Excel workbook too, as it is. A file
 * dropped anywhere on the page lands here. With `transcribe`, the microphone dictates: what was said is
 * put into the box, to be checked before it is sent. */
export function Composer({
  onSend,
  onStop,
  busy,
  autoFocus,
  placeholder,
  toolbar,
  images: imagesAllowed = false,
  files: filesAllowed = false,
  transcribe,
  onTalk,
}: {
  /** Resolves to false when the message did not go: the box gets it back. */
  onSend: (text: string, images: string[], files: { data: string; name: string }[]) => void | boolean | Promise<void | boolean>;
  onStop?: () => void;
  busy?: boolean;
  autoFocus?: boolean;
  placeholder?: string;
  /** Shown inside the box above the text, e.g. who the message goes to. */
  toolbar?: React.ReactNode;
  images?: boolean;
  /** PDFs and Excel workbooks. */
  files?: boolean;
  transcribe?: (audio: Blob) => Promise<string>;
  /** Opens voice mode; offered while the box is empty. */
  onTalk?: () => void;
}) {
  const t = useT(chatComposerMessages);
  const [text, setText] = useState("");
  const [images, setImages] = useState<PendingImage[]>([]);
  const [docs, setDocs] = useState<PendingFile[]>([]);
  const [preparing, setPreparing] = useState(0);
  const [recording, setRecording] = useState<"off" | "on" | "transcribing">("off");
  const ref = useRef<HTMLTextAreaElement>(null);
  const picker = useRef<HTMLInputElement>(null);
  const recorder = useRef<VoiceRecorder | null>(null);
  const kept = useRef(images);
  kept.current = images;
  const keptDocs = useRef(docs);
  keptDocs.current = docs;
  const attaching = imagesAllowed || filesAllowed;

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
  }, [text]);
  useEffect(() => {
    if (autoFocus && !coarse()) ref.current?.focus();
  }, [autoFocus]);
  useEffect(
    () => () => {
      kept.current.forEach((i) => URL.revokeObjectURL(i.preview));
      recorder.current?.cancel();
    },
    [],
  );

  const add = async (files: File[]) => {
    const say = tr(chatComposerMessages);
    // Any file whose bytes read as text is a document too, so each is looked into.
    const documents = await Promise.all(files.map((f) => filesAllowed && !(imagesAllowed && isImage(f)) && isDocumentFile(f)));
    const refused = files.filter((f, i) => !(imagesAllowed && isImage(f)) && !documents[i]);
    if (refused.length) toast.error(say(filesAllowed ? "notSupported" : "notAnImage", { names: refused.map((f) => f.name).join(", ") }));
    void addDocuments(files.filter((_, i) => documents[i]));
    const wanted = imagesAllowed ? files.filter(isImage) : [];
    if (!wanted.length) return;
    const room = MAX_IMAGES - kept.current.length - preparing;
    if (wanted.length > room) toast.error(say("tooManyImages", { count: MAX_IMAGES }));
    const taken = wanted.slice(0, Math.max(0, room));
    setPreparing((n) => n + taken.length);
    for (const file of taken) {
      try {
        const image = await prepareImage(file);
        setImages((current) => [...current, image]);
      } catch (error) {
        toast.error(`${file.name || say("image")}: ${(error as Error).message}`);
      } finally {
        setPreparing((n) => n - 1);
      }
    }
  };
  const addDocuments = async (files: File[]) => {
    const say = tr(chatComposerMessages);
    for (const file of files) {
      if (keptDocs.current.length >= MAX_FILES) {
        toast.error(say("tooManyFiles", { count: MAX_FILES }));
        return;
      }
      if (tooLarge(file)) {
        toast.error(say("fileTooLarge", { name: file.name, size: MAX_FILE_MB }));
        continue;
      }
      if (overTotal(keptDocs.current, file.size)) {
        toast.error(say("filesTooLarge", { name: file.name }));
        continue;
      }
      try {
        const doc = await readDocument(file);
        keptDocs.current = [...keptDocs.current, doc];
        setDocs(keptDocs.current);
      } catch (error) {
        toast.error(`${file.name}: ${(error as Error).message}`);
      }
    }
  };
  const dropDoc = (index: number) => setDocs((current) => current.filter((_, i) => i !== index));
  const drop = (index: number) =>
    setImages((current) => {
      URL.revokeObjectURL(current[index].preview);
      return current.filter((_, i) => i !== index);
    });

  const send = async () => {
    const value = text.trim();
    if ((!value && !images.length && !docs.length) || preparing) return;
    const sent = images;
    const sentDocs = docs;
    const data = sent.map((i) => i.data);
    setText("");
    setImages([]);
    setDocs([]);
    if ((await onSend(value, data, sentDocs.map(({ data, name }) => ({ data, name })))) === false) {
      // Not sent: put it back, unless something new was typed or added meanwhile.
      setText((current) => current || value);
      setDocs((current) => (current.length ? current : sentDocs));
      setImages((current) => {
        if (!current.length) return sent;
        sent.forEach((i) => URL.revokeObjectURL(i.preview));
        return current;
      });
      return;
    }
    sent.forEach((i) => URL.revokeObjectURL(i.preview));
  };

  const toggleRecording = async () => {
    if (!transcribe) return;
    if (recording === "on") {
      const audio = await recorder.current?.stop();
      recorder.current = null;
      if (!audio) return setRecording("off");
      setRecording("transcribing");
      try {
        const said = (await transcribe(audio)).trim();
        if (said) setText((current) => (current.trim() ? `${current.trimEnd()} ${said}` : said));
        ref.current?.focus();
      } catch (error) {
        toast.error((error as Error).message);
      } finally {
        setRecording("off");
      }
      return;
    }
    if (recording !== "off") return;
    const next = new VoiceRecorder();
    try {
      await next.start();
      recorder.current = next;
      setRecording("on");
    } catch (error) {
      next.cancel();
      toast.error(tr(chatComposerMessages)("microphone", { error: (error as Error).message }));
    }
  };

  // A file dragged anywhere over the page is taken here, not opened by the browser.
  const [dragDepth, setDragDepth] = useState(0);
  const addRef = useRef(add);
  addRef.current = add;
  useEffect(() => {
    if (!attaching) return;
    const hasFiles = (event: DragEvent) => !!event.dataTransfer && [...event.dataTransfer.types].includes("Files");
    const enter = (event: DragEvent) => {
      if (!hasFiles(event)) return;
      event.preventDefault();
      setDragDepth((n) => n + 1);
    };
    const over = (event: DragEvent) => {
      if (!hasFiles(event)) return;
      event.preventDefault();
      if (event.dataTransfer) event.dataTransfer.dropEffect = "copy";
    };
    const leave = (event: DragEvent) => {
      if (hasFiles(event)) setDragDepth((n) => Math.max(0, n - 1));
    };
    const dropped = (event: DragEvent) => {
      if (!hasFiles(event)) return;
      event.preventDefault();
      setDragDepth(0);
      void addRef.current([...(event.dataTransfer?.files ?? [])]);
    };
    window.addEventListener("dragenter", enter);
    window.addEventListener("dragover", over);
    window.addEventListener("dragleave", leave);
    window.addEventListener("drop", dropped);
    return () => {
      window.removeEventListener("dragenter", enter);
      window.removeEventListener("dragover", over);
      window.removeEventListener("dragleave", leave);
      window.removeEventListener("drop", dropped);
    };
  }, [attaching]);
  const dragging = dragDepth > 0;

  const canSend = (!!text.trim() || !!images.length || !!docs.length) && !preparing;
  return (
    <div className="shrink-0 border-t bg-background/95 px-3 pt-3 pb-[calc(var(--safe-bottom)+0.75rem)] backdrop-blur md:px-6">
      <div
        className={cn(
          "mx-auto max-w-3xl rounded-2xl border bg-card p-2 shadow-sm focus-within:ring-[3px] focus-within:ring-ring/30",
          dragging && "ring-[3px] ring-primary/40",
        )}
      >
        {toolbar ? <div className="flex items-center gap-2 px-1 pb-1">{toolbar}</div> : null}
        {dragging
          ? // A portal: the composer's backdrop blur would make `fixed` mean "inside the composer".
            createPortal(
              <div className="pointer-events-none fixed inset-0 z-50 flex items-center justify-center bg-background/70 backdrop-blur-sm">
                <div className="flex flex-col items-center gap-2 rounded-2xl border-2 border-dashed border-primary bg-card px-10 py-8 text-sm font-medium shadow-lg">
                  <Upload className="size-6 text-primary" />
                  {filesAllowed ? t("dropFiles") : t("dropImages")}
                </div>
              </div>,
              document.body,
            )
          : null}
        {images.length || preparing || docs.length ? (
          <div className="flex flex-wrap gap-2 px-1 pb-2">
            {docs.map((doc, i) => {
              return (
                <div key={`${doc.name}-${i}`} className="relative flex h-16 max-w-56 items-center gap-2 rounded-lg border bg-muted/40 px-3">
                  <DocumentIcon of={doc.name} className="size-5" />
                  <span className="min-w-0">
                    <span className="block truncate text-xs font-medium">{doc.name}</span>
                    <span className="block text-[11px] text-muted-foreground">{size(doc.size)}</span>
                  </span>
                  <button
                    type="button"
                    onClick={() => dropDoc(i)}
                    aria-label={t("removeImage", { name: doc.name })}
                    className="absolute -top-1.5 -right-1.5 flex size-5 items-center justify-center rounded-full border bg-background text-muted-foreground shadow-sm hover:text-foreground"
                  >
                    <X className="size-3" />
                  </button>
                </div>
              );
            })}
            {images.map((image, i) => (
              <div key={image.preview} className="relative">
                <img src={image.preview} alt={image.name} className="size-16 rounded-lg border object-cover" />
                <button
                  type="button"
                  onClick={() => drop(i)}
                  aria-label={t("removeImage", { name: image.name })}
                  className="absolute -top-1.5 -right-1.5 flex size-5 items-center justify-center rounded-full border bg-background text-muted-foreground shadow-sm hover:text-foreground"
                >
                  <X className="size-3" />
                </button>
              </div>
            ))}
            {Array.from({ length: preparing }, (_, i) => (
              <div key={`preparing-${i}`} className="flex size-16 items-center justify-center rounded-lg border bg-muted/40">
                <Loader2 className="size-4 animate-spin text-muted-foreground" />
              </div>
            ))}
          </div>
        ) : null}
        <div className="flex items-end gap-1">
          {attaching ? (
            <>
              <input
                ref={picker}
                type="file"
                // With documents any file may be picked: a text file is told by its bytes.
                accept={filesAllowed ? undefined : imagesAllowed ? "image/*" : undefined}
                multiple
                hidden
                onChange={(event) => {
                  void add([...(event.target.files ?? [])]);
                  event.target.value = "";
                }}
              />
              <Button size="icon" variant="ghost" className="rounded-full text-muted-foreground" onClick={() => picker.current?.click()} aria-label={filesAllowed ? t("addFiles") : t("addImages")} title={filesAllowed ? t("addFilesHint") : t("addImagesHint")}>
                <Paperclip />
              </Button>
            </>
          ) : null}
          <textarea
            ref={ref}
            rows={1}
            value={text}
            placeholder={recording === "on" ? t("listening") : (placeholder ?? t("placeholder"))}
            onChange={(event) => setText(event.target.value)}
            onPaste={
              attaching
                ? (event) => {
                    const files = [...event.clipboardData.files].filter((f) => (imagesAllowed && isImage(f)) || filesAllowed);
                    if (!files.length) return;
                    event.preventDefault();
                    void add(files);
                  }
                : undefined
            }
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey && !coarse()) {
                event.preventDefault();
                void send();
              }
            }}
            className="max-h-[200px] min-h-9 flex-1 resize-none bg-transparent px-2 py-1.5 outline-none placeholder:text-muted-foreground"
          />
          {transcribe && VoiceRecorder.supported() ? (
            <Button
              size="icon"
              variant={recording === "on" ? "destructive" : "ghost"}
              className={cn("rounded-full", recording === "on" ? "animate-pulse" : "text-muted-foreground")}
              onClick={() => void toggleRecording()}
              disabled={recording === "transcribing"}
              aria-label={recording === "on" ? t("stopDictating") : t("dictate")}
              title={recording === "on" ? t("stopAndInsert") : t("dictate")}
            >
              {recording === "transcribing" ? <Loader2 className="animate-spin" /> : recording === "on" ? <Square className="size-3.5" /> : <Mic />}
            </Button>
          ) : null}
          {busy && onStop ? (
            <Button size="icon" variant="outline" className="rounded-full" onClick={onStop} aria-label={t("stop")}>
              <Square className="size-3.5" />
            </Button>
          ) : null}
          {onTalk && !canSend && !preparing && recording === "off" ? (
            <Button size="icon" className="rounded-full" onClick={onTalk} aria-label={t("talk")} title={t("talk")}>
              <AudioLines />
            </Button>
          ) : (
            <Button size="icon" className="rounded-full" onClick={() => void send()} disabled={!canSend} aria-label={t("send")}>
              <ArrowUp />
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}

function size(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}
