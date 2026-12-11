import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ArrowLeft, LayoutGrid, Play, Plus, Trash2 } from "lucide-react";
import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { AudiencePicker } from "@/components/audience-picker";
import { ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { SaveBar } from "@/components/save-bar";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CheckRow } from "@/components/ui/checkbox";
import { Hint, Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  api,
  type StepKind,
  type WorkflowCheck,
  type WorkflowChoices,
  type WorkflowDoc,
  type WorkflowIssue,
  type WorkflowSamples,
  type WorkflowsData,
} from "@/lib/api";
import { prune, SettingsFields } from "@/components/schema-form";
import { useConfirm } from "@/lib/confirm";
import { goSaved, href } from "@/lib/router";
import { RunDialog } from "./run-dialog";
import { StepPanel } from "./step-panel";
import { TemplateField } from "./data-field";
import { dataFor } from "./data-paths";
import { RenameButton } from "@/components/rename-button";
import {
  insertAfter,
  addLoose,
  blankWorkflow,
  connect,
  connectionProblem,
  disconnect,
  findStep,
  freshId,
  ids,
  moveStep,
  newStep,
  removeStep,
  replaceStep,
} from "./steps";
import { StepPalette, WorkflowCanvas } from "./workflow-canvas";
import { RunList } from "./workflows-page";

const CodeEditor = lazy(() => import("@/components/code-editor"));

type View = "canvas" | "yaml" | "settings" | "runs";

const NO_CHOICES: WorkflowChoices = { agents: [], webhooks: [], workflows: [], channels: [], groups: [] };

/** One workflow: its steps on a canvas or as YAML (two views of the same thing),
 * its settings and its runs. Only `manage_workflows` edits; everyone it is
 * available to sees it and runs it. */
export function WorkflowEditor({ name, data }: { name: string; data: WorkflowsData }) {
  const isNew = name === "new";
  const { data: loaded, isLoading, error } = useQuery({
    queryKey: ["workflow", name],
    queryFn: () => api<{ workflow: WorkflowDoc; yaml: string; may_run: boolean }>("GET", `/api/workflows/${encodeURIComponent(name)}`),
    enabled: !isNew,
  });
  if (!isNew && isLoading) return <Loading />;
  if (!isNew && (error || !loaded)) return <ErrorBox error={error} />;
  return (
    <Editor
      initial={loaded?.workflow ?? blankWorkflow("")}
      isNew={isNew}
      mayEdit={data.may_edit}
      mayRun={loaded?.may_run ?? false}
      choices={data.choices ?? NO_CHOICES}
    />
  );
}

