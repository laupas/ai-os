import type { Translation } from "@/i18n/i18n";
import type { audiencePickerMessages } from "@/i18n/messages/audience-picker";

export default {
  adminsOnly: "Administrateurs seulement",
  chosen: "Groupes ou équipes choisis",
  searchPlaceholder: "Rechercher des groupes et des équipes",
  groups: "Groupes",
  teams: "Équipes",
  noneToChoose: "Aucun groupe ni équipe à choisir : créez-les dans Paramètres, Groupes ou Équipes.",
  hint: "Qui n'est pas inclus ne voit pas du tout {what}, ni dans le chat ni dans un déclencheur. Les administrateurs le voient toujours. Rien de choisi signifie administrateurs seulement.",
} satisfies Translation<typeof audiencePickerMessages>;
