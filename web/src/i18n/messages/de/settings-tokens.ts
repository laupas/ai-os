import type { Translation } from "@/i18n/i18n";
import type { settingsTokensMessages } from "@/i18n/messages/settings-tokens";

export default {
  newTitle: "Neuer API-Token",
  newDescription: "Damit ruft ein Programm (ein Skript, n8n, ein CI-Job) die API der Konsole in deinem Namen auf. Er hat nie administer oder ein anderes Recht, das ai-os steuert, und ein Token nur zum Lesen kann nichts ändern.",
  name: "Name",
  namePlaceholder: "n8n auf dem Server",
  validity: "Gültig für",
  days: "{count} Tage",
  readOnly: "Nur lesen",
  readOnlyHint: "nur GET-Anfragen",
  create: "Token erstellen",
  shownOnceTitle: "Dein neuer Token",
  shownOnce: "Kopiere ihn jetzt: Er wird nur dieses eine Mal angezeigt, ai-os behält nur seinen Hash.",
  usage: "Als Header mitschicken:",
  copied: "Kopiert.",
  copyFailed: "Kopieren ging nicht; markiere ihn und kopiere von Hand.",
  done: "Fertig",
  mineTitle: "Deine Tokens",
  mineDescription: "Deine API-Tokens, die eingebetteten Chats, bei denen du angemeldet bist, und die Webhooks deiner Trigger.",
  allTitle: "Alle Tokens",
  allDescription: "Die Tokens aller Benutzer und der Runner, ohne die Besucher anonymer eingebetteter Chats. Wird einer widerrufen, wird ab der nächsten Anfrage abgewiesen, was ihn benutzt.",
} satisfies Translation<typeof settingsTokensMessages>;
