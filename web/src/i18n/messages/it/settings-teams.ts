import type { Translation } from "@/i18n/i18n";
import type { settingsTeamsMessages } from "@/i18n/messages/settings-teams";

export default {
  intro: "I team sono il modo in cui le persone condividono: le memorie di un team entrano nei turni dei suoi membri, una conversazione può essere condivisa con un team, e agenti e connettori possono essere resi disponibili a un team. Un team non dà permessi; quelli vengono dai gruppi. Nel repository di configurazione; chi fa parte di un team è salvato con ogni utente.",
  newTeam: "Nuovo team",
  noun: "team",
  empty: "Ancora nessun team.",
  noMembers: "Nessun membro",
  membersList: "Membri: {names}",
  membersMore: {
    one: "{count} membro: {names} e altri {more}",
    other: "{count} membri: {names} e altri {more}",
  },
  saved: "Salvato.",
  deleteTitle: "Eliminare il team {name}?",
  deleteBody: "I suoi membri lo lasciano, e le conversazioni condivise con esso non sono più condivise. Le memorie condivise con esso vanno prima spostate o eliminate.",
  idAppliesAtOnce: "id {id} · vale subito",
  appliesAtOnce: "Vale subito.",
  namePlaceholder: "Vendite",
  idHint: "L'id è ricavato dal nome e non può cambiare in seguito.",
  descriptionPlaceholder: "Chi ne fa parte e cosa condividono",
  members: "Membri",
  searchPlaceholder: "Cerca per nome o indirizzo",
  nobodyMatches: "Nessuno corrisponde.",
  membersHint: "I membri vedono le memorie del team e le conversazioni condivise con esso, e possono scriverci.",
} satisfies Translation<typeof settingsTeamsMessages>;
