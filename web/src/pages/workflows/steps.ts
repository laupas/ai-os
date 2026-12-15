import { tr } from "@/i18n/i18n";
import { workflowsStepsMessages } from "@/i18n/messages/workflows-steps";
import type { StepKind, WorkflowDoc, WorkflowStep } from "@/lib/api";

export const KINDS: StepKind[] = ["agent", "webhook", "send_message", "approve", "if", "foreach", "workflow"];

const KIND_KEY = {
  agent: "kindAgent",
  webhook: "kindWebhook",
  send_message: "kindSendMessage",
  approve: "kindApprove",
  if: "kindIf",
  foreach: "kindForeach",
  workflow: "kindWorkflow",
} as const satisfies Record<StepKind, string>;

/** A kind of step as people read it, in the console's language. */
export const kindLabel = (kind: StepKind): string => tr(workflowsStepsMessages)(KIND_KEY[kind]);

export function kindOf(step: WorkflowStep): StepKind {
  return KINDS.find((k) => step[k] !== undefined && step[k] !== null) ?? "agent";
}

/** Branches a step holds steps in. */
export function branchesOf(step: WorkflowStep): ("then" | "else" | "do")[] {
  const kind = kindOf(step);
  if (kind === "if") return ["then", "else"];
  if (kind === "foreach") return ["do"];
  return [];
}

export function* walk(steps: WorkflowStep[]): Generator<WorkflowStep> {
  for (const step of steps) {
    yield step;
    for (const branch of branchesOf(step)) yield* walk(step[branch] ?? []);
  }
}

/** Every list of steps that are one after the other: the flow, the branches, and
 * the unconnected chains. */
function lists(workflow: WorkflowDoc): WorkflowStep[][] {
  const out: WorkflowStep[][] = [];
  const visit = (list: WorkflowStep[]) => {
    out.push(list);
    for (const step of list) for (const branch of branchesOf(step)) visit(step[branch] ?? []);
  };
  visit(workflow.steps);
  for (const chain of workflow.unconnected ?? []) visit(chain);
  return out;
}

/** Every step, the unconnected ones too. */
export function everyStep(workflow: WorkflowDoc): WorkflowStep[] {
  return [...walk(workflow.steps), ...(workflow.unconnected ?? []).flatMap((c) => [...walk(c)])];
}

export function ids(workflow: WorkflowDoc): Set<string> {
  return new Set(everyStep(workflow).map((s) => s.id));
}

/** A step id not used yet: `agent`, `agent_2`, ... */
export function freshId(workflow: WorkflowDoc, base: string): string {
  const taken = ids(workflow);
  const stem = base.replace(/[^A-Za-z0-9_]/g, "_").replace(/^(\d)/, "_$1") || "step";
  if (!taken.has(stem)) return stem;
  for (let n = 2; ; n++) if (!taken.has(`${stem}_${n}`)) return `${stem}_${n}`;
}

export function newStep(kind: StepKind, id: string, defaults: { agent?: string; webhook?: string; channel?: string; workflow?: string }): WorkflowStep {
  switch (kind) {
    case "agent":
      return { id, agent: defaults.agent ?? "orchestrator", prompt: "" };
    case "webhook":
      return { id, webhook: defaults.webhook ?? "", fields: {} };
    case "send_message":
      return { id, send_message: { to: "", via: defaults.channel ?? "", text: "" } };
    case "approve":
      return { id, approve: "Go on?" };
    case "if":
      return { id, if: "true", then: [], else: [] };
    case "foreach":
      return { id, foreach: "inputs.items", item: "item", do: [] };
    case "workflow":
      return { id, workflow: defaults.workflow ?? "", inputs: {} };
  }
}

/** Where a step sits: its list and its index there. */
interface Place {
  list: WorkflowStep[];
  index: number;
}

function locate(workflow: WorkflowDoc, id: string): Place | null {
  for (const list of lists(workflow)) {
    const index = list.findIndex((s) => s.id === id);
    if (index >= 0) return { list, index };
  }
  return null;
}

/** The workflow changed by `change` on a deep copy, without empty unconnected
 * chains; the original is left alone. */
function edit(workflow: WorkflowDoc, change: (copy: WorkflowDoc) => void): WorkflowDoc {
  const copy = structuredClone(workflow);
  copy.unconnected ??= [];
  change(copy);
  copy.unconnected = copy.unconnected.filter((c) => c.length);
  return copy;
}

export function findStep(workflow: WorkflowDoc, id: string): WorkflowStep | null {
  const place = locate(workflow, id);
  return place ? place.list[place.index] : null;
}

/** Whether a step is part of what runs. */
export function connected(workflow: WorkflowDoc, id: string): boolean {
  return [...walk(workflow.steps)].some((s) => s.id === id);
}

/** A new step, not connected to anything yet. */
export function addLoose(workflow: WorkflowDoc, step: WorkflowStep): WorkflowDoc {
  return edit(workflow, (w) => w.unconnected!.push([step]));
}

