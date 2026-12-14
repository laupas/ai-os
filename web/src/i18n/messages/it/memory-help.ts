import type { Translation } from "@/i18n/i18n";
import type { memoryHelpMessages } from "@/i18n/messages/memory-help";

export default {
  preference: "{kind}: un fatto stabile sul proprietario che deve orientare ogni risposta. Per luogo, fuso orario, lingue, orari di lavoro, tono, chiusura delle mail. Oggetto: il tema (\"Fuso orario\"), testo: il fatto (\"Europe/Zurich\"). Entra per intero in ogni turno, quindi tienilo su una riga.",
  person: "{kind}: ciò che ai-os deve sapere su qualcuno. Per relazioni, compleanni, come preferisce essere contattato. Oggetto: il suo nome (\"Anna\"), testo: i fatti (\"Mia sorella, compleanno il 3 maggio, preferisce Signal.\"). Il numero di telefono o l'indirizzo mail vanno sull'utente in Impostazioni → Utenti, non qui.",
  topic: "{kind}: tutto il resto che ai-os deve ricordare per nome. Per una casa, un'auto, un piano, una regola per un agente, o un risultato che un trigger lascia al successivo. Oggetto: il nome (\"Chalet Matten\"), testo: ciò che conta (\"Riscaldamento con Homey; normale 19 °C; custode Hans.\").",
  named: "Persone e argomenti: ogni turno vede l'elenco degli oggetti; il testo completo si aggiunge quando il messaggio nomina l'oggetto come parola intera (\"Lo chalet Matten è caldo?\").",
  note: "{kind}: tutto il resto, come una voce di diario o un'idea. Mai nel prompt; si trova solo quando la chiedi (\"cosa ho annotato su …\").",
  page1: "Ciò che ai-os deve sapere senza che glielo si ripeta. L'agente memoria ne salva una quando dici \"ricorda …\"; puoi anche aggiungerle e modificarle qui.",
  page2: "Una voce per oggetto: aggiungi lì i fatti nuovi invece di creare una seconda voce. Duplicati e voci simili sono segnalati; uniscili. Prompt mostra esattamente cosa ricevono i turni di una persona.",
  page3: "Solo l'agente che risponde per primo a un turno (l'orchestratore, o quello indicato da un trigger o da un embed) legge le memorie nel suo prompt; passa a un agente di supporto ciò che gli serve.",
  owner1: "Di chi è la memoria. Le tue raggiungono solo i tuoi turni, quelle di un team quelli di ogni membro, quelle condivise quelli di tutti (fatti di casa, regole aziendali).",
  owner2: "Le memorie condivise richiedono il permesso di gestire le memorie condivise, e il salvataggio da parte di un agente di una memoria condivisa o di team attende un'approvazione.",
  subject1: "Un nome breve per ciò di cui si tratta, ad es. \"Case\", \"Anna\" o \"Chalet Matten\". Le voci con lo stesso tipo e oggetto vengono raggruppate e andrebbero unite in una.",
  subject2: "Per persone e argomenti, l'oggetto è la parola che un messaggio deve contenere perché il testo completo entri nel prompt, quindi usa il nome che dici davvero.",
} satisfies Translation<typeof memoryHelpMessages>;
