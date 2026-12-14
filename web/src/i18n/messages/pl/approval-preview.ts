import type { Translation } from "@/i18n/i18n";
import type { approvalPreviewMessages } from "@/i18n/messages/approval-preview";

export default {
  showAll: "Pokaż wszystko",
  showLess: "Pokaż mniej",
  fullScreen: "Pełny ekran",
  source: "Źródło",
  rendered: "Podgląd",
  htmlOffline: "Wyświetlane offline: żadne skrypty nie działają i nic nie jest ładowane z zewnątrz.",
  image: "Obraz do zatwierdzenia",
  noImage: "Tego obrazu nie można wyświetlić.",
} satisfies Translation<typeof approvalPreviewMessages>;
