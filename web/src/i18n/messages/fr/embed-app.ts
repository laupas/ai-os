import type { Translation } from "@/i18n/i18n";
import type { embedAppMessages } from "@/i18n/messages/embed-app";

export default {
  notice: "Vous discutez avec un assistant IA. Les réponses sont générées par une IA et peuvent être erronées.",
  typeCode: "Connectez-vous dans la fenêtre qui s'est ouverte et saisissez-y ce code :",
  openWindow: "Ouvrir la fenêtre de connexion",
  waiting: "En attente de la connexion…",
  signIn: "Se connecter",
  conversations: "Conversations",
  newConversation: "Nouvelle conversation",
  signOut: "Se déconnecter",
  ask: "Demandez à {title}.",
  noConversations: "Aucune conversation pour l'instant.",
  conversation: "Conversation",
  waitingForAdmin: "En attente qu'un administrateur autorise une étape…",
  working: "En cours",
} satisfies Translation<typeof embedAppMessages>;
