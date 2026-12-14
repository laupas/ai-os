import type { Translation } from "@/i18n/i18n";
import type { audiencePickerMessages } from "@/i18n/messages/audience-picker";

export default {
  adminsOnly: "Tylko administratorzy",
  chosen: "Wybrane grupy lub zespoły",
  searchPlaceholder: "Szukaj grup i zespołów",
  groups: "Grupy",
  teams: "Zespoły",
  noneToChoose: "Brak grup lub zespołów do wyboru: utwórz je w Ustawienia, Grupy lub Zespoły.",
  hint: "Kto nie jest uwzględniony, w ogóle nie widzi {what}, ani na czacie, ani w wyzwalaczu. Administratorzy widzą zawsze. Brak wyboru oznacza tylko administratorów.",
} satisfies Translation<typeof audiencePickerMessages>;
