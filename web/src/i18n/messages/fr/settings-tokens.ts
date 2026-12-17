import type { Translation } from "@/i18n/i18n";
import type { settingsTokensMessages } from "@/i18n/messages/settings-tokens";

export default {
  newTitle: "Nouveau jeton API",
  newDescription: "Un programme (un script, n8n, une tâche CI) appelle l'API de la console en votre nom avec ce jeton. Il n'a jamais administer ni aucun autre droit qui contrôle ai-os, et un jeton en lecture seule ne peut rien modifier.",
  name: "Nom",
  namePlaceholder: "n8n sur le serveur",
  validity: "Valable",
  days: "{count} jours",
  readOnly: "Lecture seule",
  readOnlyHint: "seulement des requêtes GET",
  create: "Créer le jeton",
  shownOnceTitle: "Votre nouveau jeton",
  shownOnce: "Copiez-le maintenant : il n'est affiché qu'une seule fois, et ai-os n'en garde que le hachage.",
  usage: "Envoyez-le comme en-tête :",
  copied: "Copié.",
  copyFailed: "Copie impossible ; sélectionnez-le et copiez-le à la main.",
  done: "Terminé",
  mineTitle: "Vos jetons",
  mineDescription: "Vos jetons API, les chats intégrés où vous êtes connecté et les webhooks de vos déclencheurs.",
  allTitle: "Tous les jetons",
  allDescription: "Les jetons de tous les utilisateurs et des runners, sans les visiteurs des chats intégrés anonymes. Un jeton révoqué est refusé dès la requête suivante.",
} satisfies Translation<typeof settingsTokensMessages>;
