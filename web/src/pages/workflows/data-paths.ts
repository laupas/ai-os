import { tr } from "@/i18n/i18n";
import { workflowsDataPathsMessages } from "@/i18n/messages/workflows-data-paths";
import type { WorkflowDoc, WorkflowSamples, WorkflowStep } from "@/lib/api";
import { everyStep, kindOf } from "./steps";

/** A value a template can read, with what it looked like in the example data. */
export interface DataNode {
  path: string;
  label: string;
  /** A short look at the example value; undefined when there is none. */
  preview?: string;
  children: DataNode[];
}

const NAME = /^[A-Za-z_][A-Za-z0-9_]*$/;

const join = (base: string, key: string | number) =>
  typeof key === "number" ? `${base}[${key}]` : NAME.test(key) ? `${base}.${key}` : `${base}[${JSON.stringify(key)}]`;

function preview(value: unknown): string {
  if (value === null || value === undefined) return tr(workflowsDataPathsMessages)("empty");
  if (typeof value === "string") return value.length > 40 ? `"${value.slice(0, 40)}…"` : `"${value}"`;
  if (Array.isArray(value)) return tr(workflowsDataPathsMessages)("listOf", { count: value.length });
  if (typeof value === "object") return `{${Object.keys(value as object).slice(0, 4).join(", ")}}`;
  return String(value);
}

/** The tree of a value: an object's keys, a list's first item. */
function tree(path: string, label: string, value: unknown, depth = 0): DataNode {
  const children: DataNode[] = [];
  if (depth < 4 && value && typeof value === "object") {
    if (Array.isArray(value)) {
      if (value.length) children.push(tree(join(path, 0), "[0]", value[0], depth + 1));
    } else {
      for (const [k, v] of Object.entries(value as Record<string, unknown>).slice(0, 30)) children.push(tree(join(path, k), k, v, depth + 1));
    }
  }
  return { path, label, preview: value === undefined ? undefined : preview(value), children };
}

/** What a schema says a value holds, when there is no example. */
function fromSchema(path: string, label: string, schema: Record<string, any> | undefined): DataNode {
  const props = (schema?.properties ?? {}) as Record<string, Record<string, any>>;
  return {
    path,
    label,
    preview: schema?.enum ? tr(workflowsDataPathsMessages)("oneOf", { values: schema.enum.join(", ") }) : undefined,
    children: Object.entries(props).map(([k, v]) => fromSchema(join(path, k), k, v)),
  };
}

/** Everything a step's templates can read: the inputs, each other step's output,
 * and the items of the loops it is in. */
export function dataFor(workflow: WorkflowDoc, samples: WorkflowSamples | undefined, current: string | null): DataNode[] {
  const nodes: DataNode[] = [];
  const inputs = { ...Object.fromEntries(Object.keys(workflow.inputs?.properties ?? {}).map((k) => [k, undefined])), ...(samples?.inputs ?? {}) };
  nodes.push({
    path: "inputs",
    label: "inputs",
    children: Object.entries(inputs).map(([k, v]) => tree(join("inputs", k), k, v)),
  });
  for (const step of everyStep(workflow)) {
    if (step.id === current) continue;
    const sample = samples?.steps[step.id];
    const base = `steps.${step.id}.output`;
    nodes.push(sample ? tree(base, step.id, sample.output) : fromSchema(base, step.id, step.output_schema));
  }
  for (const loop of loopsAround(workflow, current)) {
    nodes.push({ path: loop.item ?? "item", label: tr(workflowsDataPathsMessages)("eachOf", { item: loop.item ?? "item", step: loop.id }), children: [] });
  }
  return nodes;
}

/** The For each steps `id` sits in. */
function loopsAround(workflow: WorkflowDoc, id: string | null): WorkflowStep[] {
  if (!id) return [];
  const found: WorkflowStep[] = [];
  const visit = (steps: WorkflowStep[], loops: WorkflowStep[]): boolean => {
    for (const step of steps) {
      if (step.id === id) {
        found.push(...loops);
        return true;
      }
      const inner = kindOf(step) === "foreach" ? [...loops, step] : loops;
      if (visit(step.then ?? [], loops) || visit(step.else ?? [], loops) || visit(step.do ?? [], inner)) return true;
    }
    return false;
  };
  visit(workflow.steps, []) || (workflow.unconnected ?? []).some((c) => visit(c, []));
  return found;
}

/** Every path in the tree, for suggestions. */
export function allPaths(nodes: DataNode[]): DataNode[] {
  return nodes.flatMap((n) => [n, ...allPaths(n.children)]);
}

/** The choices a value can have, when its step answers one of a few. */
export function choicesAt(workflow: WorkflowDoc, path: string): string[] | null {
  const match = /^steps\.([A-Za-z_][A-Za-z0-9_]*)\.output(?:\.([A-Za-z_][A-Za-z0-9_]*))?$/.exec(path.trim());
  if (!match) return null;
  const step = everyStep(workflow).find((s) => s.id === match[1]);
  const schema = match[2] ? (step?.output_schema?.properties as Record<string, any> | undefined)?.[match[2]] : step?.output_schema;
  return Array.isArray(schema?.enum) ? schema.enum.map(String) : null;
}

/** A JSON schema that a value fits, guessed from the value. */
export function schemaOf(value: unknown): Record<string, any> {
  if (Array.isArray(value)) return { type: "array", ...(value.length ? { items: schemaOf(value[0]) } : {}) };
  if (value === null || value === undefined) return {};
  if (typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>);
    return { type: "object", properties: Object.fromEntries(entries.map(([k, v]) => [k, schemaOf(v)])), required: entries.map(([k]) => k) };
  }
  if (typeof value === "number") return { type: Number.isInteger(value) ? "integer" : "number" };
  if (typeof value === "boolean") return { type: "boolean" };
  return { type: "string" };
}
