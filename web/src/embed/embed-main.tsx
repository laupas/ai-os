import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { Toaster } from "sonner";
import { applyTheme } from "@/lib/theme";
import { language, loadLanguage } from "@/i18n/i18n";
import "@/index.css";
import { EmbedApp } from "./embed-app";

// The device's light or dark mode: the account's choice is the console's, not known here.
applyTheme();

const queryClient = new QueryClient({
  defaultOptions: { queries: { refetchOnWindowFocus: true, retry: 1 } },
});

// The language's texts first, so the page does not open in English and then switch.
void loadLanguage(language()).then(() =>
  createRoot(document.getElementById("root")!).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <EmbedApp />
        <Toaster position="top-center" richColors closeButton />
      </QueryClientProvider>
    </StrictMode>,
  ),
);