/** Removes a step (with what is inside it); the steps around it close up. */
export function removeStep(workflow: WorkflowDoc, id: string): WorkflowDoc {
  return edit(workflow, (w) => {
    const place = locate(w, id);
    if (place) place.list.splice(place.index, 1);
  });
}

export function moveStep(workflow: WorkflowDoc, id: string, by: -1 | 1): WorkflowDoc {
  return edit(workflow, (w) => {
    const place = locate(w, id);
    if (!place) return;
    const target = place.index + by;
    if (target < 0 || target >= place.list.length) return;
    const [step] = place.list.splice(place.index, 1);
    place.list.splice(target, 0, step);
  });
}

/** Replaces a step; renaming it (a new `id`) is allowed when the new id is free. */
export function replaceStep(workflow: WorkflowDoc, id: string, step: WorkflowStep): WorkflowDoc {
  return edit(workflow, (w) => {
    const place = locate(w, id);
    if (place) place.list[place.index] = step;
  });
}

/** The handles a connection starts from. `next`/`after`: the step that follows
 * (after the whole block, for If and For each); `then`/`else`/`each`: the first step
 * of that branch; `start`: the first step of the workflow. */
export type Handle = "next" | "after" | "then" | "else" | "each" | "start";

export const START = "__start";

/** Whether `inner` is `outer` or sits somewhere inside it. */
export function within(outer: WorkflowStep, inner: string): boolean {
  return outer.id === inner || branchesOf(outer).some((b) => (outer[b] ?? []).some((s) => within(s, inner)));
}

/** Why a connection from `source` to `target` would not work; null when it would.
 * It takes `target` and the steps after it, so none of them may hold `source`. */
export function connectionProblem(workflow: WorkflowDoc, source: string, target: string): string | null {
  const t = tr(workflowsStepsMessages);
  if (source === target) return t("followsItself");
  const place = locate(workflow, target);
  if (!place) return t("noSuchStep");
  if (source !== START && place.list.slice(place.index).some((s) => within(s, source))) return t("makesLoop");
  return null;
}

/** `target` and the steps after it follow `source` (or start its branch); what
 * followed there before is left unconnected. */
export function connect(workflow: WorkflowDoc, source: string, handle: Handle, target: string): WorkflowDoc {
  if (connectionProblem(workflow, source, target)) return workflow;
  return edit(workflow, (w) => {
    const from = locate(w, target)!;
    const chain = from.list.splice(from.index);
    const loose = (steps: WorkflowStep[]) => steps.length && w.unconnected!.push(steps);
    if (source === START || handle === "start") {
      loose(w.steps.splice(0));
      w.steps.push(...chain);
      return;
    }
    const place = locate(w, source);
    if (!place) return;
    if (handle === "next" || handle === "after") {
      loose(place.list.splice(place.index + 1));
      place.list.push(...chain);
      return;
    }
    const holder = place.list[place.index];
    const branch = handle === "each" ? "do" : handle;
    loose(holder[branch] ?? []);
    holder[branch] = chain;
  });
}

/** Cuts the connection into `target`: it and the steps after it are left
 * unconnected. */
export function disconnect(workflow: WorkflowDoc, target: string): WorkflowDoc {
  return edit(workflow, (w) => {
    const from = locate(w, target);
    if (!from) return;
    w.unconnected!.push(from.list.splice(from.index));
  });
}

/** Every step id inside `step` (not its own). */
export function descendants(step: WorkflowStep): string[] {
  return branchesOf(step).flatMap((b) => (step[b] ?? []).flatMap((s) => [s.id, ...descendants(s)]));
}

/** One line that says what a step does, for the canvas. */
export function summary(step: WorkflowStep): string {
  const t = tr(workflowsStepsMessages);
  switch (kindOf(step)) {
    case "agent":
      return `${step.agent}: ${step.prompt ?? ""}`;
    case "webhook":
      return t("summaryWebhook", { webhook: String(step.webhook) });
    case "send_message":
      return step.send_message?.via
        ? t("summaryMessage", { to: String(step.send_message.to), via: step.send_message.via })
        : t("summaryMessageTo", { to: String(step.send_message?.to) });
    case "approve":
      return step.approve ?? "";
    case "if":
      return t("summaryIf", { condition: String(step.if) });
    case "foreach":
      return t("summaryForeach", { item: step.item ?? "item", list: String(step.foreach) });
    case "workflow":
      return t("summaryWorkflow", { workflow: String(step.workflow) });
  }
}

export const blankWorkflow = (id: string): WorkflowDoc => ({
  id,
  description: "",
  available_to: [],
  inputs: { type: "object", properties: {} },
  steps: [{ id: "first", agent: "orchestrator", prompt: "" }],
  output: null,
  approval: "ask",
  enabled: true,
  unconnected: [],
  layout: {},
});

/** Puts `step` right after `after`; what followed `after` now follows `step`. */
export function insertAfter(workflow: WorkflowDoc, after: string, step: WorkflowStep): WorkflowDoc {
  return edit(workflow, (w) => {
    const place = locate(w, after);
    if (place) place.list.splice(place.index + 1, 0, step);
  });
}
