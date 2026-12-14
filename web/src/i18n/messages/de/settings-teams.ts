import type { Translation } from "@/i18n/i18n";
import type { settingsTeamsMessages } from "@/i18n/messages/settings-teams";

export default {
  intro: "Mit Teams teilen Leute: Die Erinnerungen eines Teams fliessen in die Durchgänge seiner Mitglieder ein, eine Unterhaltung kann mit einem Team geteilt werden, und Agenten und Connectors können einem Team zur Verfügung gestellt werden. Ein Team gibt keine Berechtigungen; die kommen von Gruppen. Im Konfigurations-Repository; wer in einem Team ist, wird bei jedem Benutzer gespeichert.",
  newTeam: "Neues Team",
  noun: "Teams",
  empty: "Noch keine Teams.",
  noMembers: "Keine Mitglieder",
  membersList: "Mitglieder: {names}",
  membersMore: {
    one: "{count} Mitglied: {names} und {more} weitere",
    other: "{count} Mitglieder: {names} und {more} weitere",
  },
  saved: "Gespeichert.",
  deleteTitle: "Das Team {name} löschen?",
  deleteBody: "Seine Mitglieder verlassen es, und mit ihm geteilte Unterhaltungen sind nicht mehr geteilt. Mit ihm geteilte Erinnerungen müssen zuerst verschoben oder gelöscht werden.",
  idAppliesAtOnce: "id {id} · gilt sofort",
  appliesAtOnce: "Gilt sofort.",
  namePlaceholder: "Verkauf",
  idHint: "Die id wird aus dem Namen gebildet und kann später nicht geändert werden.",
  descriptionPlaceholder: "Wer dabei ist und was sie teilen",
  members: "Mitglieder",
  searchPlaceholder: "Nach Name oder Adresse suchen",
  nobodyMatches: "Niemand passt.",
  membersHint: "Mitglieder sehen die Erinnerungen des Teams und die mit ihm geteilten Unterhaltungen und dürfen darin schreiben.",
} satisfies Translation<typeof settingsTeamsMessages>;
