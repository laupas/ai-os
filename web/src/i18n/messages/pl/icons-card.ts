import type { Translation } from "@/i18n/i18n";
import type { iconsCardMessages } from "@/i18n/messages/icons-card";

export default {
  title: "Ikony",
  description: "Emoji przed wiadomościami, które ai-os pisze sam, w Slacku i Teams. Działa od razu.",
  hint: "Shortcode ze Slacka bez dwukropków, np. sparkles lub robot_face; puste zostawia domyślne, wyłączone usuwa ikonę. Po prawej to, co pokazuje Teams; czerwony ? to nazwa, której Teams nie umie pokazać (własne emoji workspace'u Slacka: przypisz je w channels.teams.emoji w aios.yaml).",
  saved: "Ikony zapisane i zatwierdzone. Działają od razu.",
  unknown: "To nie jest standardowe emoji: Teams pokaże shortcode jako tekst",
  show: "Pokaż ikonę dla: {label}",
  shortcode: "Shortcode dla: {label}",
  started: "ai-os uruchomiony",
  trigger: "Uruchomienie wyzwalacza",
  webhook: "Uruchomienie wyzwalacza przez webhook",
  workflow: "Uruchomienie workflow",
  backgroundAgent: "Agent uruchomiony przez innego agenta",
  updateAvailable: "Dostępna nowa wersja ai-os",
  storeUpdated: "Store: zaktualizowano automatycznie",
  storeFailed: "Store: aktualizacja nieudana",
  storeAvailable: "Store: nowsze wersje",
  approval: "Pytanie lub zatwierdzenie",
  working: "W toku",
  done: "Gotowe",
  voice: "Transkrypcja wiadomości głosowej",
} satisfies Translation<typeof iconsCardMessages>;
