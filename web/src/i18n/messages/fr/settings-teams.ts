import type { Translation } from "@/i18n/i18n";
import type { settingsTeamsMessages } from "@/i18n/messages/settings-teams";

export default {
  intro: "Les équipes permettent de partager : les mémoires d'une équipe entrent dans les tours de ses membres, une conversation peut être partagée avec une équipe, et des agents et connecteurs peuvent être mis à sa disposition. Une équipe ne donne aucune autorisation ; celles-ci viennent des groupes. Dans le dépôt de configuration ; l'appartenance à une équipe est enregistrée avec chaque utilisateur.",
  newTeam: "Nouvelle équipe",
  noun: "équipes",
  empty: "Aucune équipe pour l'instant.",
  noMembers: "Aucun membre",
  membersList: "Membres : {names}",
  membersMore: {
    one: "{count} membre : {names} et {more} autres",
    other: "{count} membres : {names} et {more} autres",
  },
  saved: "Enregistré.",
  deleteTitle: "Supprimer l'équipe {name} ?",
  deleteBody: "Ses membres la quittent, et les conversations partagées avec elle ne sont plus partagées. Les mémoires partagées avec elle doivent d'abord être déplacées ou supprimées.",
  idAppliesAtOnce: "id {id} · s'applique immédiatement",
  appliesAtOnce: "S'applique immédiatement.",
  namePlaceholder: "Ventes",
  idHint: "L'id est formé à partir du nom et ne peut plus changer ensuite.",
  descriptionPlaceholder: "Qui en fait partie, et ce qu'ils partagent",
  members: "Membres",
  searchPlaceholder: "Rechercher par nom ou adresse",
  nobodyMatches: "Personne ne correspond.",
  membersHint: "Les membres voient les mémoires de l'équipe et les conversations partagées avec elle, et peuvent y écrire.",
} satisfies Translation<typeof settingsTeamsMessages>;
