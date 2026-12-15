import type { Translation } from "@/i18n/i18n";
import type { settingsMailMessages } from "@/i18n/messages/settings-mail";

export default {
  held: "Courriels retenus",
  heldHint: "Courriels qu'ai-os n'a pas acceptés : d'une adresse inconnue, ou échouant à la vérification d'authenticité. Ils ne reçoivent jamais de réponse.",
  noHeld: "Aucun courriel retenu.",
  release: "Libérer",
  releaseHint: "Le confier quand même à un agent. Ajoutez d'abord l'adresse de l'expéditeur à un utilisateur.",
  released: "Libéré. Si l'expéditeur est toujours inconnu, il reste retenu.",
  deleteTitle: "Supprimer ce courriel ?",
  deleteBody: "Il ne pourra pas être récupéré.",
  unknown_sender: "expéditeur inconnu",
  not_authenticated: "non authentifié",
  malformed: "illisible",
  no_route: "aucune route",
} satisfies Translation<typeof settingsMailMessages>;
