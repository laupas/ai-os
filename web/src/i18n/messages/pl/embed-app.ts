import type { Translation } from "@/i18n/i18n";
import type { embedAppMessages } from "@/i18n/messages/embed-app";

export default {
  notice: "Rozmawiasz z asystentem AI. Odpowiedzi są generowane przez AI i mogą być błędne.",
  typeCode: "Zaloguj się w oknie, które się otworzyło, i wpisz tam ten kod:",
  openWindow: "Otwórz okno logowania",
  waiting: "Czekam na zalogowanie…",
  signIn: "Zaloguj się",
  conversations: "Rozmowy",
  newConversation: "Nowa rozmowa",
  signOut: "Wyloguj się",
  ask: "Zapytaj: {title}.",
  noConversations: "Nie ma jeszcze rozmów.",
  conversation: "Rozmowa",
  waitingForAdmin: "Czekam, aż administrator zezwoli na krok…",
  working: "Pracuje",
} satisfies Translation<typeof embedAppMessages>;