function Editor({
  initial,
  isNew,
  mayEdit,
  mayRun,
  choices,
}: {
  initial: WorkflowDoc;
  isNew: boolean;
  mayEdit: boolean;
  mayRun: boolean;
  choices: WorkflowChoices;
}) {
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const [saved, setSaved] = useState(initial);
  const [workflow, setWorkflow] = useState(initial);
  const [view, setView] = useState<View>("canvas");
  const [selected, setSelected] = useState<string | null>(null);
  const [yamlText, setYamlText] = useState("");
  const [yamlDirty, setYamlDirty] = useState(false);
  const [issues, setIssues] = useState<WorkflowIssue[]>([]);
  const [running, setRunning] = useState(false);
  const dirty = isNew || yamlDirty || JSON.stringify(workflow) !== JSON.stringify(saved);
  const draft = { ...workflow, id: workflow.id || "draft" };

  // What the server makes of it, a moment after each change.
  useEffect(() => {
    if (!mayEdit) return;
    const timer = setTimeout(() => {
      api<WorkflowCheck>("POST", "/api/workflows/check", { workflow: draft })
        .then((r) => setIssues(r.issues ?? []))
        .catch((e: Error) => setIssues([{ step: null, message: e.message }]));
    }, 600);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [workflow, mayEdit]);

  const switchView = async (next: View) => {
    if (view === "yaml" && yamlDirty) {
      const r = await api<WorkflowCheck>("POST", "/api/workflows/check", { yaml: yamlText });
      if (!r.workflow) {
        toast.error(r.problems.join("; "));
        return;
      }
      setWorkflow({ ...r.workflow, id: workflow.id });
      setYamlDirty(false);
    }
    if (next === "yaml") {
      const r = await api<WorkflowCheck>("POST", "/api/workflows/check", { workflow: draft });
      setYamlText(r.yaml ?? "");
      setYamlDirty(false);
    }
    setView(next);
  };

  const save = useMutation({
    mutationFn: async () => {
      let doc = workflow;
      if (yamlDirty) {
        const r = await api<WorkflowCheck>("POST", "/api/workflows/check", { yaml: yamlText });
        if (!r.workflow) throw new Error(r.problems.join("; "));
        doc = { ...r.workflow, id: workflow.id };
      }
      if (!doc.id.trim()) throw new Error("Give the workflow a name (Settings).");
      if (isNew) await api("POST", "/api/workflows", { workflow: doc });
      else await api("PUT", `/api/workflows/${encodeURIComponent(doc.id)}`, { workflow: doc });
      return doc;
    },
    onSuccess: (doc) => {
      toast.success(isNew ? "Created." : "Saved.");
      setWorkflow(doc);
      setSaved(doc);
      setYamlDirty(false);
      void queryClient.invalidateQueries({ queryKey: ["workflows"] });
      void queryClient.invalidateQueries({ queryKey: ["workflow", doc.id] });
      if (isNew) goSaved("workflows", doc.id);
    },
    onError: (e) => toast.error(e.message),
  });

  const remove = useMutation({
    mutationFn: () => api("DELETE", `/api/workflows/${encodeURIComponent(workflow.id)}`),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["workflows"] });
      goSaved("workflows");
    },
    onError: (e) => toast.error(e.message),
  });

  const step = selected ? findStep(workflow, selected) : null;
  const taken = useMemo(() => ids(workflow), [workflow]);
  const named = /^[a-z0-9][a-z0-9_-]{0,63}$/.test(workflow.id);
  const samplesPath = `/api/workflows/${encodeURIComponent(workflow.id)}/samples`;
  const { data: samples } = useQuery({
    queryKey: ["workflow-samples", workflow.id],
    queryFn: () => api<WorkflowSamples>("GET", samplesPath),
    enabled: mayEdit && named,
  });
  const [testError, setTestError] = useState<string | null>(null);
  useEffect(() => setTestError(null), [selected]);
  const test = useMutation({
    mutationFn: (stepId: string) =>
      api<{ ok: boolean; output?: unknown; error?: string }>("POST", `/api/workflows/${encodeURIComponent(workflow.id)}/test`, {
        workflow: draft,
        step: stepId,
      }),
    onSuccess: (r) => {
      setTestError(r.ok ? null : (r.error ?? "The test failed."));
      void queryClient.invalidateQueries({ queryKey: ["workflow-samples", workflow.id] });
    },
    onError: (e) => setTestError(e.message),
  });
  /** An If right after an agent step, going by its answer: then for the first
   * choice, else for the others. */
  const branch = (stepId: string, choices: string[]) => {
    const made = { id: freshId(workflow, `${stepId}_is`), title: `${stepId} is ${choices[0]}`, if: `steps.${stepId}.output == '${choices[0].replace(/'/g, "\\'")}'`, then: [], else: [] };
    setWorkflow(insertAfter(workflow, stepId, made));
    setSelected(made.id);
  };
  const defaults = { agent: choices.agents[0]?.id, webhook: choices.webhooks[0]?.id, channel: choices.channels[0], workflow: choices.workflows[0] };
  const byStep = useMemo(() => {
    const out: Record<string, string[]> = {};
    for (const issue of issues) if (issue.step) (out[issue.step] ??= []).push(issue.message);
    return out;
  }, [issues]);
  /** A new step, not connected yet: where it was dropped, or beside the flow. */
  const add = (kind: StepKind, at?: { x: number; y: number }) => {
    const made = newStep(kind, freshId(workflow, kind), defaults);
    const added = addLoose(workflow, made);
    setWorkflow(at ? { ...added, layout: { ...(added.layout ?? {}), [made.id]: [at.x, at.y] } } : added);
    setSelected(made.id);
  };
  const loose = (workflow.unconnected ?? []).reduce((n, chain) => n + chain.length, 0);

  return (
    <Page className="max-w-[1600px]">
      <PageHeader
        title={
          <span className="inline-flex items-center gap-2">
            <a href={href("workflows")} aria-label="Back to the workflows" className="text-muted-foreground hover:text-foreground">
              <ArrowLeft className="size-5" />
            </a>
            {isNew ? "New workflow" : workflow.id}
          </span>
        }
        description={workflow.description || undefined}
        actions={
          !isNew && mayRun ? (
            <Button variant="outline" onClick={() => setRunning(true)} disabled={dirty}>
              <Play /> Run
            </Button>
          ) : null
        }
      />
      <div className="mb-4 flex items-center gap-3">
        <Tabs value={view} onValueChange={(v) => void switchView(v as View)}>
          <TabsList>
            <TabsTrigger value="canvas">Canvas</TabsTrigger>
            <TabsTrigger value="yaml">YAML</TabsTrigger>
            <TabsTrigger value="settings">Settings</TabsTrigger>
            {!isNew ? <TabsTrigger value="runs">Runs</TabsTrigger> : null}
          </TabsList>
        </Tabs>
        {mayEdit && issues.length ? <IssuesBadge issues={issues} onPick={setSelected} /> : null}
      </div>

      {view === "canvas" ? (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_380px]">
          <div className="min-w-0 space-y-2">
            {mayEdit ? (
              <>
                <div className="flex flex-wrap items-center gap-2">
                  <StepPalette onAdd={(kind) => add(kind)} />
                  <span className="flex-1" />
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => setWorkflow((w) => ({ ...w, layout: {} }))}
                    title="Forget where steps were dragged to and lay them out again"
                  >
                    <LayoutGrid /> Tidy up
                  </Button>
                </div>
                <p className="text-xs text-muted-foreground">
                  Drag a kind of step onto the canvas, then drag from a step's dot to another step to connect them (or
                  click the dot, then the step). Click a connection to cut it. Delete removes the selected step or
                  connection. {loose ? <b>{loose} step{loose === 1 ? " is" : "s are"} not connected and do not run.</b> : null}
                </p>
              </>
            ) : null}
            <WorkflowCanvas
              steps={workflow.steps}
              unconnected={workflow.unconnected}
              layout={workflow.layout}
              problems={byStep}
              selected={selected}
              onSelect={setSelected}
              edit={
                mayEdit
                  ? {
                      onLayout: (layout) => setWorkflow((w) => ({ ...w, layout })),
                      onConnect: (source, handle, target) => setWorkflow((w) => connect(w, source, handle, target)),
                      problem: (source, target) => connectionProblem(workflow, source, target),
                      onDisconnect: (target) => setWorkflow((w) => disconnect(w, target)),
                      onDelete: (gone) => {
                        setWorkflow((w) => gone.reduce((acc, id) => removeStep(acc, id), w));
                        setSelected(null);
                      },
                      onAdd: add,
                    }
                  : undefined
              }
            />
          </div>
          <Card className="h-fit min-w-0 p-4 xl:sticky xl:top-4">
            {step && mayEdit ? (
              <StepPanel
                key={step.id}
                step={step}
                ctx={{
                  workflow,
                  choices,
                  takenIds: taken,
                  samples,
                  onTest: named ? () => test.mutate(step.id) : null,
                  testing: test.isPending,
                  testError,
                  onBranch: (options) => branch(step.id, options),
                }}
                onChange={(next) => setWorkflow(replaceStep(workflow, step.id, next))}
                onRename={(id) => {
                  const renamed = replaceStep(workflow, step.id, { ...step, id });
                  const { [step.id]: place, ...layout } = renamed.layout ?? {};
                  setWorkflow({ ...renamed, layout: place ? { ...layout, [id]: place } : layout });
                  setSelected(id);
                }}
                onMove={(by) => setWorkflow(moveStep(workflow, step.id, by))}
                onRemove={() => {
                  setWorkflow(removeStep(workflow, step.id));
                  setSelected(null);
                }}
              />
            ) : step ? (
              <pre className="overflow-x-auto text-xs">{JSON.stringify(step, null, 2)}</pre>
            ) : (
              <div className="space-y-2 text-sm text-muted-foreground">
                <p>Click a step to {mayEdit ? "edit" : "see"} it.</p>
                {mayEdit ? (
                  <p>
                    A step has one way in (the dot on top) and one way on (the dot below). An <b>If</b> step has two, then
                    and else; a <b>For each</b> step one for each item. Their dot on the right leads to the step after the
                    whole block.
                  </p>
                ) : null}
              </div>
            )}
          </Card>
        </div>
      ) : null}

      {view === "yaml" ? (
        <div className="h-[65vh] overflow-hidden rounded-xl border">
          <Suspense fallback={<Loading />}>
            <CodeEditor
              path={`${workflow.id || "draft"}.yaml`}
              value={yamlText}
              readOnly={!mayEdit}
              onChange={(text) => {
                setYamlText(text);
                setYamlDirty(true);
              }}
            />
          </Suspense>
        </div>
      ) : null}

      {view === "settings" ? (
        <SettingsView
          workflow={workflow}
          isNew={isNew}
          mayEdit={mayEdit}
          choices={choices}
          onChange={setWorkflow}
          samples={samples}
          dirty={dirty}
          onSampleInputs={
            named
              ? async (inputs) => {
                  await api("PUT", `${samplesPath}/inputs`, { inputs });
                  void queryClient.invalidateQueries({ queryKey: ["workflow-samples", workflow.id] });
                  toast.success("Example inputs kept.");
                }
              : null
          }
        />
      ) : null}

      {view === "runs" && !isNew ? <RunList workflow={workflow.id} /> : null}

      {mayEdit ? (
        <SaveBar
          dirty={dirty}
          busy={save.isPending}
          label={isNew ? "Create" : "Save"}
          onSave={() => save.mutate()}
          onDiscard={
            isNew
              ? undefined
              : () => {
                  setWorkflow(saved);
                  setYamlDirty(false);
                  if (view === "yaml") void switchView("canvas");
                }
          }
          note="Saved. Each save is a commit in the configuration repository."
        >
          {!isNew ? (
            <Button
              type="button"
              variant="ghost"
              className="text-destructive"
              onClick={async () => {
                if (await confirm({ title: `Delete ${workflow.id}?`, body: "Its runs stay in the list until they expire.", action: "Delete", destructive: true }))
                  remove.mutate();
              }}
            >
              <Trash2 /> Delete
            </Button>
          ) : null}
        </SaveBar>
      ) : null}
      {running ? <RunDialog workflow={workflow.id} inputs={workflow.inputs} open onOpenChange={setRunning} /> : null}
    </Page>
  );
}

