import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/connect-page.ts. */
export const connectPageMessages = defineMessages("connect-page", {
  title: "Sign in an embedded chat",
  warning: "Only continue if you just clicked \"Sign in\" in this chat yourself.",
  chat: "Chat",
  shownOn: "Shown on",
  codeLabel: "The code the chat shows",
  code: "Code",
  signIn: "Sign in",
  done: "Signed in. This window closes; go back to the chat.",
});
