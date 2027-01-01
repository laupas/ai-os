import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ChevronRight, Lock, Power } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { ConfigReference } from "@/components/config-reference";
import { SaveBar } from "@/components/save-bar";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/input";
import { tr, useT } from "@/i18n/i18n";
import { settingsPageMessages } from "@/i18n/messages/settings-page";
import { api, type Me, type Permission, type Settings } from "@/lib/api";
import { can, couldHave, useMe } from "@/lib/use-me";
import { ActivateRightsDialog } from "@/components/rights-activation";
import { appShellMessages } from "@/i18n/messages/app-shell";
import { useConfirm } from "@/lib/confirm";
import { restartAiOs } from "@/lib/restart";
import { href } from "@/lib/router";
import { cn } from "@/lib/utils";
import { GitPanel } from "./git-page";
import { RepositoryPanel } from "./repository-panel";
import { ChannelsPanel } from "./settings-channels";
import { BackupPanel } from "./settings-backup";
import { FoldersPanel } from "./settings-folders";
import { ClaudePanel } from "./settings-claude";
import { SecurityPanel } from "./settings-security";
import { LoginPanel } from "./settings-login";
import { FilesPanel } from "./settings-files";
import { RunnersPanel } from "./settings-runners";
import { ShellPanel } from "./settings-shell";
import { AgentsSettingsPanel, GeneralPanel, ImagesPanel, KnowledgeSettingsPanel, PermissionsPanel, SpeechOutputPanel, VoicePanel } from "./settings-sections";
import { GroupsPanel, UsersPanel } from "./settings-people";
import { TeamsPanel } from "./settings-teams";
import { TokensPanel } from "./settings-tokens";
import { AiosUpdatesCard } from "@/components/aios-updates-card";
import { BudgetsCard } from "@/components/budgets-card";
import { CleanupCard } from "@/components/cleanup-card";
import { MemoryConsolidationCard } from "@/components/memory-consolidation-card";

// The sections, by group. The ids are the addresses (#/settings/git), so old links keep working.
// Labels are getters, read at render, so they follow the console language.
type SettingsPageKey = keyof (typeof settingsPageMessages)["en"];
const label = (key: SettingsPageKey) => tr(settingsPageMessages)(key);
const item = (id: SettingsPageKey) => ({
  id: id as string,
  get label() {
    return label(id);
  },
});
const group = (key: SettingsPageKey, items: { id: string; label: string }[]) => ({
  get group() {
    return label(key);
  },
  items,
});
export const SECTIONS = [
  group("groupAi", [item("claude"), item("agents"), item("permissions"), item("runners"), item("memory")]),
  group("groupAccess", [item("login"), item("users"), item("groups"), item("teams"), item("tokens"), item("security")]),
  group("groupSystem", [item("general"), item("channels"), item("voice"), item("images"), item("budgets"), item("knowledge"), item("files"), item("backup"), item("folders"), item("cleanup"), item("updates"), item("shell")]),
  group("groupConfiguration", [item("repository"), item("git"), { id: "config", label: "aios.yaml" }]),
];
/** The sections someone without administer may open, by the right that opens each. */
const OPENED_BY: Record<string, Permission> = { users: "manage_people", groups: "manage_people", teams: "manage_teams" };

function opens(id: string, has: (permission: Permission) => boolean): boolean {
  return has("administer") || Boolean(OPENED_BY[id] && has(OPENED_BY[id]));
}

type Section = { id: string; label: string; locked?: boolean };

/** SECTIONS as far as `me` may open them: all for an administrator. `withLocked`:
 * also those only switching on their rights would open, marked `locked`. */
export function sectionsFor(me: Me | undefined, { withLocked = false }: { withLocked?: boolean } = {}): { group: string; items: Section[] }[] {
  return SECTIONS.map((g) => ({
    group: g.group,
    items: g.items.flatMap((s): Section[] => {
      if (opens(s.id, (p) => can(me, p))) return [s];
      if (withLocked && opens(s.id, (p) => couldHave(me, p))) return [{ id: s.id, label: s.label, locked: true }];
      return [];
    }),
  })).filter((g) => g.items.length);
}
/** Sections that were merged into another; their old links land there. */
const MOVED: Record<string, string> = { approvals: "permissions", access: "permissions" };