const INPUT_TYPES = ["string", "number", "integer", "boolean", "array", "object"] as const;

function SettingsView({
  workflow,
  isNew,
  mayEdit,
  choices,
  onChange,
  samples,
  onSampleInputs,
  dirty,
}: {
  workflow: WorkflowDoc;
  isNew: boolean;
  mayEdit: boolean;
  choices: WorkflowChoices;
  onChange: (w: WorkflowDoc) => void;
  samples?: WorkflowSamples;
  onSampleInputs: ((inputs: Record<string, unknown>) => Promise<void>) | null;
  dirty: boolean;
}) {
  const nodes = useMemo(() => dataFor(workflow, samples, null), [workflow, samples]);
  const [example, setExample] = useState<Record<string, unknown>>(samples?.inputs ?? {});
  useEffect(() => setExample(samples?.inputs ?? {}), [samples?.inputs]);
  const set = (patch: Partial<WorkflowDoc>) => onChange({ ...workflow, ...patch });
  const properties = (workflow.inputs.properties ?? {}) as Record<string, { type?: string; description?: string }>;
  const required = new Set<string>(workflow.inputs.required ?? []);
  const setInputs = (props: Record<string, { type?: string; description?: string }>, req: Set<string>) =>
    set({
      inputs: {
        ...workflow.inputs,
        type: "object",
        properties: props,
        ...(req.size ? { required: [...req].filter((r) => r in props) } : { required: undefined }),
      },
    });
  const [newInput, setNewInput] = useState("");
  return (
    <fieldset disabled={!mayEdit} className="grid gap-4 lg:grid-cols-2">
      <Card className="space-y-4 p-4">
        {isNew ? (
          <Label>
            Name
            <Input
              required
              value={workflow.id}
              onChange={(e) => set({ id: e.target.value.toLowerCase().replace(/[^a-z0-9_-]/g, "-") })}
              placeholder="invoice-intake"
            />
            <Hint>Lower-case letters, digits, - and _.</Hint>
          </Label>
        ) : (
          <div className="space-y-1">
            <div className="text-sm font-medium">Name</div>
            <div className="flex items-center gap-2">
              <span className="font-mono text-sm">{workflow.id}</span>
              {mayEdit && !dirty ? <RenameButton kind="workflow" name={workflow.id} onRenamed={(name) => goSaved("workflows", name)} /> : null}
            </div>
            {mayEdit ? <Hint>{dirty ? "Save first to rename it." : "Renaming changes the triggers, workflows and runs that use it too."}</Hint> : null}
          </div>
        )}
        <Label>
          Description
          <Textarea rows={3} value={workflow.description} onChange={(e) => set({ description: e.target.value })} />
          <Hint>What it does; agents read it to decide when to start it.</Hint>
        </Label>
        <div className="space-y-1.5">
          <span className="text-sm font-medium">Result</span>
          <TemplateField
            className="font-mono"
            value={workflow.output ?? ""}
            onChange={(output) => set({ output: output || null })}
            nodes={nodes}
            placeholder="the last step's output"
          />
          <Hint>What a run answers: pick a step's output with "data", e.g. {"{{ steps.summary.output }}"}.</Hint>
        </div>
        <Label>
          When an agent starts it
          <NativeSelect value={workflow.approval} onChange={(e) => set({ approval: e.target.value as WorkflowDoc["approval"] })}>
            <option value="ask">ask first</option>
            <option value="allow">start without asking</option>
            <option value="deny">agents may not start it</option>
          </NativeSelect>
        </Label>
        <label className="flex items-center gap-3 text-sm font-medium">
          <Switch checked={workflow.enabled} onCheckedChange={(enabled) => set({ enabled })} /> Enabled
        </label>
      </Card>
      <div className="space-y-4">
        <Card className="space-y-3 p-4">
          <div className="font-medium">Who may run it</div>
          <AudiencePicker
            value={workflow.available_to.length ? workflow.available_to : null}
            onChange={(v) => set({ available_to: v ?? [] })}
            what="this workflow"
            groups={choices.groups}
          />
        </Card>
        <Card className="space-y-3 p-4">
          <div className="font-medium">Inputs</div>
          <Hint>What a start gives, read as {"{{ inputs.<name> }}"}. A webhook's JSON fields arrive here too.</Hint>
          {Object.entries(properties).map(([key, spec]) => (
            <div key={key} className="grid grid-cols-[1fr_7rem_auto] items-end gap-2">
              <Label>
                {key}
                <Input
                  value={spec.description ?? ""}
                  placeholder="description"
                  onChange={(e) => setInputs({ ...properties, [key]: { ...spec, description: e.target.value || undefined } }, required)}
                />
              </Label>
              <NativeSelect value={spec.type ?? "string"} onChange={(e) => setInputs({ ...properties, [key]: { ...spec, type: e.target.value } }, required)}>
                {INPUT_TYPES.map((t) => (
                  <option key={t}>{t}</option>
                ))}
              </NativeSelect>
              <div className="flex items-center gap-1">
                <CheckRow
                  label="required"
                  checked={required.has(key)}
                  onChange={(on) => {
                    const next = new Set(required);
                    if (on) next.add(key);
                    else next.delete(key);
                    setInputs(properties, next);
                  }}
                />
                <Button
                  type="button"
                  size="icon"
                  variant="ghost"
                  aria-label={`Remove ${key}`}
                  onClick={() => {
                    const { [key]: _gone, ...rest } = properties;
                    setInputs(rest, required);
                  }}
                >
                  <Trash2 />
                </Button>
              </div>
            </div>
          ))}
          <div className="flex gap-2">
            <Input value={newInput} onChange={(e) => setNewInput(e.target.value.replace(/[^A-Za-z0-9_]/g, "_"))} placeholder="new input name" />
            <Button
              type="button"
              variant="outline"
              disabled={!newInput || newInput in properties}
              onClick={() => {
                setInputs({ ...properties, [newInput]: { type: "string" } }, required);
                setNewInput("");
              }}
            >
              <Plus /> Add
            </Button>
          </div>
        </Card>
        {Object.keys(properties).length ? (
          <Card className="space-y-3 p-4">
            <div className="font-medium">Example inputs</div>
            <Hint>What a step test uses as inputs. Not saved with the workflow, only kept for editing.</Hint>
            <SettingsFields schema={workflow.inputs} values={example} onChange={setExample} />
            <Button type="button" variant="outline" disabled={!onSampleInputs} onClick={() => void onSampleInputs?.(prune(example))}>
              Keep as example
            </Button>
          </Card>
        ) : null}
      </div>
    </fieldset>
  );
}

/** How many things keep the workflow from being saved, listed on hovering: a step's
 * own also show on its block. */
function IssuesBadge({ issues, onPick }: { issues: WorkflowIssue[]; onPick: (step: string) => void }) {
  return (
    <div className="group/issues relative">
      <span className="flex cursor-default items-center gap-1.5 rounded-md border border-destructive/40 px-2 py-1 text-xs text-destructive">
        <AlertTriangle className="size-3.5" /> {issues.length} to fix before saving
      </span>
      <div className="absolute top-full left-0 z-30 hidden w-96 max-w-[80vw] pt-1 group-hover/issues:block">
        <ul className="space-y-1 rounded-md border bg-popover p-2 text-xs text-popover-foreground shadow-md">
          {issues.map((issue, i) => (
            <li key={i} className="break-words">
              {issue.step ? (
                <button type="button" className="mr-1 font-mono font-medium hover:underline" onClick={() => onPick(issue.step!)}>
                  {issue.step}
                </button>
              ) : null}
              {issue.message}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
