import type { Translation } from "@/i18n/i18n";
import type { memoryHelpMessages } from "@/i18n/messages/memory-help";

export default {
  preference: "{kind} : un fait stable sur le propriétaire qui doit orienter chaque réponse. Pour le lieu, le fuseau horaire, les langues, les heures de travail, le ton, la formule de fin des mails. Sujet : le domaine (\"Fuseau horaire\"), texte : le fait (\"Europe/Zurich\"). Va en entier dans chaque tour, gardez-le donc sur une ligne.",
  person: "{kind} : ce qu'ai-os doit savoir sur quelqu'un. Pour les relations, les anniversaires, la façon dont la personne veut être contactée. Sujet : son nom (\"Anna\"), texte : les faits (\"Ma sœur, anniversaire le 3 mai, préfère Signal.\"). Son numéro de téléphone ou son adresse mail vont sur l'utilisateur sous Paramètres → Utilisateurs, pas ici.",
  topic: "{kind} : tout le reste dont ai-os doit se souvenir par son nom. Pour une maison, une voiture, un projet, une règle pour un agent, ou un résultat qu'un déclencheur laisse au suivant. Sujet : le nom (\"Chalet Matten\"), texte : ce qui compte (\"Chauffage par Homey ; normal 19 °C ; concierge Hans.\").",
  named: "Personnes et thèmes : chaque tour voit la liste des sujets ; le texte complet s'ajoute quand le message nomme le sujet comme mot entier (\"Le chalet Matten est-il chaud ?\").",
  note: "{kind} : tout le reste, comme une entrée de journal ou une idée. Jamais dans le prompt ; trouvée seulement quand vous la demandez (\"qu'ai-je noté sur …\").",
  page1: "Ce qu'ai-os doit savoir sans qu'on le lui redise. L'agent mémoire en enregistre une quand vous dites \"souviens-toi …\" ; vous pouvez aussi les ajouter et les modifier ici.",
  page2: "Une entrée par sujet : ajoutez-y les nouveaux faits plutôt qu'une deuxième entrée. Les doublons et les entrées semblables sont marqués ; fusionnez-les. Prompt montre exactement ce que reçoivent les tours d'une personne.",
  page3: "Seul l'agent qui répond en premier à un tour (l'orchestrateur, ou celui qu'un déclencheur ou une intégration désigne) lit les mémoires dans son prompt ; il transmet ce dont un agent auxiliaire a besoin.",
  owner1: "À qui appartient la mémoire. Les vôtres n'atteignent que vos tours, celles d'une équipe ceux de chaque membre, les partagées ceux de tout le monde (faits du foyer, règles de l'entreprise).",
  owner2: "Les mémoires partagées demandent l'autorisation de gérer les mémoires partagées, et l'enregistrement par un agent d'une mémoire partagée ou d'équipe attend une approbation.",
  subject1: "Un nom court pour ce dont il s'agit, p. ex. \"Logements\", \"Anna\" ou \"Chalet Matten\". Les entrées de même type et de même sujet sont regroupées, et devraient être fusionnées en une seule.",
  subject2: "Pour les personnes et les thèmes, le sujet est le mot qu'un message doit contenir pour que le texte complet entre dans le prompt ; utilisez donc le nom que vous dites vraiment.",
} satisfies Translation<typeof memoryHelpMessages>;
