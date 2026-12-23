import type { Translation } from "@/i18n/i18n";
import type { aiosToolGroupsMessages } from "@/i18n/messages/aios-tool-groups";

export default {
  searchLabel: "Cerca nelle conversazioni",
  searchHint: "Cerca nelle conversazioni precedenti dell'utente attuale.",
  askLabel: "Chiedi all'utente",
  askHint: "Fai all'utente una domanda con delle scelte e attendi la risposta.",
  sendLabel: "Invia messaggi",
  sendHint: "Scrivi a persone su un canale, o chiama un webhook. Può chiedere prima un'approvazione.",
  goalsLabel: "Obiettivi",
  goalsHint: "Seguire obiettivi attraverso più conversazioni e registrare i progressi. Crearne o concluderne uno lo conferma l'utente.",
  artifactsLabel: "Crea artefatti",
  artifactsHint: "Crea un file, una pagina o una cartella di lavoro Excel che l'utente può aprire.",
  codeLabel: "Eseguire Python",
  codeHint: "Eseguire uno script Python in una sandbox sui dati dei connettori, per somme esatte e cartelle Excel formattate. Niente rete, nessun accesso ad ai-os.",
  imagesLabel: "Creare immagini",
  imagesHint: "Disegnare immagini con il servizio di Impostazioni → Immagini, o modificare un'immagine della chat. Ogni immagine costa denaro.",
  logsLabel: "Leggi i log",
  logsHint: "Leggi il log di ai-os stesso.",
  waitLabel: "Attendere",
  waitHint: "Fare una pausa fino a 10 minuti e poi continuare, ad es. per ricontrollare un job.",
  configLabel: "Modifica la configurazione",
  configHint: "Elenca e leggi agenti, skill, trigger e simili; una modifica chiede sempre a un amministratore.",
  otherLabel: "Altro",
  someOf: "({on} di {total})",
} satisfies Translation<typeof aiosToolGroupsMessages>;
