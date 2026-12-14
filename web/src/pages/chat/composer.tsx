import { ArrowUp, Loader2, Mic, Paperclip, Square, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { tr, useT } from "@/i18n/i18n";
import { chatComposerMessages } from "@/i18n/messages/chat-composer";
import { cn } from "@/lib/utils";
import { isImage, MAX_IMAGES, type PendingImage, prepareImage } from "./image-files";
import { VoiceRecorder } from "./voice-recorder";

const coarse = () => window.matchMedia("(pointer: coarse)").matches;

/** Grows with its text. Enter sends on a keyboard; on a touch screen Enter is a new line
 * and the button sends, since a phone keyboard has no Shift+Enter.
 *
 * With `images`, a picture can be pasted, dropped or picked and goes with the text
 * (scaled down first). With `transcribe`, the microphone dictates: what was said is
 * put into the box, to be checked before it is sent. */
export function Composer({
  onSend,
  onStop,
  busy,
  autoFocus,
  placeholder,
  toolbar,
  images: imagesAllowed = false,
  transcribe,
}: {
  /** Resolves to false when the message did not go: the box gets it back. */
  onSend: (text: string, images: string[]) => void | boolean | Promise<void | boolean>;
  onStop?: () => void;
  busy?: boolean;
  autoFocus?: boolean;
  placeholder?: string;
  /** Shown inside the box above the text, e.g. who the message goes to. */
  toolbar?: React.ReactNode;
  images?: boolean;
  transcribe?: (audio: Blob) => Promise<string>;
}) {
  const t = useT(chatComposerMessages);
  const [text, setText] = useState("");
  const [images, setImages] = useState<PendingImage[]>([]);
  const [preparing, setPreparing] = useState(0);
  const [dragging, setDragging] = useState(false);
  const [recording, setRecording] = useState<"off" | "on" | "transcribing">("off");
  const ref = useRef<HTMLTextAreaElement>(null);
  const picker = useRef<HTMLInputElement>(null);
  const recorder = useRef<VoiceRecorder | null>(null);
  const kept = useRef(images);
  kept.current = images;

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
    const wanted = files.filter(isImage);
    if (!wanted.length) return;
    const room = MAX_IMAGES - kept.current.length - preparing;
    if (wanted.length > room) toast.error(tr(chatComposerMessages)("tooManyImages", { count: MAX_IMAGES }));
    const taken = wanted.slice(0, Math.max(0, room));
    setPreparing((n) => n + taken.length);
    for (const file of taken) {
      try {
        const image = await prepareImage(file);
        setImages((current) => [...current, image]);
      } catch (error) {
        toast.error(`${file.name || tr(chatComposerMessages)("image")}: ${(error as Error).message}`);
      } finally {
        setPreparing((n) => n - 1);
      }
    }
  };
  const drop = (index: number) =>
    setImages((current) => {
      URL.revokeObjectURL(current[index].preview);
      return current.filter((_, i) => i !== index);
    });

  const send = async () => {
    const value = text.trim();
    if ((!value && !images.length) || preparing) return;
    const sent = images;
    const data = sent.map((i) => i.data);
    setText("");
    setImages([]);
    if ((await onSend(value, data)) === false) {
      // Not sent: put it back, unless something new was typed or added meanwhile.
      setText((current) => current || value);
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

  const canSend = (!!text.trim() || !!images.length) && !preparing;
  return (
    <div className="shrink-0 border-t bg-background/95 px-3 pt-3 pb-[calc(var(--safe-bottom)+0.75rem)] backdrop-blur md:px-6">
      <div
        className={cn(
          "mx-auto max-w-3xl rounded-2xl border bg-card p-2 shadow-sm focus-within:ring-[3px] focus-within:ring-ring/30",
          dragging && "ring-[3px] ring-primary/40",
        )}
        onDragOver={
          imagesAllowed
            ? (event) => {
                if (![...event.dataTransfer.items].some((i) => i.kind === "file")) return;
                event.preventDefault();
                setDragging(true);
              }
            : undefined
        }
        onDragLeave={() => setDragging(false)}
        onDrop={
          imagesAllowed
            ? (event) => {
                event.preventDefault();
                setDragging(false);
                void add([...event.dataTransfer.files]);
              }
            : undefined
        }
      >
        {toolbar ? <div className="flex items-center gap-2 px-1 pb-1">{toolbar}</div> : null}
        {images.length || preparing ? (
          <div className="flex flex-wrap gap-2 px-1 pb-2">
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
          {imagesAllowed ? (
            <>
              <input
                ref={picker}
                type="file"
                accept="image/*"
                multiple
                hidden
                onChange={(event) => {
                  void add([...(event.target.files ?? [])]);
                  event.target.value = "";
                }}
              />
              <Button size="icon" variant="ghost" className="rounded-full text-muted-foreground" onClick={() => picker.current?.click()} aria-label={t("addImages")} title={t("addImagesHint")}>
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
              imagesAllowed
                ? (event) => {
                    const files = [...event.clipboardData.files].filter(isImage);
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
          <Button size="icon" className="rounded-full" onClick={() => void send()} disabled={!canSend} aria-label={t("send")}>
            <ArrowUp />
          </Button>
        </div>
      </div>
    </div>
  );
}
