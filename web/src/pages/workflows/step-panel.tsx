import { ChevronDown, ChevronUp, FlaskConical, Loader2, Trash2 } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { Hint, Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
import { useLanguage, useT } from "@/i18n/i18n";
import { workflowsStepPanelMessages } from "@/i18n/messages/workflows-step-panel";
import type { WorkflowChoices, WorkflowDoc, WorkflowSamples, WorkflowStep } from "@/lib/api";
import { when } from "@/lib/utils";
import { AnswerFormat } from "./answer-format";
import { ConditionBuilder } from "./condition-builder";
import { TemplateField } from "./data-field";
import { dataFor } from "./data-paths";
import { KIND_ICON } from "./workflow-canvas";
import { kindLabel, kindOf } from "./steps";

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
  const t = useT(workflowsStepPanelMessages);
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
      {problem ? <span className="text-xs text-destructive">{t("notJson", { problem })}</span> : hint ? <Hint>{hint}</Hint> : null}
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
  const t = useT(workflowsStepPanelMessages);
  const lang = useLanguage();
  const { choices, takenIds, workflow, samples } = ctx;
  const kind = kindOf(step);
  const Icon = KIND_ICON[kind];
  const set = (patch: Partial<WorkflowStep>) => onChange(tidy({ ...step, ...patch }, kind));
  const [id, setId] = useState(step.id);
  useEffect(() => setId(step.id), [step.id]);
  // The language is a dependency: the previews in the data tree are worded in it.
  const nodes = useMemo(() => dataFor(workflow, samples, step.id), [workflow, samples, step.id, lang]);
  const idProblem =
    id === step.id ? null : !/^[A-Za-z_][A-Za-z0-9_]*$/.test(id) ? t("idChars") : takenIds.has(id) ? t("idTaken") : null;
  const destination = choices.webhooks.find((w) => w.id === step.webhook);
  const message = step.send_message ?? { to: "", via: "", text: "" };
  const sample = samples?.steps[step.id];
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        <Icon className="size-4" />
        <span className="font-medium">{t("stepTitle", { kind: kindLabel(kind) })}</span>
        <span className="flex-1" />
        <Button size="icon" variant="ghost" onClick={() => onMove(-1)} aria-label={t("moveUp")} title={t("moveUp")}>
          <ChevronUp />
        </Button>
        <Button size="icon" variant="ghost" onClick={() => onMove(1)} aria-label={t("moveDown")} title={t("moveDown")}>
          <ChevronDown />
        </Button>
        <Button size="icon" variant="ghost" className="text-destructive" onClick={onRemove} aria-label={t("deleteStep")} title={t("deleteStep")}>
          <Trash2 />
        </Button>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <Label>
          {t("id")}
          <Input value={id} onChange={(e) => setId(e.target.value)} onBlur={() => !idProblem && id !== step.id && onRename(id)} />
          {idProblem ? <span className="text-xs text-destructive">{idProblem}</span> : <Hint>{t("idHint", { id: step.id })}</Hint>}
        </Label>
        <Label>
          {t("title")}
          <Input value={step.title ?? ""} onChange={(e) => set({ title: e.target.value })} placeholder={step.id} />
        </Label>
      </div>

      {kind === "agent" ? (
        <>
          <Label>
            {t("agent")}
            <NativeSelect value={step.agent} onChange={(e) => set({ agent: e.target.value })}>
              {[...new Set(["orchestrator", ...choices.agents.map((a) => a.id), step.agent ?? ""])].filter(Boolean).map((a) => (
                <option key={a} value={a}>
                  {a}
                </option>
              ))}
            </NativeSelect>
          </Label>
          <div className="space-y-1.5">
            <span className="text-sm font-medium">{t("task")}</span>
            <TemplateField multiline rows={5} value={step.prompt ?? ""} onChange={(prompt) => set({ prompt })} nodes={nodes} />
          </div>
          <div className="space-y-1.5">
            <span className="text-sm font-medium">{t("data")}</span>
            <TemplateField multiline rows={2} value={step.data ?? ""} onChange={(data) => set({ data })} nodes={nodes} placeholder={t("dataPlaceholder")} />
            <Hint>{t("dataHint")}</Hint>
          </div>
          <AnswerFormat schema={step.output_schema} sample={sample?.output} onChange={(output_schema) => set({ output_schema })} onBranch={ctx.onBranch} />
        </>
      ) : null}

      {kind === "webhook" ? (
        <>
          <Label>
            {t("destination")}
            <NativeSelect value={step.webhook} onChange={(e) => set({ webhook: e.target.value })}>
              <option value="">{t("choose")}</option>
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
          {!destination ? <JsonField label={t("fields")} value={step.fields} onChange={(fields) => set({ fields })} /> : null}
          <Hint>{t("destinationHint")}</Hint>
        </>
      ) : null}

      {kind === "send_message" ? (
        <>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <span className="text-sm font-medium">{t("to")}</span>
              <TemplateField value={message.to} onChange={(to) => set({ send_message: { ...message, to } })} nodes={nodes} placeholder={t("toPlaceholder")} />
            </div>
            <Label>
              {t("via")}
              <NativeSelect value={message.via ?? ""} onChange={(e) => set({ send_message: { ...message, via: e.target.value || null } })}>
                <option value="">{t("viaRecipient")}</option>
                {[...new Set([...choices.channels, message.via ?? ""])].filter(Boolean).map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </NativeSelect>
            </Label>
          </div>
          <div className="space-y-1.5">
            <span className="text-sm font-medium">{t("text")}</span>
            <TemplateField multiline value={message.text} onChange={(text) => set({ send_message: { ...message, text } })} nodes={nodes} />
            <Hint>{t("recipientHint")}</Hint>
          </div>
          {message.via === "mail" ? (
            <div className="space-y-1.5">
              <span className="text-sm font-medium">{t("subject")}</span>
              <TemplateField value={message.subject ?? ""} onChange={(subject) => set({ send_message: { ...message, subject: subject || undefined } })} nodes={nodes} />
            </div>
          ) : null}
        </>
      ) : null}

      {kind === "approve" ? (
        <>
          <div className="space-y-1.5">
            <span className="text-sm font-medium">{t("question")}</span>
            <TemplateField multiline rows={3} value={step.approve ?? ""} onChange={(approve) => set({ approve })} nodes={nodes} />
            <Hint>{t("questionHint")}</Hint>
          </div>
          <Label>
            {t("answers")}
            <LinesField value={step.options ?? []} onChange={(options) => set({ options })} />
            <Hint>{t("answersHint")}</Hint>
          </Label>
        </>
      ) : null}

      {kind === "if" ? (
        <div className="space-y-1.5">
          <span className="text-sm font-medium">{t("condition")}</span>
          <ConditionBuilder value={step.if ?? ""} onChange={(expression) => set({ if: expression })} nodes={nodes} workflow={workflow} samples={samples} />
        </div>
      ) : null}

      {kind === "foreach" ? (
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-1.5">
            <span className="text-sm font-medium">{t("list")}</span>
            <TemplateField expression className="font-mono" value={step.foreach ?? ""} onChange={(foreach) => set({ foreach })} nodes={nodes} placeholder="steps.find.output.items" />
          </div>
          <Label>
            {t("itemName")}
            <Input value={step.item ?? "item"} onChange={(e) => set({ item: e.target.value })} />
          </Label>
        </div>
      ) : null}

      {kind === "workflow" ? (
        <>
          <Label>
            {t("workflow")}
            <NativeSelect value={step.workflow} onChange={(e) => set({ workflow: e.target.value })}>
              <option value="">{t("choose")}</option>
              {choices.workflows.map((w) => (
                <option key={w} value={w}>
                  {w}
                </option>
              ))}
            </NativeSelect>
          </Label>
          <JsonField label={t("itsInputs")} value={step.inputs ?? {}} onChange={(inputs) => set({ inputs })} hint={t("itsInputsHint")} />
        </>
      ) : null}

      {kind !== "if" && kind !== "foreach" ? (
        <details className="rounded-md border p-3 text-sm">
          <summary className="cursor-pointer font-medium">{t("whenFails")}</summary>
          <div className="mt-3 grid gap-3 sm:grid-cols-3">
            <Label>
              {t("triesAgain")}
              <Input type="number" min={0} max={5} value={step.retry ?? 0} onChange={(e) => set({ retry: Number(e.target.value) })} />
            </Label>
            <Label>
              {t("timeLimit")}
              <Input type="number" min={1} value={step.timeout_seconds ?? ""} onChange={(e) => set({ timeout_seconds: e.target.value ? Number(e.target.value) : undefined })} />
            </Label>
            <Label>
              {t("then")}
              <NativeSelect value={step.on_error ?? "fail"} onChange={(e) => set({ on_error: e.target.value as "fail" | "continue" })}>
                <option value="fail">{t("runFails")}</option>
                <option value="continue">{t("goOn")}</option>
              </NativeSelect>
            </Label>
          </div>
        </details>
      ) : null}

      {kind !== "workflow" ? (
        <div className="space-y-2 rounded-md border bg-muted/30 p-3 text-sm">
          <div className="flex items-center gap-2">
            <span className="font-medium">{t("example")}</span>
            <span className="flex-1" />
            <Button type="button" size="sm" variant="outline" disabled={!ctx.onTest || ctx.testing} onClick={() => ctx.onTest?.()}>
              {ctx.testing ? <Loader2 className="animate-spin" /> : <FlaskConical />} {t("testStep")}
            </Button>
          </div>
          {kind === "send_message" || kind === "webhook" ? (
            <Hint>{kind === "webhook" ? t("testPosts") : t("testSends")}</Hint>
          ) : kind === "approve" ? (
            <Hint>{t("testApprove")}</Hint>
          ) : null}
          {!ctx.onTest ? <Hint>{t("nameToTest")}</Hint> : null}
          {ctx.testError ? <p className="break-words text-destructive">{ctx.testError}</p> : null}
          {sample ? (
            <>
              <Hint>{t(sample.source === "test" ? "fromTest" : "fromLastRun", { when: when(sample.at) })}</Hint>
              <pre className="max-h-48 overflow-auto whitespace-pre-wrap rounded bg-background p-2 text-xs">{shown(sample.output)}</pre>
            </>
          ) : !ctx.testError ? (
            <Hint>{t("noExample")}</Hint>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
