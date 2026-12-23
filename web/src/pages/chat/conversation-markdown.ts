import type { Conversation, Message } from "@/lib/api";
import { locale } from "@/i18n/i18n";

/** A date and time as people read it, with the year: an export outlives "today". */
export function fullDate(iso: string | null | undefined): string {
  if (!iso) return "";
  return new Date(iso).toLocaleString(locale(), { dateStyle: "medium", timeStyle: "short" });
}

/** Who wrote a message, as the export names them: the person, or the agent answering. */
export function speaker(message: Message, conversation: Conversation, you: string): string {
  if (message.role === "user") return message.author || you;
  return conversation.agent || "ai-os";
}

/** The messages an export keeps: what people and agents said, and what agents made.
 * Tool calls and activity steps stay out. */
export function exported(messages: Message[]): Message[] {
  return messages.filter((m) => (m.role === "user" || m.role === "assistant" ? m.text || m.images?.length : m.role === "artifact" && m.artifact));
}

/** The conversation as one Markdown document, for the clipboard. Images and documents
 * become links into this console: the clipboard carries only text. */
export function conversationMarkdown(
  conversation: Conversation,
  messages: Message[],
  labels: { title: string; you: string; image: string },
): string {
  const origin = window.location.origin;
  const id = encodeURIComponent(conversation.id);
  const meta = [
    conversation.agent ? `${conversation.agent}` : null,
    conversation.channels.join(", ") || null,
    conversation.participants.join(", ") || null,
  ].filter(Boolean);
  const parts = [`# ${labels.title}`];
  if (meta.length) parts.push(meta.join(" · "));
  for (const m of exported(messages)) {
    if (m.role === "artifact" && m.artifact) {
      parts.push(`📎 [${m.artifact.title}](${origin}/api/artifacts/${encodeURIComponent(m.artifact.id)}) (${m.artifact.format})`);
      continue;
    }
    const block = [`### ${speaker(m, conversation, labels.you)} · ${fullDate(m.created_at)}`];
    for (const image of m.images ?? []) block.push(`![${labels.image}](${origin}/api/conversations/${id}/images/${encodeURIComponent(image.id)})`);
    if (m.text) block.push(m.text.trim());
    parts.push(block.join("\n\n"));
  }
  return `${parts.join("\n\n")}\n`;
}
