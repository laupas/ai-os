import { useQuery } from "@tanstack/react-query";
import { Store } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { useT } from "@/i18n/i18n";
import { installedVersionMessages } from "@/i18n/messages/installed-version";
import { api, type InstalledVersions, type StoreKind } from "@/lib/api";
import { can, useMe } from "@/lib/use-me";
import { when } from "@/lib/utils";

const KIND = { agent: "aAgent", skill: "aSkill", connector: "aConnector", trigger: "aTrigger", workflow: "aWorkflow" } as const;

const v = (version: string) => (/^\d/.test(version) ? `v${version}` : version);

/** What was installed from the Store, by `kind:id`; empty for whoever may not see it. */
export function useInstalledVersions() {
  const { data: me } = useMe();
  const allowed = can(me, "manage_agents") || can(me, "manage_skills") || can(me, "manage_connectors") || can(me, "manage_triggers");
  return useQuery({
    queryKey: ["store", "installed"],
    queryFn: () => api<InstalledVersions>("GET", "/api/store/installed"),
    enabled: allowed,
    staleTime: 60_000,
  });
}

/** Where an agent, skill, connector or trigger came from in the Store: the source,
 * the version, the template a copy was made from, and a newer version if its
 * source offers one. For one made here that a source offers too, a dashed "also in"
 * badge; nothing for anything else. */
export function InstalledVersion({ kind, id }: { kind: StoreKind; id: string }) {
  const t = useT(installedVersionMessages);
  const { data } = useInstalledVersions();
  const row = data?.[`${kind}:${id}`];
  if (!row) return null;
  const url = row.source.replace(/^https?:\/\//, "");
  const from = row.source_name || url.replace(/\.git$/, "").split("/").slice(-1)[0];
  if (row.linked === false)
    return (
      <Badge
        variant="outline"
        title={t("notLinked", { url, kind: t(KIND[kind]), id })}
        className="max-w-full gap-1 border-dashed font-normal text-muted-foreground"
      >
        <Store className="size-3" />
        <span className="truncate">{t("alsoIn", { where: [from, row.offered ? v(row.offered) : null].filter(Boolean).join(" · ") })}</span>
      </Badge>
    );
  const title = `${t("fromStore", { url })}${row.copy_of ? t("template", { name: row.copy_of }) : ""}${t("installed", { when: row.installed_at ? when(row.installed_at) : "", by: row.installed_by })}`;
  const parts = [from, row.version ? v(row.version) : null, row.copy_of && row.copy_of !== id ? t("copyOf", { name: row.copy_of }) : null];
  return (
    <>
      <Badge variant="outline" title={title} className="max-w-full gap-1 font-normal">
        <Store className="size-3" />
        <span className="truncate">{parts.filter(Boolean).join(" · ")}</span>
      </Badge>
      {row.latest ? (
        <Badge variant="warning" title={t("newer")}>
          {t("available", { version: v(row.latest) })}
        </Badge>
      ) : null}
    </>
  );
}
