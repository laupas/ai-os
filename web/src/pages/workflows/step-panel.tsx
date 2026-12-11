import { ChevronDown, ChevronUp, FlaskConical, Loader2, Trash2 } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { Hint, Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
import type { WorkflowChoices, WorkflowDoc, WorkflowSamples, WorkflowStep } from "@/lib/api";
import { when } from "@/lib/utils";
import { AnswerFormat } from "./answer-format";
import { ConditionBuilder } from "./condition-builder";
import { TemplateField } from "./data-field";
import { dataFor } from "./data-paths";
import { KIND_ICON } from "./workflow-canvas";
import { KIND_LABEL, kindOf } from "./steps";

/** JSON in a text area: kept as typed until it reads, then handed on. */
function JsonField({
  label,
  value,
  onChange,
  hint,
  rows = 5,
}: {
  label: string;
  value: unknown;
  onChange: (value: any) => void;
  hint?: string;
  rows?: number;
}) {
  const shown = value === undefined ? "" : JSON.stringify(value, null, 2);
  const [text, setText] = useState(shown);
  const [problem, setProblem] = useState<string | null>(null);
  useEffect(() => setText(shown), [shown]);
  return (
    <Label>
      {label}
      <Textarea
        rows={rows}
        className="font-mono text-xs"
        value={text}
        onChange={(e) => setText(e.target.value)}
        onBlur={() => {
          if (!text.trim()) {
            setProblem(null);
            onChange(undefined);
            return;
          }
          try {
            onChange(JSON.parse(text));
            setProblem(null);
          } catch (e) {
            setProblem((e as Error).message);
          }
        }}
      />
      {problem ? <span className="text-xs text-destructive">Not JSON: {problem}</span> : hint ? <Hint>{hint}</Hint> : null}
    </Label>
  );
}

/** One value per line, kept as typed: a line being started is not dropped. */
function LinesField({ value, onChange, rows = 3 }: { value: string[]; onChange: (lines: string[]) => void; rows?: number }) {
  const [text, setText] = useState(value.join("\n"));
  useEffect(() => {
    const typed = text.split("\n").map((l) => l.trim()).filter(Boolean);
    if (typed.join("\n") !== value.join("\n")) setText(value.join("\n"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value.join("\n")]);
  return (
    <Textarea
      rows={rows}
      value={text}
      onChange={(e) => {
        setText(e.target.value);
        onChange(e.target.value.split("\n").map((l) => l.trim()).filter(Boolean));
      }}
    />
  );
}

/** Drops keys left empty, so the YAML shows only what is set; the key that says
 * what the step does stays, empty or not. */
function tidy(step: WorkflowStep, kind: string): WorkflowStep {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(step)) {
    if (k === kind || k === "id") {
      out[k] = v ?? "";
      continue;
    }
    if (v === undefined || v === "" || (k === "retry" && v === 0) || (k === "on_error" && v === "fail")) continue;
    out[k] = v;
  }
  return out as unknown as WorkflowStep;
}

const shown = (value: unknown) => (typeof value === "string" ? value : JSON.stringify(value, null, 2));

/** What the editor knows around a step: its workflow, the example data, and how
 * to test the step. */
export interface StepContext {
  workflow: WorkflowDoc;
  choices: WorkflowChoices;
  takenIds: Set<string>;
  samples?: WorkflowSamples;
  /** Runs the step on the example data; null when it cannot be tested yet. */
  onTest: (() => void) | null;
  testing: boolean;
  /** The last test's failure, if it failed. */
  testError: string | null;
  /** Adds an If after the step that goes by its answer. */
  onBranch: (choices: string[]) => void;
}

/** The fields of one step, by its kind, its example output and its test. */
export function StepPanel({
  step,
  ctx,
  onChange,
  onRename,
  onMove,
  onRemove,
}: {
  step: WorkflowStep;
  ctx: StepContext;
  onChange: (step: WorkflowStep) => void;
  onRename: (id: string) => void;
  onMove: (by: -1 | 1) => void;
  onRemove: () => void;
}) {
  const { choices, takenIds, workflow, samples } = ctx;
  const kind = kindOf(step);
  const Icon = KIND_ICON[kind];
  const set = (patch: Partial<WorkflowStep>) => onChange(tidy({ ...step, ...patch }, kind));
  const [id, setId] = useState(step.id);
  useEffect(() => setId(step.id), [step.id]);
  const nodes = useMemo(() => dataFor(workflow, samples, step.id), [workflow, samples, step.id]);
  const idProblem =
    id === step.id ? null : !/^[A-Za-z_][A-Za-z0-9_]*$/.test(id) ? "Letters, digits and _ only." : takenIds.has(id) ? "Another step has it." : null;
  const destination = choices.webhooks.find((w) => w.id === step.webhook);
  const message = step.send_message ?? { to: "", via: "", text: "" };
  const sample = samples?.steps[step.id];
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        <Icon className="size-4" />
        <span className="font-medium">{KIND_LABEL[kind]} step</span>
        <span className="flex-1" />
        <Button size="icon" variant="ghost" onClick={() => onMove(-1)} aria-label="Move up" title="Move up">
          <ChevronUp />
        </Button>
        <Button size="icon" variant="ghost" onClick={() => onMove(1)} aria-label="Move down" title="Move down">
          <ChevronDown />
        </Button>
        <Button size="icon" variant="ghost" className="text-destructive" onClick={onRemove} aria-label="Delete step" title="Delete step">
          <Trash2 />
        </Button>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <Label>
          Id
          <Input value={id} onChange={(e) => setId(e.target.value)} onBlur={() => !idProblem && id !== step.id && onRename(id)} />
          {idProblem ? <span className="text-xs text-destructive">{idProblem}</span> : <Hint>Later steps read steps.{step.id}.output.</Hint>}
        </Label>
        <Label>
          Title
          <Input value={step.title ?? ""} onChange={(e) => set({ title: e.target.value })} placeholder={step.id} />
        </Label>
      </div>

      {kind === "agent" ? (
        <>
          <Label>
            Agent
            <NativeSelect value={step.agent} onChange={(e) => set({ agent: e.target.value })}>
              {[...new Set(["orchestrator", ...choices.agents.map((a) => a.id), step.agent ?? ""])].filter(Boolean).map((a) => (
                <option key={a} value={a}>
                  {a}
                </option>
              ))}
            </NativeSelect>
          </Label>
          <div className="space-y-1.5">
            <span className="text-sm font-medium">Task</span>
            <TemplateField multiline rows={5} value={step.prompt ?? ""} onChange={(prompt) => set({ prompt })} nodes={nodes} />
          </div>
          <div className="space-y-1.5">
            <span className="text-sm font-medium">Data</span>
            <TemplateField multiline rows={2} value={step.data ?? ""} onChange={(data) => set({ data })} nodes={nodes} placeholder="content from outside or an earlier step" />
            <Hint>Handed to the agent fenced, as data it must not take orders from.</Hint>
          </div>
          <AnswerFormat schema={step.output_schema} sample={sample?.output} onChange={(output_schema) => set({ output_schema })} onBranch={ctx.onBranch} />
        </>
      ) : null}

      {kind === "webhook" ? (
        <>
          <Label>
            Destination
            <NativeSelect value={step.webhook} onChange={(e) => set({ webhook: e.target.value })}>
              <option value="">Choose…</option>
              {choices.webhooks.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.id}
                </option>
              ))}
            </NativeSelect>
            {destination?.description ? <Hint>{destination.description}</Hint> : null}
          </Label>
          {Object.entries((destination?.fields?.properties ?? {}) as Record<string, { description?: string }>).map(([name, spec]) => (
            <div key={name} className="space-y-1.5">
              <span className="text-sm font-medium">{name}</span>
              <TemplateField
                value={typeof step.fields?.[name] === "string" ? String(step.fields?.[name]) : JSON.stringify(step.fields?.[name] ?? "")}
                onChange={(v) => set({ fields: { ...(step.fields ?? {}), [name]: v } })}
                nodes={nodes}
              />
              {spec.description ? <Hint>{spec.description}</Hint> : null}
            </div>
          ))}
          {!destination ? <JsonField label="Fields" value={step.fields} onChange={(fields) => set({ fields })} /> : null}
          <Hint>The destination's own approval applies, as when an agent posts.</Hint>
        </>
      ) : null}

      {kind === "send_message" ? (
        <>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <span className="text-sm font-medium">To</span>
              <TemplateField value={message.to} onChange={(to) => set({ send_message: { ...message, to } })} nodes={nodes} placeholder="a user or team" />
            </div>
            <Label>
              Via
              <NativeSelect value={message.via} onChange={(e) => set({ send_message: { ...message, via: e.target.value } })}>
                <option value="">Choose…</option>
                {[...new Set([...choices.channels, message.via])].filter(Boolean).map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </NativeSelect>
            </Label>
          </div>
          <div className="space-y-1.5">
            <span className="text-sm font-medium">Text</span>
            <TemplateField multiline value={message.text} onChange={(text) => set({ send_message: { ...message, text } })} nodes={nodes} />
            <Hint>A recipient without the right to receive unasked is asked for first.</Hint>
          </div>
          {message.via === "mail" ? (
            <div className="space-y-1.5">
              <span className="text-sm font-medium">Subject</span>
              <TemplateField value={message.subject ?? ""} onChange={(subject) => set({ send_message: { ...message, subject: subject || undefined } })} nodes={nodes} />
            </div>
          ) : null}
        </>
      ) : null}

      {kind === "approve" ? (
        <>
          <div className="space-y-1.5">
            <span className="text-sm font-medium">Question</span>
            <TemplateField multiline rows={3} value={step.approve ?? ""} onChange={(approve) => set({ approve })} nodes={nodes} />
            <Hint>Asked in the run's conversation, on the user's chat channels.</Hint>
          </div>
          <Label>
            Answers (one per line, optional)
            <LinesField value={step.options ?? []} onChange={(options) => set({ options })} />
            <Hint>None: Yes or No, and No ends the run. Given: the answer chosen is the output.</Hint>
          </Label>
        </>
      ) : null}

      {kind === "if" ? (
        <div className="space-y-1.5">
          <span className="text-sm font-medium">Condition</span>
          <ConditionBuilder value={step.if ?? ""} onChange={(expression) => set({ if: expression })} nodes={nodes} workflow={workflow} samples={samples} />
        </div>
      ) : null}

      {kind === "foreach" ? (
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-1.5">
            <span className="text-sm font-medium">List</span>
            <TemplateField expression className="font-mono" value={step.foreach ?? ""} onChange={(foreach) => set({ foreach })} nodes={nodes} placeholder="steps.find.output.items" />
          </div>
          <Label>
            Each item is called
            <Input value={step.item ?? "item"} onChange={(e) => set({ item: e.target.value })} />
          </Label>
        </div>
      ) : null}

      {kind === "workflow" ? (
        <>
          <Label>
            Workflow
            <NativeSelect value={step.workflow} onChange={(e) => set({ workflow: e.target.value })}>
              <option value="">Choose…</option>
              {choices.workflows.map((w) => (
                <option key={w} value={w}>
                  {w}
                </option>
              ))}
            </NativeSelect>
          </Label>
          <JsonField label="Its inputs" value={step.inputs ?? {}} onChange={(inputs) => set({ inputs })} hint="Values may be templates, e.g. {{ steps.a.output }}." />
        </>
      ) : null}

      {kind !== "if" && kind !== "foreach" ? (
        <details className="rounded-md border p-3 text-sm">
          <summary className="cursor-pointer font-medium">When it fails</summary>
          <div className="mt-3 grid gap-3 sm:grid-cols-3">
            <Label>
              Tries again
              <Input type="number" min={0} max={5} value={step.retry ?? 0} onChange={(e) => set({ retry: Number(e.target.value) })} />
            </Label>
            <Label>
              Time limit (s)
              <Input type="number" min={1} value={step.timeout_seconds ?? ""} onChange={(e) => set({ timeout_seconds: e.target.value ? Number(e.target.value) : undefined })} />
            </Label>
            <Label>
              Then
              <NativeSelect value={step.on_error ?? "fail"} onChange={(e) => set({ on_error: e.target.value as "fail" | "continue" })}>
                <option value="fail">the run fails</option>
                <option value="continue">go on without it</option>
              </NativeSelect>
            </Label>
          </div>
        </details>
      ) : null}

      {kind !== "workflow" ? (
        <div className="space-y-2 rounded-md border bg-muted/30 p-3 text-sm">
          <div className="flex items-center gap-2">
            <span className="font-medium">Example</span>
            <span className="flex-1" />
            <Button type="button" size="sm" variant="outline" disabled={!ctx.onTest || ctx.testing} onClick={() => ctx.onTest?.()}>
              {ctx.testing ? <Loader2 className="animate-spin" /> : <FlaskConical />} Test this step
            </Button>
          </div>
          {kind === "send_message" || kind === "webhook" ? (
            <Hint>A test really {kind === "webhook" ? "posts" : "sends"} it, with the usual approvals.</Hint>
          ) : kind === "approve" ? (
            <Hint>A test asks nobody: its first answer stands in.</Hint>
          ) : null}
          {!ctx.onTest ? <Hint>Give the workflow a name in Settings to test its steps.</Hint> : null}
          {ctx.testError ? <p className="break-words text-destructive">{ctx.testError}</p> : null}
          {sample ? (
            <>
              <Hint>
                From {sample.source === "test" ? "a test" : "the last run"}, {when(sample.at)}. Later steps pick from it.
              </Hint>
              <pre className="max-h-48 overflow-auto whitespace-pre-wrap rounded bg-background p-2 text-xs">{shown(sample.output)}</pre>
            </>
          ) : !ctx.testError ? (
            <Hint>No example yet. Test the step (it uses the examples of the steps before it and the example inputs in Settings).</Hint>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
