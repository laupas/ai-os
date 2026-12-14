import type { Translation } from "@/i18n/i18n";
import type { listViewMessages } from "@/i18n/messages/list-view";

export default {
  nothingYet: "Rien pour l'instant.",
  items: "éléments",
  resetFilters: "Réinitialiser les filtres",
  filterPlaceholder: "Filtrer",
  filters: "Filtres",
  shownOf: "{shown} sur {total}",
  order: "Ordre",
  asListed: "Comme listé",
  nothingMatches: "Aucun résultat.",
  itemsPerPage: "Éléments par page",
  perPage: "{count} par page",
  previousPage: "Page précédente",
  nextPage: "Page suivante",
  allOf: "Tous : {label}",
  chosenOf: "{count} {label}",
  showAll: "Afficher tout : {label}",
} satisfies Translation<typeof listViewMessages>;
