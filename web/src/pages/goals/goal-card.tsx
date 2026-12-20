import { CalendarDays, Hourglass, UsersRound } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import type { Goal, GoalState } from "@/lib/api";
import { href } from "@/lib/router";
import { cn, when } from "@/lib/utils";
import { useT } from "@/i18n/i18n";
import { goalsPageMessages } from "@/i18n/messages/goals-page";

export const DRAG_TYPE = "application/aios-goal";

export const STATE_TEXT: Record<GoalState, "stateOpen" | "stateWorking" | "stateWaiting" | "stateDone" | "stateDropped"> = {
  open: "stateOpen",
  working: "stateWorking",
  waiting: "stateWaiting",
  done: "stateDone",
  dropped: "stateDropped",
};

/** Whether its due date passed while it is still open, working or waiting. */
export function isOverdue(goal: Goal): boolean {
  if (!goal.due_on || goal.state === "done" || goal.state === "dropped") return false;
  const today = new Date().toISOString().slice(0, 10);
  return goal.due_on < today;
}

/** A goal on the board: dragged to another column to change its state, opened by a click. */
export function GoalCard({ goal }: { goal: Goal }) {
  const t = useT(goalsPageMessages);
  const overdue = isOverdue(goal);
  return (
    <a
      href={href("goals", goal.id)}
      draggable={goal.may_change}
      onDragStart={(e) => {
        e.dataTransfer.setData(DRAG_TYPE, goal.id);
        e.dataTransfer.effectAllowed = "move";
      }}
      className={cn("block rounded-xl outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50", goal.may_change && "cursor-grab active:cursor-grabbing")}
    >
      <Card className="space-y-1.5 p-3 transition-colors hover:bg-accent/50">
        <div className="text-sm font-medium wrap-anywhere">{goal.title}</div>
        <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
          <Badge variant="outline" className="gap-1 px-1.5 py-0 font-normal">
            {goal.owner_team_id ? <UsersRound className="size-3" /> : null}
            {goal.owner_name}
          </Badge>
          {goal.due_on ? (
            <Badge variant={overdue ? "destructive" : "secondary"} className="gap-1 px-1.5 py-0 font-normal">
              <CalendarDays className="size-3" />
              {overdue ? t("overdue", { date: goal.due_on }) : t("due", { date: goal.due_on })}
            </Badge>
          ) : null}
          {goal.agent ? <span>{goal.agent}</span> : null}
        </div>
        {goal.waiting_on && goal.state === "waiting" ? (
          <p className="flex items-start gap-1 text-xs text-muted-foreground">
            <Hourglass className="mt-0.5 size-3 shrink-0" />
            <span className="min-w-0 wrap-anywhere">
              {t("waitingOn", { what: goal.waiting_on.on })} · {t("expected", { when: when(goal.waiting_on.expected_at) })}
            </span>
          </p>
        ) : null}
        {goal.next_steps.length ? <p className="text-xs wrap-anywhere">{t("next", { step: goal.next_steps[0] })}</p> : null}
      </Card>
    </a>
  );
}
