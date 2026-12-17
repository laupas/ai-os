import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Download, Link } from "lucide-react";
import { toast } from "sonner";
import { useInstalledVersions } from "@/components/installed-version";
import { Button } from "@/components/ui/button";
import { useT } from "@/i18n/i18n";
import { storeUpdateButtonMessages } from "@/i18n/messages/store-update-button";
import { api, ApiError, type StoreInstallResult, type StoreKind } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { can, useMe } from "@/lib/use-me";

type Text = keyof (typeof storeUpdateButtonMessages)["en"];

// Message keys: what an update keeps, and the kind's name.
const KEPT: Record<StoreKind, Text | null> = {
  connector: "keptConnector",
  agent: "keptAgent",
  skill: "keptSkill",
  trigger: null,
  workflow: "keptWorkflow",
};

const KIND: Record<StoreKind, Text> = { agent: "kindAgent", skill: "kindSkill", connector: "kindConnector", trigger: "kindTrigger", workflow: "kindWorkflow" };

const v = (version: string) => (/^\d/.test(version) ? `v${version}` : version);

/** Brings one item installed from the Store, a copy too, to what its source offers
 * now: Update when there is a newer version, else Reinstall. One made here that a
 * source offers too gets Link to Store instead. For administrators. */
export function StoreUpdateButton({ kind, id, onDone }: { kind: StoreKind; id: string; onDone?: () => void }) {
  const t = useT(storeUpdateButtonMessages);
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const { data: me } = useMe();
  const { data } = useInstalledVersions();
  const row = data?.[`${kind}:${id}`];
  const update = useMutation({
    mutationFn: (overwrite: boolean) =>
      api<StoreInstallResult>("POST", "/api/store/update", { kind, id, trust_code: Boolean(row?.runs_program), overwrite }),
    onSuccess: async (result) => {
      toast.success(t("isNow", { id, version: result.version ? v(result.version) : t("theTemplate") }));
      await Promise.all(["store", "connectors", "agents", "skills"].map((key) => queryClient.invalidateQueries({ queryKey: [key] })));
      onDone?.();
    },
    onError: async (e, overwrite) => {
      // Changed here where the new version changes it too: ask before dropping that.
      if (!overwrite && e instanceof ApiError && e.status === 409) {
        const body = [t("conflictBody", { id }), e.message].join(" ");
        if (await confirm({ title: t("conflictTitle", { id }), body, action: t("overwrite"), destructive: true })) update.mutate(true);
        return;
      }
      toast.error(e.message);
    },
  });
  const link = useMutation({
    mutationFn: () => api("POST", "/api/store/link", { source: row?.source, kind, id }),
    onSuccess: async () => {
      toast.success(t("linked", { id }));
      await queryClient.invalidateQueries({ queryKey: ["store"] });
    },
    onError: (e) => toast.error(e.message),
  });
  if (!row || !can(me, "administer")) return null;
  if (row.linked === false) {
    const offered = row.offered ? ` ${v(row.offered)}` : "";
    const askLink = async () => {
      const body = t("linkBody", { id, offered, kind: t(KIND[kind]), source: row.source.replace(/^https?:\/\//, "") });
      if (await confirm({ title: t("linkTitle", { id }), body, action: t("link") })) link.mutate();
    };
    return (
      <Button size="sm" variant="outline" onClick={() => void askLink()} disabled={link.isPending}>
        <Link /> {link.isPending ? t("linking") : t("linkToStore")}
      </Button>
    );
  }
  const verb = row.latest ? t("updateTo", { version: v(row.latest) }) : t("reinstall");
  const ask = async () => {
    const from = row.copy_of ? t("theTemplateNamed", { name: row.copy_of }) : t("theTemplate");
    const kept = KEPT[kind];
    const source = row.source.replace(/^https?:\/\//, "");
    const body = [
      row.merges ? t("mergeBody", { id, from, source }) : t("replaceBody", { id, from, source }),
      kept && !row.merges ? t(kept) : "",
      row.code
        ? t("codeConnector")
        : row.runs_program
          ? t("runsProgram")
          : "",
    ];
    if (await confirm({ title: row.latest ? t("updateTitle", { id }) : t("reinstallTitle", { id }), body: body.filter(Boolean).join(" "), action: verb, destructive: !row.latest }))
      update.mutate(false);
  };
  return (
    <Button size="sm" variant={row.latest ? "default" : "outline"} onClick={() => void ask()} disabled={update.isPending}>
      <Download /> {update.isPending ? t("updating") : verb}
    </Button>
  );
}
