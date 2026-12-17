import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/settings-tokens.ts. */
export const settingsTokensMessages = defineMessages("settings-tokens", {
  newTitle: "New API token",
  newDescription: "A program (a script, n8n, a CI job) calls the console's API as you with it. It never has administer or any other right that controls ai-os, and a read-only one cannot change anything.",
  name: "Name",
  namePlaceholder: "n8n on the server",
  validity: "Valid for",
  days: "{count} days",
  readOnly: "Read only",
  readOnlyHint: "only GET requests",
  create: "Create token",
  shownOnceTitle: "Your new token",
  shownOnce: "Copy it now: it is shown only this once, and ai-os keeps only its hash.",
  usage: "Send it as a header:",
  copied: "Copied.",
  copyFailed: "Could not copy; select it and copy by hand.",
  done: "Done",
  mineTitle: "Your tokens",
  mineDescription: "Your API tokens, the embedded chats you signed in and your triggers' webhooks.",
  allTitle: "All tokens",
  allDescription: "Every user's tokens and the runners', without the visitors of anonymous embedded chats. Revoking one refuses whatever uses it from the next request on.",
});
