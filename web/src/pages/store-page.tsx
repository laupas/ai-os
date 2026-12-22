import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Bot, CalendarClock, Code2, Copy, Download, ExternalLink, GitBranch, Plug, Plus, RefreshCw, Sparkles, Trash2, Workflow, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { CollapsibleCard } from "@/components/collapsible-card";
import { ListView } from "@/components/list-view";
import { StoreUpdateAllButton } from "@/components/store-update-all-button";
import { StoreUpdatesCard } from "@/components/store-updates-card";
import { ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CheckRow } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Hint, Input, Label } from "@/components/ui/input";
import { VariableFieldInput } from "@/components/variable-field-input";
import {
  api,
  type StoreInstallRequest,
  type StoreInstallResult,
  type StoreItem,
  type StoreKind,
  type StoreRequirement,
  type StoreSource,
  type StoreState,
  type StoreUninstallResult,
} from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { when } from "@/lib/utils";
import { tr, useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { storePageMessages } from "@/i18n/messages/store-page";

// `plural` stays English: it is the kinds facet's value, kept in the page address.
const KINDS: Record<StoreKind, { label: "kindAgent" | "kindConnector" | "kindSkill" | "kindTrigger" | "kindWorkflow"; plural: string; icon: LucideIcon }> = {
  agent: { label: "kindAgent", plural: "Agents", icon: Bot },
  connector: { label: "kindConnector", plural: "Connectors", icon: Plug },
  skill: { label: "kindSkill", plural: "Skills", icon: Sparkles },
  trigger: { label: "kindTrigger", plural: "Triggers", icon: CalendarClock },
  workflow: { label: "kindWorkflow", plural: "Workflows", icon: Workflow },
};
const PLURAL_LABEL: Record<string, "pluralAgent" | "pluralConnector" | "pluralSkill" | "pluralTrigger" | "pluralWorkflow"> = {
  Agents: "pluralAgent",
  Connectors: "pluralConnector",
  Skills: "pluralSkill",
  Triggers: "pluralTrigger",
  Workflows: "pluralWorkflow",
};
const STATE_LABEL: Record<string, "stateUpdates" | "stateInstalled" | "stateNotInstalled"> = {
  "Updates available": "stateUpdates",
  Installed: "stateInstalled",
  "Not installed": "stateNotInstalled",
};

// These run at render, so the language is the current one.
const kindName = (kind: StoreKind) => tr(storePageMessages)(KINDS[kind].label);
const ref = (r: { kind: StoreKind; id: string }) => tr(storePageMessages)("ref", { kind: kindName(r.kind), id: r.id });
/** `kind:id` from an install result, as words. */
const named = (key: string) => {
  const [kind, ...rest] = key.split(":");
  return kind in KINDS && rest.length ? ref({ kind: kind as StoreKind, id: rest.join(":") }) : key.replace(":", " ");
};
const QUERIES = ["store", "agents", "connectors", "skills", "triggers", "workflows", "variables"];

const v = (version: string) => (/^\d/.test(version) ? `v${version}` : version);

/** What the main button does: install, add a trigger, update to a newer version, or reinstall. */
const verbOf = (item: StoreItem): "Update" | "Reinstall" | "Add" | "Install" =>
  item.update_available ? "Update" : item.installed ? "Reinstall" : item.kind === "trigger" ? "Add" : "Install";

/** A copy's name for one of the item's variables, as `ConnectorVariableNames.scoped` makes it. */
const scoped = (name: string, variable: string) => `${name.replace(/[^A-Za-z0-9]/g, "_").toUpperCase()}_${variable}`;
const NAME = /^[a-z][a-z0-9_-]{0,40}$/;

const sourceName = (sources: StoreSource[], url: string) => {
  const s = sources.find((x) => x.url === url);
  return s?.name || url.replace(/^https?:\/\//, "");
};

export function StorePage() {
  const t = useT(storePageMessages);
  const common = useT(commonMessages);
  const queryClient = useQueryClient();
  const { data, isLoading, error } = useQuery({
    queryKey: ["store"],
    queryFn: () => api<StoreState>("GET", "/api/store"),
  });
  const [installing, setInstalling] = useState<StoreItem | null>(null);
  // Installing a connector again, under a name of its own.
  const [copying, setCopying] = useState(false);
  const open = (item: StoreItem, copy: boolean) => {
    setCopying(copy);
    setInstalling(item);
  };
  const refresh = useMutation({
    mutationFn: () => api<StoreState>("POST", "/api/store/refresh"),
    onSuccess: (state) => {
      queryClient.setQueryData(["store"], state);
      void queryClient.invalidateQueries({ queryKey: ["store", "installed"] });
      const failed = state.sources.filter((s) => s.error).length;
      if (failed) toast.error(t("sourcesFailed", { count: failed }));
      else toast.success(t("sourcesFetched"));
    },
    onError: (e) => toast.error(e.message),
  });
  const sources = data?.sources ?? [];
  return (
    <Page>
      <PageHeader
        title={t("title")}
        description={t("description")}
        actions={
          <>
            {(Object.keys(KINDS) as StoreKind[]).map((kind) => (
              <StoreUpdateAllButton key={kind} kind={kind} />
            ))}
            <Button variant="outline" onClick={() => refresh.mutate()} disabled={refresh.isPending}>
              <RefreshCw className={refresh.isPending ? "animate-spin" : undefined} /> {common("refresh")}
            </Button>
          </>
        }
      />
      {isLoading ? <Loading /> : null}
      {error ? <ErrorBox error={error} /> : null}
      {data ? (
        <>
          <SourcesCard sources={sources} />
          <StoreUpdatesCard />
          <ListView
            items={data.items}
            keyOf={(i) => `${i.source} ${i.kind} ${i.id}`}
            text={(i) => `${i.title} ${i.id} ${i.description} ${i.category ?? ""} ${i.tags.join(" ")} ${i.author ?? ""}`}
            facets={[
              {
                label: t("facetKinds"),
                value: (i) => KINDS[i.kind].plural,
                options: ["Agents", "Connectors", "Skills", "Triggers"],
                optionLabel: (v) => (PLURAL_LABEL[v] ? t(PLURAL_LABEL[v]) : v),
              },
              { label: t("facetCategories"), value: (i) => i.category },
              { label: t("facetSources"), value: (i) => sourceName(sources, i.source) },
              {
                label: t("facetStates"),
                value: (i) => (i.update_available ? "Updates available" : i.installed ? "Installed" : "Not installed"),
                options: ["Updates available", "Installed", "Not installed"],
                optionLabel: (v) => (STATE_LABEL[v] ? t(STATE_LABEL[v]) : v),
              },
            ]}
            empty={t("empty")}
            className="md:grid-cols-2"
          >
            {(item) => <ItemCard item={item} sources={sources} onInstall={() => open(item, false)} onCopy={() => open(item, true)} />}
          </ListView>
        </>
      ) : null}
      <Dialog open={installing !== null} onOpenChange={(open) => !open && setInstalling(null)}>
        <DialogContent className="max-h-[90dvh] max-w-lg overflow-y-auto">
          {installing ? <InstallForm
              key={`${installing.source} ${installing.kind} ${installing.id} ${copying}`}
              item={installing}
              copy={copying}
              sources={sources}
              onDone={() => setInstalling(null)}
            /> : null}
        </DialogContent>
      </Dialog>
    </Page>
  );
}

function SourcesCard({ sources }: { sources: StoreSource[] }) {
  const t = useT(storePageMessages);
  const common = useT(commonMessages);
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const [adding, setAdding] = useState(false);
  const [url, setUrl] = useState("");
  const [branch, setBranch] = useState("");
  const add = useMutation({
    mutationFn: () => api<StoreState>("POST", "/api/store/sources", { url: url.trim(), branch: branch.trim() || null }),
    onSuccess: (state) => {
      queryClient.setQueryData(["store"], state);
      const added = state.sources.find((s) => s.url === url.trim());
      if (added?.error) toast.error(t("addedButFailed", { error: added.error }));
      else toast.success(t("sourceAdded"));
      setUrl("");
      setBranch("");
      setAdding(false);
    },
    onError: (e) => toast.error(e.message),
  });
  const remove = useMutation({
    mutationFn: (s: StoreSource) => api<StoreState>("DELETE", "/api/store/sources", { url: s.url }),
    onSuccess: (state) => {
      queryClient.setQueryData(["store"], state);
      toast.success(t("sourceRemoved"));
    },
    onError: (e) => toast.error(e.message),
  });
  const failed = sources.filter((s) => s.error).length;
  return (
    <CollapsibleCard
      storageKey="store-sources"
      defaultOpen={sources.length === 0}
      forceOpen={adding}
      title={t("sources")}
      summary={
        <>
          <Badge variant="secondary">{t("nSources", { count: sources.length })}</Badge>
          {failed ? <Badge variant="destructive">{t("nFetchFailed", { count: failed })}</Badge> : null}
        </>
      }
      actions={
        !adding ? (
          <Button size="sm" variant="outline" onClick={() => setAdding(true)}>
            <Plus /> {t("addSource")}
          </Button>
        ) : null
      }
    >
      {sources.length === 0 ? <p className="text-sm text-muted-foreground">{t("noSources")}</p> : null}
      <div className="divide-y">
        {sources.map((s) => (
          <div key={s.url} className="flex items-start gap-3 py-2 first:pt-0 last:pb-0">
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium">{s.name || t("notFetchedYet")}</span>
                {s.branch ? (
                  <Badge variant="outline" className="gap-1">
                    <GitBranch /> {s.branch}
                  </Badge>
                ) : null}
                {s.builtin ? (
                  <Badge variant="secondary">{t("builtIn")}</Badge>
                ) : s.error ? (
                  <Badge variant="destructive">{t("fetchFailed")}</Badge>
                ) : s.fetched_at ? (
                  <Badge variant="secondary">{t("fetched", { when: when(s.fetched_at) })}</Badge>
                ) : null}
              </div>
              <div className="truncate font-mono text-xs text-muted-foreground">{s.url}</div>
              {s.description ? <p className="mt-0.5 text-sm text-muted-foreground">{s.description}</p> : null}
              {s.error ? <p className="mt-1 text-xs break-words text-destructive">{s.error}</p> : null}
            </div>
            {s.builtin ? null : (
            <Button
              size="icon"
              variant="ghost"
              className="text-destructive"
              aria-label={t("removeLabel", { url: s.url })}
              disabled={remove.isPending}
              onClick={async () => {
                if (
                  await confirm({
                    title: t("removeTitle", { name: s.name || s.url }),
                    body: t("removeBody"),
                    action: common("remove"),
                    destructive: true,
                  })
                )
                  remove.mutate(s);
              }}
            >
              <Trash2 />
            </Button>
            )}
          </div>
        ))}
      </div>
      {adding ? (
        <form
          className="space-y-3 border-t pt-3"
          onSubmit={(e) => {
            e.preventDefault();
            if (url.trim()) add.mutate();
          }}
        >
          <Label>
            {t("repositoryUrl")}
            <Input autoFocus spellCheck={false} className="font-mono" placeholder="https://github.com/you/ai-os-templates" value={url} onChange={(e) => setUrl(e.target.value)} />
            <Hint>{t("repositoryHint")}</Hint>
          </Label>
          <Label>
            {t("branch")}
            <Input spellCheck={false} className="font-mono" placeholder={t("branchPlaceholder")} value={branch} onChange={(e) => setBranch(e.target.value)} />
          </Label>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setAdding(false)}>
              {common("cancel")}
            </Button>
            <Button type="submit" disabled={!url.trim() || add.isPending}>
              {add.isPending ? t("fetching") : common("add")}
            </Button>
          </div>
        </form>
      ) : null}
    </CollapsibleCard>
  );
}

function RequirementBadge({ r }: { r: StoreRequirement }) {
  const t = useT(storePageMessages);
  if (r.installed) return <Badge variant="secondary">{ref(r)}</Badge>;
  if (r.in_source) return <Badge variant="outline">{t("withIt", { ref: ref(r) })}</Badge>;
  return <Badge variant="destructive">{t("missing", { ref: ref(r) })}</Badge>;
}

function ItemCard({ item, sources, onInstall, onCopy }: { item: StoreItem; sources: StoreSource[]; onInstall: () => void; onCopy: () => void }) {
  const t = useT(storePageMessages);
  const { icon: Icon, label } = KINDS[item.kind];
  return (
    <Card className="flex flex-col p-4">
      <div className="flex flex-1 items-start gap-3">
        <span className="mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-lg bg-muted">
          <Icon className="size-4" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-medium">{item.title}</span>
            <Badge variant="outline">{t(label)}</Badge>
            {item.version ? <Badge variant="secondary">{v(item.version)}</Badge> : null}
            {item.installed ? <Badge variant="success">{item.installed_version ? t("installedVersion", { version: v(item.installed_version) }) : t("installed")}</Badge> : null}
            {item.update_available && item.version ? (
              <Badge variant="warning" title={item.kind === "connector" ? t("updateOnConnectors") : undefined}>
                {t("updateTo", { version: v(item.version) })}
              </Badge>
            ) : null}
            {item.runs_program ? (
              <Badge variant="warning" className="gap-1">
                <Code2 /> {t("runsCode")}
              </Badge>
            ) : null}
          </div>
          {item.title !== item.id ? <code className="text-xs text-muted-foreground">{item.id}</code> : null}
          {item.copies.length ? (
            <p className="text-xs text-muted-foreground">
              {t.rich("alsoInstalledAs", {
                names: item.copies.map((c, i) => (
                  <span key={c}>
                    {i ? ", " : null}
                    <code>{c}</code>
                  </span>
                )),
              })}
            </p>
          ) : null}
          {item.description ? <p className="mt-1 line-clamp-3 text-sm text-muted-foreground">{item.description}</p> : null}
          {item.tags.length ? (
            <div className="mt-2 flex flex-wrap gap-1">
              {item.tags.map((t) => (
                <Badge key={t} variant="outline" className="px-1.5 font-normal text-muted-foreground">
                  {t}
                </Badge>
              ))}
            </div>
          ) : null}
          {item.requires.length ? (
            <div className="mt-2 flex flex-wrap items-center gap-1.5">
              <span className="text-xs text-muted-foreground">{t("needs")}</span>
              {item.requires.map((r) => (
                <RequirementBadge key={`${r.kind} ${r.id}`} r={r} />
              ))}
            </div>
          ) : null}
        </div>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2 border-t pt-3">
        <span className="min-w-0 flex-1 truncate text-xs text-muted-foreground">
          {[item.category, sourceName(sources, item.source), item.author ? t("byAuthor", { author: item.author }) : null, item.license].filter(Boolean).join(" · ")}
        </span>
        <Homepage item={item} />
        {item.installed && item.removable ? <UninstallButton item={item} /> : null}
        {item.kind === "connector" && item.installed ? (
          // Updated and reinstalled on the Connectors page, each installation on its own.
          <Button size="sm" variant="outline" onClick={onCopy} title={t("installAnotherTitle")}>
            <Copy /> {t("installAnother")}
          </Button>
        ) : (
          <Button size="sm" variant={item.installed && !item.update_available ? "outline" : "default"} onClick={onInstall}>
            <Download /> {t(`verb${verbOf(item)}`)}
          </Button>
        )}
      </div>
    </Card>
  );
}

function UninstallButton({ item }: { item: StoreItem }) {
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const t = useT(storePageMessages);
  const kind = kindName(item.kind);
  const uninstall = useMutation({
    mutationFn: () => api<StoreUninstallResult>("POST", "/api/store/uninstall", { kind: item.kind, id: item.id }),
    onSuccess: (result) => {
      const removed = t("removed", { list: result.removed.map(named).join(", ") || t("nothing") });
      if (result.still_used_by.length) toast.warning(t("stillReferred", { removed, list: result.still_used_by.map(named).join(", ") }));
      else toast.success(removed);
      for (const key of QUERIES) void queryClient.invalidateQueries({ queryKey: [key] });
    },
    onError: (e) => toast.error(e.message),
  });
  const ask = async () => {
    const body = [
      item.installed_version
        ? t(item.code ? "removesItemCode" : "removesItem", { kind, id: item.id })
        : t(item.code ? "notFromStoreCode" : "notFromStore", { kind, id: item.id }),
      t("broughtAlongStays"),
      item.used_by.length ? t("stillUsedBy", { list: item.used_by.map(named).join(", ") }) : null,
    ].filter(Boolean);
    if (await confirm({ title: t("uninstallTitle", { title: item.title }), body: body.join(" "), action: t("uninstall"), destructive: true })) uninstall.mutate();
  };
  return (
    <Button size="sm" variant="outline" className="text-destructive" disabled={uninstall.isPending} onClick={() => void ask()}>
      <Trash2 /> {uninstall.isPending ? t("removing") : t("uninstall")}
    </Button>
  );
}

function Homepage({ item }: { item: StoreItem }) {
  const t = useT(storePageMessages);
  if (!item.homepage || !/^https?:\/\//.test(item.homepage)) return null;
  return (
    <a href={item.homepage} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground" title={item.homepage}>
      <ExternalLink className="size-3" /> {t("homepage")}
    </a>
  );
}

/** Version, author, licence, tags and homepage, at the top of the install dialog. */
function Metadata({ item }: { item: StoreItem }) {
  const t = useT(storePageMessages);
  const facts = [
    item.version ? t("version", { version: v(item.version) }) : null,
    item.installed ? (item.installed_version ? t("installedVersion", { version: v(item.installed_version) }) : t("installed")) : null,
    item.author ? t("byAuthor", { author: item.author }) : null,
    item.license,
  ].filter(Boolean);
  if (!facts.length && !item.tags.length && !item.homepage) return null;
  return (
    <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
      {facts.length ? <span>{facts.join(" · ")}</span> : null}
      {item.tags.map((t) => (
        <Badge key={t} variant="outline" className="px-1.5 font-normal text-muted-foreground">
          {t}
        </Badge>
      ))}
      <Homepage item={item} />
    </div>
  );
}

function InstallForm({ item, copy, sources, onDone }: { item: StoreItem; copy: boolean; sources: StoreSource[]; onDone: () => void }) {
  const t = useT(storePageMessages);
  const common = useT(commonMessages);
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const [name, setName] = useState("");
  const [variables, setVariables] = useState<Record<string, string>>({});
  const copyName = name.trim();
  // A copy's own variables are not the original's: shown under its names, and not set yet.
  const fields = item.variables.map((f) =>
    copy && item.own_variables.includes(f.variable) ? { ...f, variable: scoped(copyName || "name", f.variable), source: null, value: null } : f,
  );
  const [trusted, setTrusted] = useState(false);
  const withIt = item.requires.filter((r) => r.in_source && !r.installed);
  const kept = item.requires.filter((r) => r.installed);
  const missing = item.requires.filter((r) => !r.in_source && !r.installed);
  const install = useMutation({
    mutationFn: (body: StoreInstallRequest) => api<StoreInstallResult>("POST", "/api/store/install", body),
    onSuccess: (result) => {
      const parts = [t("installedList", { list: result.installed.map(named).join(", ") || t("nothing"), version: result.version ? ` (${v(result.version)})` : "" })];
      if (result.kept.length) parts.push(t("keptAsTheyWere", { list: result.kept.map(named).join(", ") }));
      if (result.moved_secrets.length) parts.push(t("movedToVariables", { list: result.moved_secrets.join(", ") }));
      if (result.missing.length) toast.warning(t("stillMissing", { parts: parts.join(" "), list: result.missing.map(named).join(", ") }));
      else toast.success(parts.join(" "));
      for (const key of QUERIES) void queryClient.invalidateQueries({ queryKey: [key] });
      onDone();
    },
    onError: (e) => toast.error(e.message),
  });
  const replacing = copy ? item.copies.includes(copyName) : item.installed;
  const verb = copy ? (replacing ? "Reinstall" : "Install") : verbOf(item);
  const submit = async () => {
    if (copy) {
      if (!NAME.test(copyName)) return toast.error(t("nameRule"));
      if (copyName === item.id) return toast.error(t("ownName"));
      if (
        replacing &&
        !(await confirm({
          title: t("reinstallTitle", { name: copyName }),
          body: t("reinstallCopyBody", { name: copyName }),
          action: t("verbReinstall"),
          destructive: true,
        }))
      )
        return;
      install.mutate({ source: item.source, kind: item.kind, id: item.id, name: copyName, variables, replace: replacing, trust_code: trusted });
      return;
    }
    // An update replaces it too, but is what the administrator came for: no question.
    if (
      item.installed &&
      !item.update_available &&
      !(await confirm({
        title: t("reinstallTitle", { name: item.title }),
        body: t("reinstallBody", { kind: kindName(item.kind), id: item.id }),
        action: t("verbReinstall"),
        destructive: true,
      }))
    )
      return;
    install.mutate({ source: item.source, kind: item.kind, id: item.id, variables, replace: item.installed, trust_code: trusted });
  };
  return (
    <form
      className="grid min-w-0 gap-4"
      onSubmit={(e) => {
        e.preventDefault();
        void submit();
      }}
    >
      <div className="space-y-1">
        <DialogTitle>
          {copy ? t(verb === "Reinstall" ? "dlgReinstallAgain" : "dlgInstallAgain", { title: item.title }) : t(`dlg${verb}`, { title: item.title })}
        </DialogTitle>
        <DialogDescription>
          {t.rich("fromSource", { kind: kindName(item.kind), id: <code>{item.id}</code>, source: sourceName(sources, item.source) })}
          {copy ? t("copyNote") : null}
          {item.kind === "trigger" ? t("triggerNote") : null}
          {item.update_available && item.version ? t("updateNote", { version: v(item.version) }) : null}
        </DialogDescription>
        <Metadata item={item} />
      </div>
      {copy ? (
        <Label>
          {common("name")}
          <Input value={name} onChange={(e) => setName(e.target.value)} placeholder={`${item.id}-work`} autoFocus spellCheck={false} />
          <Hint>{t("nameHint")}</Hint>
        </Label>
      ) : null}
      {item.description ? <p className="text-sm">{item.description}</p> : null}
      {item.notes.trim() ? <div className="rounded-md bg-muted p-3 text-sm whitespace-pre-wrap">{item.notes.trim()}</div> : null}
      {withIt.length || kept.length || missing.length ? (
        <div className="space-y-1.5 text-sm">
          {withIt.length ? (
            <p>
              <span className="text-muted-foreground">{t("installedWithIt")}</span>
              {withIt.map(ref).join(", ")}
            </p>
          ) : null}
          {kept.length ? (
            <p>
              <span className="text-muted-foreground">{t("alreadyHere")}</span>
              {kept.map(ref).join(", ")}
            </p>
          ) : null}
          {missing.length ? (
            <p className="text-destructive">
              {t("notAnywhere", { list: missing.map(ref).join(", ") })}
            </p>
          ) : null}
        </div>
      ) : null}
      {fields.length ? (
        <div className="space-y-3 rounded-md border p-3">
          <div className="text-sm font-medium">{t("variables")}</div>
          <Hint className="block">{t("variablesHint")}</Hint>
          {fields.map((f, i) => {
            // Typed under the source's name; a copy's install renames it.
            const key = item.variables[i].variable;
            return <VariableFieldInput key={key} field={f} value={variables[key] ?? ""} onChange={(v) => setVariables({ ...variables, [key]: v })} />;
          })}
        </div>
      ) : null}
      {item.runs_program ? (
        <div className="space-y-2 rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm">
          <div className="flex items-center gap-2 font-medium text-destructive">
            <AlertTriangle className="size-4" /> {t("runsCodeTitle")}
          </div>
          {item.code ? (
            <p>{t("codeConnectorWarning")}</p>
          ) : (
            <p>{t("programWarning")}</p>
          )}
          <CheckRow label={t("trustSource")} checked={trusted} onChange={setTrusted} />
        </div>
      ) : null}
      <div className="flex justify-end gap-2">
        <Button type="button" variant="outline" onClick={onDone}>
          {common("cancel")}
        </Button>
        <Button type="submit" variant={replacing && (copy || !item.update_available) ? "destructive" : "default"} disabled={install.isPending || (item.runs_program && !trusted)}>
          <Download /> {install.isPending ? t("installing") : t(`verb${verb}`)}
        </Button>
      </div>
    </form>
  );
}
