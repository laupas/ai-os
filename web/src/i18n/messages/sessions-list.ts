import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/sessions-list.ts. */
export const sessionsListMessages = defineMessages("sessions-list", {
  aBrowser: "A browser",
  browserOn: "{browser} on {os}",
  signedOutCount: {
    one: "{count} browser signed out.",
    other: "{count} browsers signed out.",
  },
  proxy: "Signing in is done by the login proxy in front of ai-os; end sessions there.",
  nowhere: "Not signed in anywhere.",
  thisBrowser: "this browser",
  details: "last active {seen} · signed in {created} ({mode})",
  signOut: "Sign out",
  everywhere: "Sign out everywhere",
  allOthers: "Sign out all other browsers",
});
