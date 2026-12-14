import type { Translation } from "@/i18n/i18n";
import type { settingsFilesMessages } from "@/i18n/messages/settings-files";

export default {
  savedCommitted: "Zapisano i zatwierdzono w repozytorium. Uruchom ponownie ai-os, aby zastosować.",
  title: "Pliki",
  description: "Foldery, do których mogą sięgać narzędzia plikowe agentów (Read, Grep, Glob, Edit, Write); nic poza nimi. Folder, który sięgałby do danych ai-os, jego kodu lub systemu, jest odrzucany. W Dockerze folder musi być zamontowany w kontenerze, aby tam był. Działa od razu.",
  readWrite: "Odczyt i zapis",
  readWriteHint: "Agenci mogą tu czytać i zmieniać pliki.",
  readOnly: "Tylko odczyt",
  readOnlyHint: "Agenci mogą tu czytać pliki, ale nie zmieniać ich.",
  mounted: "Zamontowane w kontenerze",
  read: "odczyt",
  write: "zapis",
  noMounts: "Żaden inny folder nie jest zamontowany w kontenerze; dodaj go w volumes w docker-compose.yml, aby go udostępnić.",
  neverReachable: "Nigdy niedostępne: {paths}.",
  none: "brak",
  notThere: "nie istnieje",
  removePath: "Usuń {path}",
} satisfies Translation<typeof settingsFilesMessages>;
