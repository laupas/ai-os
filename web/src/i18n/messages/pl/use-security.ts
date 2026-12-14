import type { Translation } from "@/i18n/i18n";
import type { useSecurityMessages } from "@/i18n/messages/use-security";

export default {
  dataDir: "Klucz sekretów leży w katalogu danych, gdzie zawiera go każda kopia danych. Przenieś go do AIOS_SECRETS_KEY.",
  unreadable: {
    one: "{count} zapisany sekret nie daje się otworzyć bieżącym kluczem.",
    few: "{count} zapisane sekrety nie dają się otworzyć bieżącym kluczem.",
    many: "{count} zapisanych sekretów nie daje się otworzyć bieżącym kluczem.",
    other: "{count} zapisanego sekretu nie daje się otworzyć bieżącym kluczem.",
  },
  rotated: "Każdy sekret jest już na nowym kluczu: usuń AIOS_SECRETS_KEY_PREVIOUS i uruchom ponownie.",
} satisfies Translation<typeof useSecurityMessages>;
