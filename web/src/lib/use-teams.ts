import { useQuery } from "@tanstack/react-query";
import { api, type TeamRow } from "@/lib/api";

/** The teams the caller may share with and make things available to: their own, or all for an administrator. */
export function useTeams() {
  return useQuery({ queryKey: ["teams"], queryFn: () => api<{ teams: TeamRow[] }>("GET", "/api/teams").then((r) => r.teams) });
}
