import type { Translation } from "@/i18n/i18n";
import type { memoryHelpMessages } from "@/i18n/messages/memory-help";

export default {
  preference: "{kind}: stały fakt o właścicielu, który ma kształtować każdą odpowiedź. Na miejsce, strefę czasową, języki, godziny pracy, ton, zakończenie maili. Nazwa: zagadnienie (\"Strefa czasowa\"), tekst: fakt (\"Europe/Zurich\"). Trafia w całości do każdej tury, więc zmieść go w jednej linii.",
  person: "{kind}: co ai-os ma wiedzieć o kimś. Na relacje, urodziny, preferowany sposób kontaktu. Nazwa: imię (\"Anna\"), tekst: fakty (\"Moja siostra, urodziny 3 maja, woli Signal.\"). Numer telefonu czy adres mailowy należą do użytkownika w Ustawienia → Użytkownicy, nie tutaj.",
  topic: "{kind}: wszystko inne, co ai-os ma pamiętać z nazwy. Na dom, samochód, plan, regułę dla agenta albo wynik, który jeden wyzwalacz zostawia następnemu. Nazwa: jak to nazywasz (\"Chalet Matten\"), tekst: to, co ważne (\"Ogrzewanie przez Homey; normalnie 19 °C; dozorca Hans.\").",
  named: "Osoby i tematy: każda tura widzi listę nazw; pełny tekst dochodzi, gdy wiadomość wymienia nazwę jako całe słowo (\"Czy w Chalet Matten jest ciepło?\").",
  note: "{kind}: cała reszta, np. wpis w dzienniku albo pomysł. Nigdy w prompcie; znajdowana tylko, gdy o nią zapytasz (\"co zanotowałem o …\").",
  page1: "Co ai-os ma wiedzieć, bez powtarzania mu tego. Agent pamięci zapisuje wspomnienie, gdy powiesz \"zapamiętaj …\"; możesz je też dodawać i edytować tutaj.",
  page2: "Jeden wpis na nazwę: dopisuj do niego nowe fakty zamiast tworzyć drugi wpis. Duplikaty i podobne wpisy są oznaczone; scal je. Prompt pokazuje dokładnie, co dostają tury danej osoby.",
  page3: "Tylko agent, który pierwszy odpowiada w turze (orkiestrator albo ten wskazany przez wyzwalacz lub osadzenie), czyta wspomnienia w swoim prompcie; przekazuje dalej to, czego potrzebuje agent pomocniczy.",
  owner1: "Czyje to wspomnienie. Twoje trafiają tylko do Twoich tur, zespołu do tur każdego członka, wspólne do tur wszystkich (fakty o domu, zasady firmy).",
  owner2: "Wspólne wspomnienia wymagają uprawnienia do zarządzania wspólnymi wspomnieniami, a zapis wspólnego lub zespołowego wspomnienia przez agenta czeka na zatwierdzenie.",
  subject1: "Krótka nazwa tego, czego dotyczy, np. \"Mieszkania\", \"Anna\" albo \"Chalet Matten\". Wpisy o tym samym rodzaju i nazwie są grupowane i powinny zostać scalone w jeden.",
  subject2: "Dla osób i tematów nazwa to słowo, które wiadomość musi zawierać, aby pełny tekst trafił do promptu, więc używaj nazwy, którą naprawdę wypowiadasz.",
} satisfies Translation<typeof memoryHelpMessages>;
