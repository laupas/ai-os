import { Code2, ListChecks, Plus, Trash2 } from "lucide-react";
import { useEffect, useId, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { Hint, Input, NativeSelect } from "@/components/ui/input";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { workflowsConditionBuilderMessages } from "@/i18n/messages/workflows-condition-builder";
import type { WorkflowDoc, WorkflowSamples } from "@/lib/api";
import { allPaths, choicesAt, type DataNode } from "./data-paths";
import { TemplateField } from "./data-field";
import { fromExpression, OPERATORS, operatorLabel, toExpression, type Condition, type Operator, type Row } from "./conditions";

/** The example value at a path, to suggest as what to compare with. */
function exampleAt(samples: WorkflowSamples | undefined, path: string): string | null {
  const m = /^steps\.(\w+)\.output(.*)$/.exec(path) ?? /^inputs(.*)$/.exec(path);
  if (!m) return null;
  let value: unknown = path.startsWith("inputs") ? samples?.inputs : samples?.steps[m[1]]?.output;
  const rest = path.startsWith("inputs") ? m[1] : m[2];
  for (const part of rest.match(/\.\w+|\[\d+\]|\["[^"]*"\]/g) ?? []) {
    if (value === null || typeof value !== "object") return null;
    const key = part.startsWith(".") ? part.slice(1) : JSON.parse(part.slice(1, -1));
    value = (value as Record<string, unknown>)[key];
  }
  return value === undefined || value === null || typeof value === "object" ? null : String(value);
}

/** An If's condition, clicked together: a value, a comparison, and what to compare
 * with, suggested from the step's choices or the example data. The expression it
 * makes is shown below; one the builder cannot read is edited as text. */
export function ConditionBuilder({
  value,
  onChange,
  nodes,
  workflow,
  samples,
}: {
  value: string;
  onChange: (expression: string) => void;
  nodes: DataNode[];
  workflow: WorkflowDoc;
  samples: WorkflowSamples | undefined;
}) {
  const t = useT(workflowsConditionBuilderMessages);
  const tc = useT(commonMessages);
  // The rows as being edited: a half-typed value is no expression yet.
  const [local, setLocal] = useState<Condition | null>(() => fromExpression(value));
  const [raw, setRaw] = useState(local === null);
  useEffect(() => {
    if (local && toExpression(local) === (value.trim() || "true")) return;
    const parsed = fromExpression(value);
    if (parsed) setLocal(parsed);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);
  const listId = useId();
  const paths = useMemo(() => allPaths(nodes).map((n) => n.path), [nodes]);
  if (raw || local === null) {
    return (
      <div className="space-y-2">
        <TemplateField value={value} onChange={onChange} nodes={nodes} expression className="font-mono" placeholder="steps.check.output == 'yes'" />
        <div className="flex items-center gap-2">
          <Hint className="flex-1">{t("expressionHint")}</Hint>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={() => {
              const parsed = fromExpression(value);
              setLocal(parsed ?? { join: "and", rows: [] });
              if (parsed === null) onChange("true");
              setRaw(false);
            }}
          >
            <ListChecks /> {t("builder")}
          </Button>
        </div>
      </div>
    );
  }
  const condition: Condition = local.rows.length ? local : { join: "and", rows: [{ left: "", op: "eq", right: "" }] };
  const update = (next: Condition) => {
    setLocal(next);
    onChange(toExpression(next));
  };
  const setRow = (i: number, patch: Partial<Row>) => update({ ...condition, rows: condition.rows.map((r, j) => (j === i ? { ...r, ...patch } : r)) });
  return (
    <div className="space-y-2">
      <datalist id={listId}>
        {paths.map((p) => (
          <option key={p} value={p} />
        ))}
      </datalist>
      {condition.rows.map((row, i) => {
        const choices = choicesAt(workflow, row.left);
        const example = exampleAt(samples, row.left.trim());
        const needsValue = OPERATORS.find((o) => o.value === row.op)?.needsValue;
        return (
          <div key={i} className="space-y-1.5 rounded-md border p-2">
            {i > 0 ? (
              <NativeSelect className="h-7 w-20 text-xs" value={condition.join} onChange={(e) => update({ ...condition, join: e.target.value as "and" | "or" })}>
                <option value="and">{t("and")}</option>
                <option value="or">{t("or")}</option>
              </NativeSelect>
            ) : null}
            <Input list={listId} className="font-mono text-xs" value={row.left} onChange={(e) => setRow(i, { left: e.target.value })} placeholder={t("leftPlaceholder")} />
            <div className="flex gap-2">
              <NativeSelect className="w-36" value={row.op} onChange={(e) => setRow(i, { op: e.target.value as Operator })}>
                {OPERATORS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {operatorLabel(o.value)}
                  </option>
                ))}
              </NativeSelect>
              {needsValue ? (
                choices ? (
                  <NativeSelect className="flex-1" value={row.right} onChange={(e) => setRow(i, { right: e.target.value })}>
                    <option value="">{t("choose")}</option>
                    {choices.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </NativeSelect>
                ) : (
                  <Input className="flex-1" value={row.right} onChange={(e) => setRow(i, { right: e.target.value })} placeholder={example ?? t("value")} />
                )
              ) : null}
              {condition.rows.length > 1 ? (
                <Button type="button" size="icon" variant="ghost" aria-label={tc("remove")} onClick={() => update({ ...condition, rows: condition.rows.filter((_, j) => j !== i) })}>
                  <Trash2 />
                </Button>
              ) : null}
            </div>
            {example !== null && !choices ? <Hint>{t("example", { example })}</Hint> : null}
          </div>
        );
      })}
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" size="sm" variant="outline" onClick={() => update({ ...condition, rows: [...condition.rows, { left: "", op: "eq", right: "" }] })}>
          <Plus /> {t("condition")}
        </Button>
        <span className="flex-1" />
        <Button type="button" size="sm" variant="ghost" onClick={() => setRaw(true)}>
          <Code2 /> {t("expression")}
        </Button>
      </div>
      <code className="block break-all rounded bg-muted px-2 py-1 text-[11px] text-muted-foreground">{value || "true"}</code>
    </div>
  );
}
