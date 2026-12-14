import type { Translation } from "@/i18n/i18n";
import type { settingsTeamsMessages } from "@/i18n/messages/settings-teams";

export default {
  intro: "Zespoły to sposób, w jaki ludzie się dzielą: wspomnienia zespołu trafiają do tur jego członków, rozmowę można udostępnić zespołowi, a agentów i konektory można mu udostępnić. Zespół nie daje uprawnień; te pochodzą z grup. W repozytorium konfiguracji; przynależność do zespołu jest zapisywana przy każdym użytkowniku.",
  newTeam: "Nowy zespół",
  noun: "zespoły",
  empty: "Nie ma jeszcze zespołów.",
  noMembers: "Brak członków",
  membersList: "Członkowie: {names}",
  membersMore: {
    one: "{count} członek: {names} i {more} więcej",
    few: "{count} członków: {names} i {more} więcej",
    many: "{count} członków: {names} i {more} więcej",
    other: "{count} członka: {names} i {more} więcej",
  },
  saved: "Zapisano.",
  deleteTitle: "Usunąć zespół {name}?",
  deleteBody: "Jego członkowie go opuszczają, a rozmowy z nim udostępnione przestają być udostępnione. Wspomnienia z nim udostępnione trzeba najpierw przenieść lub usunąć.",
  idAppliesAtOnce: "id {id} · obowiązuje od razu",
  appliesAtOnce: "Obowiązuje od razu.",
  namePlaceholder: "Sprzedaż",
  idHint: "Id powstaje z nazwy i nie można go później zmienić.",
  descriptionPlaceholder: "Kto do niego należy i co udostępniają",
  members: "Członkowie",
  searchPlaceholder: "Szukaj po nazwie lub adresie",
  nobodyMatches: "Nikt nie pasuje.",
  membersHint: "Członkowie widzą wspomnienia zespołu i rozmowy z nim udostępnione, i mogą w nich pisać.",
} satisfies Translation<typeof settingsTeamsMessages>;
