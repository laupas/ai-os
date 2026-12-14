import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { can, useMe } from "@/lib/use-me";
import { tr } from "@/i18n/i18n";
import { useSecurityMessages } from "@/i18n/messages/use-security";

/** The secrets key in use and the secrets it opens (Settings → Security). */
export interface SecurityStatus {
  origin: "setting" | "data_dir";
  fingerprint: string;
  previous_fingerprints: string[];
  legacy_file: boolean;
  total: number;
  on_previous: number;
  unreadable: string[];
}

export interface HandedKey {
  key: string;
  fingerprint: string;
}

export function useSecurity() {
  const { data: me } = useMe();
  return useQuery({
    queryKey: ["security"],
    queryFn: () => api<SecurityStatus>("GET", "/api/security"),
    enabled: can(me, "administer"),
    refetchInterval: 60_000,
  });
}

/** What needs an administrator, in one sentence; null when nothing does. */
export function securityProblem(status: SecurityStatus | undefined): string | null {
  if (!status) return null;
  const t = tr(useSecurityMessages);
  if (status.origin === "data_dir") return t("dataDir");
  if (status.unreadable.length) return t("unreadable", { count: status.unreadable.length });
  if (status.previous_fingerprints.length && !status.on_previous) return t("rotated");
  return null;
}
