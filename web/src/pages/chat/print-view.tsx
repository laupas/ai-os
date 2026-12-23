import { FileText } from "lucide-react";
import { memo, useEffect } from "react";
import { createPortal } from "react-dom";
import type { Conversation, Message } from "@/lib/api";
import { useT } from "@/i18n/i18n";
import { chatPageMessages } from "@/i18n/messages/chat-page";
import { exported, fullDate, speaker } from "./conversation-markdown";
import { Markdown } from "./markdown";

/** Printing (and "Save as PDF") is always light: dark mode is taken off for the
 * print and put back afterwards. */
function usePrintLight() {
  useEffect(() => {
    let wasDark = false;
    const before = () => {
      const root = document.documentElement;
      wasDark = root.classList.contains("dark");
      if (wasDark) root.classList.remove("dark");
    };
    const after = () => {
      if (wasDark) document.documentElement.classList.add("dark");
      wasDark = false;
    };
    window.addEventListener("beforeprint", before);
    window.addEventListener("afterprint", after);
    return () => {
      window.removeEventListener("beforeprint", before);
      window.removeEventListener("afterprint", after);
    };
  }, []);
}

/** The conversation as printed: outside the console's shell (which scrolls inside
 * itself, so only its visible part would print), shown only by the print stylesheet.
 * Tool calls and activity stay out, as in the Markdown copy. */
export const PrintView = memo(function PrintView({ conversation, messages, title }: { conversation: Conversation; messages: Message[]; title: string }) {
  const t = useT(chatPageMessages);
  usePrintLight();
  const id = encodeURIComponent(conversation.id);
  const meta = [conversation.agent, conversation.channels.join(", "), conversation.participants.join(", ")].filter(Boolean).join(" · ");
  return createPortal(
    <div className="print-view">
      <h1 className="text-xl font-semibold">{title}</h1>
      {meta ? <p className="mt-1 text-xs text-muted-foreground">{meta}</p> : null}
      <p className="text-xs text-muted-foreground">{t("printedAt", { date: fullDate(new Date().toISOString()) })}</p>
      {exported(messages).map((m) =>
        m.role === "artifact" && m.artifact ? (
          <div key={m.id} className="print-message flex items-center gap-2 text-sm">
            <FileText className="size-4 shrink-0" /> {m.artifact.title} <span className="text-xs uppercase text-muted-foreground">{m.artifact.format}</span>
          </div>
        ) : (
          <div key={m.id} className="print-message">
            <div className="print-speaker text-xs font-semibold">
              {speaker(m, conversation, t("you"))} <span className="font-normal text-muted-foreground">· {fullDate(m.created_at)}</span>
            </div>
            {m.images?.map((image) => (
              <img key={image.id} src={`/api/conversations/${id}/images/${encodeURIComponent(image.id)}`} alt="" className="print-image" />
            ))}
            {m.text ? <Markdown text={m.text} /> : null}
          </div>
        ),
      )}
    </div>,
    document.body,
  );
});
