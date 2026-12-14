import type { Translation } from "@/i18n/i18n";
import type { connectPageMessages } from "@/i18n/messages/connect-page";

export default {
  title: "Zaloguj osadzony czat",
  warning: "Kontynuuj tylko wtedy, gdy przed chwilą sam kliknąłeś „Zaloguj się” w tym czacie.",
  chat: "Czat",
  shownOn: "Wyświetlany na",
  codeLabel: "Kod wyświetlany przez czat",
  code: "Kod",
  signIn: "Zaloguj się",
  done: "Zalogowano. To okno się zamknie; wróć do czatu.",
} satisfies Translation<typeof connectPageMessages>;
