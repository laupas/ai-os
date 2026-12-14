import type { Translation } from "@/i18n/i18n";
import type { settingsShellMessages } from "@/i18n/messages/settings-shell";

export default {
  title: "Powłoka",
  description: "Terminal w kontenerze ai-os, dla administratorów. Każda sesja trafia do dziennika audytu; sesja bez naciśnięcia klawisza przez 30 minut (shell.idle_minutes) jest zamykana.",
  warning: "Powłoka działa jako ten sam użytkownik co ai-os: może czytać katalog danych i każdy sekret ai-os. Włączaj ją tylko na czas potrzeby.",
  switchedOn: "Powłoka włączona.",
  switchedOff: "Powłoka wyłączona. Otwarte sesje trwają do zakończenia.",
  terminal: "Terminal",
  connect: "Połącz",
  disconnect: "Rozłącz",
  status_idle: "Brak połączenia.",
  status_connecting: "Łączenie…",
  status_open: "Połączono.",
  status_closed: "Sesja zakończona.",
  ended: "Sesja zakończona.",
  failed: "Nie udało się połączyć.",
} satisfies Translation<typeof settingsShellMessages>;
