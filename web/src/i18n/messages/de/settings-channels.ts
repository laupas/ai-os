import type { Translation } from "@/i18n/i18n";
import type { settingsChannelsMessages } from "@/i18n/messages/settings-channels";

export default {
  intro: "Wo man mit ai-os sprechen kann und wohin Agenten Nachrichten senden können. Tokens und Nummern werden als Variablen gespeichert (eine geheime verschlüsselt); ein Wert in der Umgebung (.env) wird verwendet, wenn hier keiner gesetzt ist. Änderungen gelten nach einem Neustart. Wer wo eine Nachricht bekommt, ist das Kanalkonto jedes Benutzers, unter {users}.",
  usersLink: "Benutzer",
  saved: "{title} gespeichert. Starte ai-os neu, damit es gilt.",
  chat: "Chat",
  sends: "sendet",
  posts: "postet",
  running: "läuft",
  onAfterRestart: "an nach einem Neustart",
  offAfterRestart: "aus nach einem Neustart",
  switchLabel: "{title} an",
  tryValues: "Die Werte ausprobieren, eingegeben oder gespeichert, ohne etwas zu senden",
  test: "Testen",
  works: "Funktioniert: {detail}",
  doesNotWork: "Funktioniert nicht: {detail}",
  notSavedYet: ". Noch nicht gespeichert.",
  howToSetUp: "So richtest du {title} ein",
  commonProblems: "Häufige Probleme",
} satisfies Translation<typeof settingsChannelsMessages>;
