import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, Download, Loader2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { useInstalledVersions } from "@/components/installed-version";
import { Button } from "@/components/ui/button";
import { useT } from "@/i18n/i18n";
import { storeUpdateButtonMessages } from "@/i18n/messages/store-update-button";
import { api, ApiError, type StoreKind } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { can, useMe } from "@/lib/use-me";
import { cn } from "@/lib/utils";

type Installed = ReturnType<typeof useInstalledVersions>["data"];

/** The installed items of one kind whose source has a newer version. */
const pending = (data: Installed, kind: StoreKind) =>
  Object.entries(data ?? {})
    .filter(([key, row]) => key.startsWith(`${kind}:`) && row.linked !== false && row.latest)
    .map(([key, row]) => ({ id: key.slice(kind.length + 1), ...row }));

type Text = keyof (typeof storeUpdateButtonMessages)["en"];

const KINDS: Record<StoreKind, Text> = {
  agent: "kindsAgent",
  skill: "kindsSkill",
  connector: "kindsConnector",
  trigger: "kindsTrigger",
  workflow: "kindsWorkflow",
};

const KEPT: Record<StoreKind, Text | null> = {
  connector: "keptConnector",
  agent: null,
  skill: "keptSkill",
  trigger: null,
  workflow: "keptWorkflow",
};

interface Outcome {
  updated: string[];
  /** Changed here where the new version changes it too: left for its own Update button. */
  conflicts: string[];
  failed: string[];
}

/** Brings every installed item of one kind with a newer version in its source,
 * copies too, to that version, one after the other. An agent or skill changed here
 * where the new version changes it too is left out, never overwritten. For
 * administrators; nothing when no update is waiting. */
export function StoreUpdateAllButton({ kind, className, variant }: { kind: StoreKind; className?: string; variant?: "default" | "ghost" }) {
  const t = useT(storeUpdateButtonMessages);
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const { data: me } = useMe();
  const { data } = useInstalledVersions();
  const rows = pending(data, kind);
  const run = useMutation({
    mutationFn: async (): Promise<Outcome> => {
      const outcome: Outcome = { updated: [], conflicts: [], failed: [] };
      for (const row of rows) {
        try {
          await api("POST", "/api/store/update", { kind, id: row.id, trust_code: Boolean(row.runs_program), overwrite: false });
          outcome.updated.push(row.id);
        } catch (e) {
          if (e instanceof ApiError && e.status === 409) outcome.conflicts.push(row.id);
          else outcome.failed.push(`${row.id} (${e instanceof Error ? e.message : String(e)})`);
        }
      }
      return outcome;
    },
    onSuccess: async (o) => {
      if (o.updated.length) toast.success(t("allUpdated", { count: o.updated.length, ids: o.updated.join(", ") }));
      if (o.conflicts.length) toast.warning(t("allConflicts", { ids: o.conflicts.join(", ") }), { duration: 15_000 });
      if (o.failed.length) toast.error(t("allFailed", { list: o.failed.join(", ") }), { duration: 15_000 });
      await Promise.all(["store", "connectors", "agents", "skills", "triggers", "workflows"].map((key) => queryClient.invalidateQueries({ queryKey: [key] })));
    },
    onError: (e) => toast.error(e.message),
  });
  if (!rows.length || !can(me, "administer")) return null;
  const kinds = t(KINDS[kind]);
  const ask = async () => {
    const programs = rows.filter((r) => r.runs_program).map((r) => r.id);
    const kept = KEPT[kind];
    const body = [
      t("allBody", { ids: rows.map((r) => r.id).join(", ") }),
      rows.some((r) => r.merges) ? t("allMerges") : "",
      rows.some((r) => !r.merges) ? t("allReplaces") : "",
      kept ? t(kept) : "",
      programs.length ? t("allPrograms", { ids: programs.join(", ") }) : "",
    ];
    const action = t("updateAll", { kinds, count: rows.length });
    if (await confirm({ title: t("updateAllTitle", { kinds, count: rows.length }), body: body.filter(Boolean).join(" "), action }))
      run.mutate();
  };
  return (
    <Button variant={variant} className={className} onClick={() => void ask()} disabled={run.isPending}>
      {run.isPending ? <Loader2 className="animate-spin" /> : <Download />} {t("updateAll", { kinds, count: rows.length })}
    </Button>
  );
}

/** One button for all waiting updates: the kind's own button when only one kind has
 * any, else a menu with one per kind. The menu's buttons stay mounted while it is
 * closed, so a run started from it keeps its progress. */
export function StoreUpdateAllMenu() {
  const t = useT(storeUpdateButtonMessages);
  const { data: me } = useMe();
  const { data } = useInstalledVersions();
  const [open, setOpen] = useState(false);
  const kinds = (Object.keys(KINDS) as StoreKind[]).filter((k) => pending(data, k).length);
  if (!kinds.length || !can(me, "administer")) return null;
  if (kinds.length === 1) return <StoreUpdateAllButton kind={kinds[0]} />;
  const total = kinds.reduce((n, k) => n + pending(data, k).length, 0);
  return (
    <div className="relative">
      <Button aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}>
        <Download /> {t("updatesN", { count: total })} <ChevronDown className={cn("transition-transform", open && "rotate-180")} />
      </Button>
      {open ? <div className="fixed inset-0 z-40" onClick={() => setOpen(false)} /> : null}
      <div
        role="menu"
        className={cn("absolute right-0 z-50 mt-1 flex w-max min-w-full flex-col rounded-md border bg-popover p-1 text-popover-foreground shadow-lg", !open && "hidden")}
        onKeyDown={(e) => e.key === "Escape" && setOpen(false)}
      >
        {kinds.map((k) => (
          <StoreUpdateAllButton key={k} kind={k} variant="ghost" className="justify-start" />
        ))}
      </div>
    </div>
  );
}
