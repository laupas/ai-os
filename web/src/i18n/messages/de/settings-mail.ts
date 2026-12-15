import type { Translation } from "@/i18n/i18n";
import type { settingsMailMessages } from "@/i18n/messages/settings-mail";

export default {
  held: "Zurückgehaltene Mails",
  heldHint: "Mails, die ai-os nicht angenommen hat: von einer unbekannten Adresse, oder ohne bestandene Echtheitsprüfung. Sie werden nie beantwortet.",
  noHeld: "Keine zurückgehaltenen Mails.",
  release: "Freigeben",
  releaseHint: "Trotzdem einem Agenten übergeben. Die Adresse des Absenders zuerst einem Benutzer hinzufügen.",
  released: "Freigegeben. Ist der Absender weiterhin unbekannt, bleibt sie zurückgehalten.",
  deleteTitle: "Diese Mail löschen?",
  deleteBody: "Sie lässt sich nicht zurückholen.",
  unknown_sender: "unbekannter Absender",
  not_authenticated: "nicht authentifiziert",
  malformed: "unlesbar",
  no_route: "keine Route",
} satisfies Translation<typeof settingsMailMessages>;
