import { Plus } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Empty, ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { Button } from "@/components/ui/button";
import { NativeSelect } from "@/components/ui/input";
import { Sheet, SheetContent } from "@/components/ui/sheet";
import { Switch } from "@/components/ui/switch";
import { GOAL_STATES, type Goal, type GoalState } from "@/lib/api";
import { setHashParams, useHashParams } from "@/lib/router";
import { useChangeGoal, useGoals } from "@/lib/use-goals";
import { cn } from "@/lib/utils";
import { useT } from "@/i18n/i18n";
import { goalsPageMessages } from "@/i18n/messages/goals-page";
import { DRAG_TYPE, GoalCard, STATE_TEXT } from "./goal-card";
import { GoalDetailPage } from "./goal-detail";
import { GoalForm } from "./goal-form";

/** The Goals page: the board, or one goal (`#/goals/<id>`). */
export function GoalsPage({ id }: { id?: string }) {
  return id ? <GoalDetailPage id={id} /> : <GoalBoard />;
}

const ENDED: GoalState[] = ["done", "dropped"];

function GoalBoard() {
  const t = useT(goalsPageMessages);
  const params = useHashParams();
  const showEnded = params.get("ended") === "1";
  const { data, isLoading, error } = useGoals(showEnded);
  const change = useChangeGoal();
  const [creating, setCreating] = useState(false);
  const owner = params.get("owner") ?? "";
  const team = params.get("team") ?? "";
  const agent = params.get("agent") ?? "";
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  const shown = data.goals.filter(
    (g) => (!owner || g.owner_user_id === owner) && (!team || g.owner_team_id === team) && (!agent || g.agent === agent),
  );
  const people = choices(data.goals, (g) => g.owner_user_id, (g) => g.owner_name);
  const teams = choices(data.goals, (g) => g.owner_team_id, (g) => g.owner_name);
  const agents = choices(data.goals, (g) => g.agent, (g) => g.agent ?? "");
  const move = (id: string, state: GoalState) => {
    const goal = data.goals.find((g) => g.id === id);
    if (!goal || goal.state === state || !goal.may_change) return;
    change.mutate(
      { id, change: { state } },
      {
        onSuccess: () => toast.success(t("moved", { state: t(STATE_TEXT[state]) })),
        onError: (e) => toast.error((e as Error).message),
      },
    );
  };
  return (
    <Page className="max-w-7xl">
      <PageHeader
        title={t("title")}
        description={t("description")}
        actions={
          <Button onClick={() => setCreating(true)}>
            <Plus /> {t("newGoal")}
          </Button>
        }
      />
      <div className="flex flex-wrap items-center gap-2">
        <Filter label={t("filterOwner")} any={t("anyone")} value={owner} options={people} onChange={(v) => setHashParams({ owner: v || null })} />
        <Filter label={t("filterTeam")} any={t("anyTeam")} value={team} options={teams} onChange={(v) => setHashParams({ team: v || null })} />
        <Filter label={t("filterAgent")} any={t("anyAgent")} value={agent} options={agents} onChange={(v) => setHashParams({ agent: v || null })} />
        <label className="ml-auto flex items-center gap-2 text-sm">
          <Switch checked={showEnded} onCheckedChange={(on) => setHashParams({ ended: on ? "1" : null })} />
          {t("showEnded")}
        </label>
      </div>
      <div className="-mx-4 flex snap-x gap-3 overflow-x-auto px-4 pb-2 md:mx-0 md:grid md:grid-cols-5 md:overflow-visible md:px-0">
        {GOAL_STATES.map((state) => (
          <Column key={state} state={state} goals={shown.filter((g) => g.state === state)} ended={ENDED.includes(state) && !showEnded} onDrop={move} />
        ))}
      </div>
      <Sheet open={creating} onOpenChange={setCreating}>
        <SheetContent side="right" className="gap-0 p-0 sm:max-w-xl">
          {creating ? <GoalForm owners={data.owners} onDone={() => setCreating(false)} /> : null}
        </SheetContent>
      </Sheet>
    </Page>
  );
}

/** One state's column, which takes a dragged card. `ended`: done or dropped while
 * those are not loaded, so it only takes cards. */
function Column({ state, goals, ended, onDrop }: { state: GoalState; goals: Goal[]; ended: boolean; onDrop: (id: string, state: GoalState) => void }) {
  const t = useT(goalsPageMessages);
  const [over, setOver] = useState(false);
  return (
    <section
      aria-label={t(STATE_TEXT[state])}
      className={cn("flex min-w-64 snap-start flex-col gap-2 rounded-xl bg-muted/50 p-2 md:min-w-0", over && "ring-2 ring-primary/50")}
      onDragOver={(e) => {
        if (!e.dataTransfer.types.includes(DRAG_TYPE)) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = "move";
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        setOver(false);
        const id = e.dataTransfer.getData(DRAG_TYPE);
        if (id) {
          e.preventDefault();
          onDrop(id, state);
        }
      }}
    >
      <h2 className="flex items-center justify-between px-1 text-sm font-medium">
        {t(STATE_TEXT[state])}
        {!ended ? <span className="text-xs text-muted-foreground tabular-nums">{goals.length}</span> : null}
      </h2>
      {ended ? (
        <Empty>{t("dropToEnd")}</Empty>
      ) : goals.length ? (
        goals.map((g) => <GoalCard key={g.id} goal={g} />)
      ) : (
        <p className="px-1 py-4 text-center text-xs text-muted-foreground">{t("noGoals")}</p>
      )}
    </section>
  );
}

function Filter({ label, any, value, options, onChange }: { label: string; any: string; value: string; options: [string, string][]; onChange: (value: string) => void }) {
  if (!options.length) return null;
  return (
    <NativeSelect aria-label={label} className="w-auto" value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">{any}</option>
      {options.map(([key, name]) => (
        <option key={key} value={key}>
          {name}
        </option>
      ))}
    </NativeSelect>
  );
}

/** The distinct values the goals have, with their names, sorted by name. */
function choices(goals: Goal[], key: (g: Goal) => string | null, name: (g: Goal) => string): [string, string][] {
  const seen = new Map<string, string>();
  for (const g of goals) {
    const k = key(g);
    if (k) seen.set(k, name(g));
  }
  return [...seen.entries()].sort((a, b) => a[1].localeCompare(b[1]));
}