const editor = "font-mono text-xs md:text-xs";

/** The sections listed on the left from 768px. On a phone the list and a section are
 * two screens, as in chat: #/settings is the list, #/settings/<section> one section. */
export function SettingsPage({ tab }: { tab?: string }) {
  const { data, isLoading, error } = useQuery({ queryKey: ["settings"], queryFn: () => api<Settings>("GET", "/api/settings") });
  const confirm = useConfirm();
  const t = useT(settingsPageMessages);
  const { data: me } = useMe();
  if (isLoading || error || !data)
    return (
      <Page className="max-w-6xl">
        <PageHeader title={t("title")} />
        {isLoading ? <Loading /> : <ErrorBox error={error} />}
      </Page>
    );
  const restart = async () => {
    if (!(await confirm({ title: t("restartTitle"), body: t("restartBody"), action: t("restartAction") })))
      return;
    try {
      await restartAiOs();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const sections = sectionsFor(me, { withLocked: true });
  const all = sections.flatMap((g) => g.items).filter((s) => !s.locked);
  const chosen = all.find((s) => s.id === (tab && (MOVED[tab] ?? tab)));
  const shown = chosen ?? all[0];
  const panel = {
    claude: <ClaudePanel />,
    channels: <ChannelsPanel />,
    voice: (
      <div className="space-y-6">
        <VoicePanel />
        <SpeechOutputPanel />
      </div>
    ),
    images: <ImagesPanel />,
    knowledge: <KnowledgeSettingsPanel />,
    general: <GeneralPanel />,
    agents: <AgentsSettingsPanel />,
    permissions: <PermissionsPanel />,
    runners: <RunnersPanel />,
    repository: <RepositoryPanel />,
    git: <GitPanel />,
    config: <ConfigEditor key={data.config} text={data.config} schema={data.config_schema} inRepository={Boolean(data.in_repository)} />,
    login: <LoginPanel />,
    files: <FilesPanel />,
    users: <UsersPanel data={data} />,
    groups: <GroupsPanel data={data} />,
    teams: <TeamsPanel data={data} />,
    security: <SecurityPanel />,
    tokens: <TokensPanel />,
    backup: <BackupPanel />,
    folders: <FoldersPanel />,
    cleanup: <CleanupCard />,
    budgets: <BudgetsCard data={data} />,
    memory: <MemoryConsolidationCard />,
    updates: <AiosUpdatesCard />,
    shell: <ShellPanel />,
  }[shown.id];
  return (
    <Page className="max-w-6xl">
      <div className={cn(chosen && "max-md:hidden")}>
        <PageHeader
          title={t("title")}
          actions={
            can(me, "administer") ? (
              <Button variant="outline" onClick={restart}>
                <Power /> {t("restartAiOs")}
              </Button>
            ) : null
          }
        />
      </div>
      {chosen ? (
        <div className="-ml-2 flex items-center gap-1 md:hidden">
          <Button variant="ghost" size="icon" asChild>
            <a href={href("settings")} aria-label={t("allSettings")}>
              <ArrowLeft />
            </a>
          </Button>
          <h1 className="text-xl font-semibold">{chosen.label}</h1>
        </div>
      ) : null}
      <div className="md:grid md:grid-cols-[12rem_minmax(0,1fr)] md:items-start md:gap-8">
        <SectionNav sections={sections} current={shown.id} className={cn("md:sticky md:top-0", chosen && "max-md:hidden")} />
        <div className={cn("min-w-0", !chosen && "max-md:hidden")}>{panel}</div>
      </div>
    </Page>
  );
}

/** Grouped rows to tap on a phone; on a wider screen a list of links beside the section. */
function SectionNav({ sections, current, className }: { sections: { group: string; items: Section[] }[]; current: string; className?: string }) {
  const t = useT(settingsPageMessages);
  const shell = useT(appShellMessages);
  const [activating, setActivating] = useState(false);
  return (
    <nav aria-label={t("sectionsNav")} className={cn("space-y-5 md:space-y-4", className)}>
      {sections.map(({ group, items }) => (
        <div key={group}>
          <div className="px-1 pb-1.5 text-xs font-semibold tracking-wider text-muted-foreground uppercase md:px-3 md:pb-1 md:text-[11px]">{group}</div>
          <div className="divide-y overflow-hidden rounded-xl border bg-card md:space-y-0.5 md:divide-y-0 md:overflow-visible md:rounded-none md:border-0 md:bg-transparent">
            {items.map(({ id, label, locked }) =>
              locked ? (
                <button
                  key={id}
                  type="button"
                  onClick={() => setActivating(true)}
                  title={shell("lockedHint", { page: label })}
                  aria-label={shell("lockedHint", { page: label })}
                  aria-disabled
                  className="flex min-h-12 w-full items-center gap-2 px-4 text-left text-sm text-muted-foreground/60 hover:bg-accent/50 md:min-h-0 md:rounded-lg md:px-3 md:py-1.5"
                >
                  <span className="flex-1">{label}</span>
                  <Lock className="size-3.5" />
                </button>
              ) : (
                <a
                  key={id}
                  href={href("settings", id)}
                  aria-current={id === current ? "page" : undefined}
                  className={cn(
                    "flex min-h-12 items-center px-4 text-sm hover:bg-accent/50 md:min-h-0 md:rounded-lg md:px-3 md:py-1.5 md:text-muted-foreground md:hover:bg-accent md:hover:text-foreground",
                    id === current && "md:bg-primary/10 md:font-medium md:text-primary md:hover:bg-primary/15 md:hover:text-primary",
                  )}
                >
                  <span className="flex-1">{label}</span>
                  <ChevronRight className="size-4 text-muted-foreground md:hidden" />
                </a>
              ),
            )}
          </div>
        </div>
      ))}
      <ActivateRightsDialog open={activating} onOpenChange={setActivating} />
    </nav>
  );
}

function savedMessage(inRepository: boolean) {
  const t = tr(settingsPageMessages);
  return inRepository ? t("savedCommitted") : t("savedRestart");
}

function ConfigEditor({ text: initial, schema, inRepository }: { text: string; schema: Record<string, any>; inRepository: boolean }) {
  const [text, setText] = useState(initial);
  const queryClient = useQueryClient();
  const t = useT(settingsPageMessages);
  const save = async () => {
    try {
      await api("PUT", "/api/settings/config", { text });
      void queryClient.invalidateQueries({ queryKey: ["restart-needed"] });
      void queryClient.invalidateQueries({ queryKey: ["settings"] });
      toast.success(savedMessage(inRepository));
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const insert = async (path: string[], value: unknown) => {
    try {
      const result = await api<{ text: string }>("POST", "/api/settings/config-insert", { text, path, value });
      if (result.text === text) toast.info(t("alreadyInFile", { path: path.join(".") }));
      setText(result.text);
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  return (
    <>
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_20rem]">
    <Card>
      <CardHeader>
        <div>
          <CardTitle>aios.yaml</CardTitle>
          <CardDescription>
            {inRepository ? t("configInRepository") : t("configChecked")}
          </CardDescription>
        </div>
      </CardHeader>
      <CardContent>
        <Textarea rows={24} className={editor} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} />
      </CardContent>
    </Card>
      <div className="xl:sticky xl:top-0 xl:max-h-[calc(100svh-8rem)] xl:overflow-y-auto">
        <ConfigReference schema={schema} onInsert={insert} />
      </div>
    </div>
    <SaveBar dirty={text !== initial} onSave={save} onDiscard={() => setText(initial)} />
    </>
  );
}
