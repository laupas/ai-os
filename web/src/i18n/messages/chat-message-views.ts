import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/chat-message-views.ts. */
export const chatMessageViewsMessages = defineMessages("chat-message-views", {
  imageAlt: "Image sent with the message",
  image: "Image",
  openInNewTab: "Open in a new tab",
  download: "Download",
  working: "Working…",
  steps: {
    one: "{count} step",
    other: "{count} steps",
  },
  stop: "Stop",
  asks: "ai-os asks {context}",
});
