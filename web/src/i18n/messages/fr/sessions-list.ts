import type { Translation } from "@/i18n/i18n";
import type { sessionsListMessages } from "@/i18n/messages/sessions-list";

export default {
  aBrowser: "Un navigateur",
  browserOn: "{browser} sur {os}",
  signedOutCount: {
    one: "{count} navigateur déconnecté.",
    other: "{count} navigateurs déconnectés.",
  },
  proxy: "La connexion est gérée par le proxy de connexion devant ai-os ; terminez les sessions là-bas.",
  nowhere: "Connecté nulle part.",
  thisBrowser: "ce navigateur",
  details: "dernière activité {seen} · connecté {created} ({mode})",
  signOut: "Se déconnecter",
  everywhere: "Se déconnecter partout",
  allOthers: "Déconnecter tous les autres navigateurs",
} satisfies Translation<typeof sessionsListMessages>;
