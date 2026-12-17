import type { Translation } from "@/i18n/i18n";
import type { settingsFoldersMessages } from "@/i18n/messages/settings-folders";

export default {
  title: "Foldery",
  description: "Trzy foldery, w których ai-os trzyma dane, ich rozmiar i ile miejsca zostało na ich dyskach. Otwórz folder, aby zobaczyć, co zajmuje miejsce. Tylko nazwy i rozmiary: nic tu nie otwiera ani nie zmienia pliku.",
  refresh: "Odśwież",
  rootData: "Dane",
  rootDataHint: "użytkownicy, rozmowy, wspomnienia, logowania, logi, indeksy",
  rootConfig: "Konfiguracja",
  rootConfigHint: "repozytorium konfiguracji z historią",
  rootStorages: "Przestrzenie na pliki",
  rootStoragesHint: "pliki przestrzeni i ich wersje",
  insideData: "w Danych",
  diskFree: "{free} wolne z {total} na jego dysku",
  where: "Miejsce",
  empty: "Ten folder jest pusty.",
  link: "link",
  files: {
    one: "{count} plik",
    few: "{count} pliki",
    many: "{count} plików",
    other: "{count} pliku",
  },
} satisfies Translation<typeof settingsFoldersMessages>;
