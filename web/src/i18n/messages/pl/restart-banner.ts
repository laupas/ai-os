import type { Translation } from "@/i18n/i18n";
import type { restartBannerMessages } from "@/i18n/messages/restart-banner";

export default {
  confirmTitle: "Uruchomić ponownie ai-os?",
  confirmBody: "Trwające tury zostaną zatrzymane. Strona przeładuje się, gdy ai-os wróci.",
  confirmAction: "Uruchom ponownie",
  changed: "{file} zmienił się od uruchomienia ai-os w części, która obowiązuje dopiero po ponownym uruchomieniu: kanały, web, właściciel lub dostęp do kolekcji.",
  restartNow: "Uruchom ponownie teraz",
} satisfies Translation<typeof restartBannerMessages>;
