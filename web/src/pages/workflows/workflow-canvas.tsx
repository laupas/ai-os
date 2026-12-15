import "@xyflow/react/dist/style.css";
import {
  Background,
  BaseEdge,
  Controls,
  EdgeChangeset,
  EdgeLabelRenderer,
  getSmoothStepPath,
  Handle,
  MarkerType,
  NodeChangeset,
  Position,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type Connection,
  type Edge,
  type EdgeProps,
  type Node,
  type NodeProps,
  type ReactFlowInstance,
} from "@xyflow/react";
import { AlertTriangle, Bot, Loader2, Play, Repeat, Send, ShieldQuestion, Split, Webhook, Workflow, X, type LucideIcon } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type DragEvent } from "react";
import { useLanguage, useT } from "@/i18n/i18n";
import { workflowsWorkflowCanvasMessages } from "@/i18n/messages/workflows-workflow-canvas";
import type { StepKind, StepStatus, WorkflowStep } from "@/lib/api";
import { cn } from "@/lib/utils";
import { stepStatusLabel } from "./run-status-badge";
import { kindLabel, KINDS, START, branchesOf, descendants, kindOf, summary, walk, type Handle as StepHandle } from "./steps";

const W = 260;
const H = 76;
const GAP_Y = 56;
const GAP_X = 48;
const INDENT = 32;
const PAD = 18;
const MIN_READABLE_ZOOM = 0.65;
const DRAG_TYPE = "application/aios-step";

export const KIND_ICON: Record<StepKind, LucideIcon> = {
  agent: Bot,
  webhook: Webhook,
  send_message: Send,
  approve: ShieldQuestion,
  if: Split,
  foreach: Repeat,
  workflow: Workflow,
};

/** How a step did in a run: its status, and for a step inside a loop how many of
 * its runs are done. */
export interface StepState {
  status: StepStatus;
  done: number;
  total: number;
}

type Point = { x: number; y: number };

interface StepData extends Record<string, unknown> {
  step: WorkflowStep;
  state?: StepState;
  chosen: boolean;
  /** What is wrong with the step, shown on hovering its warning sign. */
  problems: string[];
  loose: boolean;
  editable: boolean;
}

interface EdgeData extends Record<string, unknown> {
  onCut?: () => void;
}

const STATUS_RING: Record<StepStatus, string> = {
  running: "ring-2 ring-primary",
  waiting: "ring-2 ring-warning",
  done: "ring-2 ring-success",
  failed: "ring-2 ring-destructive",
};

const handleClass = "!size-3 !border-2 !border-background !bg-muted-foreground hover:!bg-primary";

/** A source handle with its name beside it, so it is clear where a connection goes. */
function Out({ id, position, left, label }: { id: StepHandle; position: Position; left?: string; label?: string }) {
  return (
    <>
      <Handle id={id} type="source" position={position} className={handleClass} style={left ? { left } : undefined} />
      {label ? (
        <span
          className="pointer-events-none absolute text-[10px] text-muted-foreground"
          style={position === Position.Right ? { right: -38, top: "50%", transform: "translateY(-120%)" } : { left, bottom: -17, transform: "translateX(-50%)" }}
        >
          {label}
        </span>
      ) : null}
    </>
  );
}

function StepNode({ data }: NodeProps<Node<StepData>>) {
  const t = useT(workflowsWorkflowCanvasMessages);
  const kind = kindOf(data.step);
  const Icon = KIND_ICON[kind];
  const state = data.state;
  return (
    <div
      className={cn(
        "relative flex w-[260px] flex-col gap-1 rounded-lg border bg-card px-3 py-2 text-left shadow-sm",
        data.editable ? "cursor-grab active:cursor-grabbing" : "cursor-pointer",
        data.loose && "border-dashed opacity-75",
        state ? STATUS_RING[state.status] : null,
        data.problems.length > 0 && "border-destructive",
        data.chosen && "border-primary ring-2 ring-primary/30",
      )}
      style={{ height: H }}
    >
      <Handle id="in" type="target" position={Position.Top} className={handleClass} />
      <div className="flex items-center gap-2 text-xs text-muted-foreground">
        <Icon className="size-3.5" />
        <span>{kindLabel(kind)}</span>
        {data.loose ? <span className="rounded bg-muted px-1 text-[10px]">{t("notConnected")}</span> : null}
        <span className="ml-auto flex items-center gap-1">
          {state?.status === "running" ? <Loader2 className="size-3 animate-spin" /> : null}
          {state && state.total > 1 ? `${state.done}/${state.total}` : state ? stepStatusLabel(state.status) : null}
        </span>
      </div>
      {data.problems.length ? (
        <div className="group/problem absolute -top-2.5 -right-2.5 z-10">
          <span className="flex size-5 items-center justify-center rounded-full bg-destructive text-white shadow">
            <AlertTriangle className="size-3" />
          </span>
          <div className="pointer-events-none absolute right-0 bottom-6 hidden w-64 rounded-md border bg-popover p-2 text-xs text-popover-foreground shadow-md group-hover/problem:block">
            {data.problems.map((p) => (
              <p key={p} className="break-words">
                {p}
              </p>
            ))}
          </div>
        </div>
      ) : null}
      <div className="truncate text-sm font-medium">{data.step.title || data.step.id}</div>
      <div className="truncate text-xs text-muted-foreground">{summary(data.step) || " "}</div>
      {kind === "if" ? (
        <>
          <Out id="then" position={Position.Bottom} left="30%" label={t("then")} />
          <Out id="else" position={Position.Bottom} left="70%" label={t("else")} />
          <Out id="after" position={Position.Right} label={t("after")} />
        </>
      ) : kind === "foreach" ? (
        <>
          <Out id="each" position={Position.Bottom} left="50%" label={t("each")} />
          <Out id="after" position={Position.Right} label={t("after")} />
        </>
      ) : (
        <Out id="next" position={Position.Bottom} />
      )}
    </div>
  );
}

function StartNode() {
  const t = useT(workflowsWorkflowCanvasMessages);
  return (
    <div className="flex items-center gap-1.5 rounded-full border bg-muted px-3 py-1 text-xs font-medium text-muted-foreground">
      <Play className="size-3" /> {t("start")}
      <Handle id="start" type="source" position={Position.Bottom} className={handleClass} />
    </div>
  );
}

function FrameNode({ data }: NodeProps<Node<{ label: string }>>) {
  return (
    <div className="pointer-events-none relative h-full w-full rounded-xl border border-dashed bg-muted/40">
      <span className="absolute -top-2.5 left-3 bg-background px-1 text-[11px] text-muted-foreground">{data.label}</span>
    </div>
  );
}

/** An edge that, once clicked, offers to cut it. */
function StepEdge({ id, sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition, markerEnd, selected, data }: EdgeProps<Edge<EdgeData>>) {
  const t = useT(workflowsWorkflowCanvasMessages);
  const [path, x, y] = getSmoothStepPath({ sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition });
  return (
    <>
      <BaseEdge id={id} path={path} markerEnd={markerEnd} interactionWidth={18} style={selected ? { stroke: "var(--color-primary)", strokeWidth: 2 } : undefined} />
      {selected && data?.onCut ? (
        <EdgeLabelRenderer>
          <button
            type="button"
            title={t("cut")}
            onClick={data.onCut}
            className="nodrag nopan absolute flex size-6 items-center justify-center rounded-full border bg-background text-destructive shadow-sm hover:bg-destructive/10"
            style={{ transform: `translate(-50%, -50%) translate(${x}px, ${y}px)`, pointerEvents: "all" }}
          >
            <X className="size-3.5" />
          </button>
        </EdgeLabelRenderer>
      ) : null}
    </>
  );
}

const NODE_TYPES = { step: StepNode, start: StartNode, frame: FrameNode };
const EDGE_TYPES = { step: StepEdge };

/** Where each step goes when nobody placed it: the flow top to bottom (an If's
 * branches side by side, a For each's steps indented in its frame), the
 * unconnected chains to its right. */
function autoLayout(steps: WorkflowStep[], unconnected: WorkflowStep[][]): Record<string, Point> {
  const at: Record<string, Point> = {};
  const list = (items: WorkflowStep[], x: number, y: number): { width: number; height: number } => {
    let top = y;
    let width = 0;
    for (const step of items) {
      const block = one(step, x, top);
      width = Math.max(width, block.width);
      top += block.height + GAP_Y;
    }
    return { width, height: items.length ? top - y - GAP_Y : 0 };
  };
  const one = (step: WorkflowStep, x: number, y: number): { width: number; height: number } => {
    at[step.id] = { x, y };
    const kind = kindOf(step);
    const below = y + H + GAP_Y;
    if (kind === "if") {
      const then = list(step.then ?? [], x, below);
      const otherwise = list(step.else ?? [], x + Math.max(then.width, W) + GAP_X, below);
      const inner = Math.max(then.height, otherwise.height);
      return { width: Math.max(then.width, W) + GAP_X + Math.max(otherwise.width, W), height: H + (inner ? GAP_Y + inner : 0) };
    }
    if (kind === "foreach") {
      const body = list(step.do ?? [], x + INDENT, below);
      return { width: Math.max(body.width, W) + INDENT * 2, height: H + GAP_Y + Math.max(body.height, H) + PAD };
    }
    return { width: W, height: H };
  };
  const flow = list(steps, 0, 0);
  let top = 0;
  const side = Math.max(flow.width, W) + GAP_X * 2;
  for (const chain of unconnected) top += list(chain, side, top).height + GAP_Y * 2;
  return at;
}

function edge(source: string, handle: StepHandle, target: string, onCut?: () => void): Edge<EdgeData> {
  return {
    id: `${source}:${handle}->${target}`,
    type: "step",
    source,
    sourceHandle: handle,
    target,
    targetHandle: "in",
    markerEnd: { type: MarkerType.ArrowClosed },
    data: { onCut },
  };
}

export interface CanvasProps {
  steps: WorkflowStep[];
  /** Steps not connected to the flow: chains, shown dashed, never run. */
  unconnected?: WorkflowStep[][];
  /** Positions placed by hand, by step id. */
  layout?: Record<string, number[]>;
  states?: Record<string, StepState>;
  /** What is wrong, by step id: those steps get a warning sign. */
  problems?: Record<string, string[]>;
  selected: string | null;
  onSelect: (id: string | null) => void;
  /** Without it the canvas is read-only (a run, or a user who may not edit). */
  edit?: {
    onLayout: (layout: Record<string, number[]>) => void;
    onConnect: (source: string, handle: StepHandle, target: string) => void;
    /** Why a connection would not work; null when it would. */
    problem: (source: string, target: string) => string | null;
    /** Cuts the connection into `target`. */
    onDisconnect: (target: string) => void;
    onDelete: (ids: string[]) => void;
    onAdd: (kind: StepKind, at?: Point) => void;
  };
  className?: string;
}

/** A workflow's steps on a canvas. Steps can be dragged (the position is kept in
 * the workflow's `layout`) and connected: a step has one way in and one way on
 * (an If two branches, a For each its loop), so a connection makes its target,
 * with the steps after it, follow the step it starts from. */
export function WorkflowCanvas(props: CanvasProps) {
  return (
    <ReactFlowProvider>
      <Canvas {...props} />
    </ReactFlowProvider>
  );
}

// Fixed empty values: a fresh [] or {} on every render would rebuild the nodes for ever.
const NONE: WorkflowStep[][] = [];
const NO_LAYOUT: Record<string, number[]> = {};
const NO_STATES: Record<string, StepState> = {};
const NO_PROBLEMS: Record<string, string[]> = {};
const NOTHING: string[] = [];

function Canvas({ steps, unconnected = NONE, layout = NO_LAYOUT, states = NO_STATES, problems = NO_PROBLEMS, selected, onSelect, edit, className }: CanvasProps) {
  const flow = useReactFlow();
  const t = useT(workflowsWorkflowCanvasMessages);
  // The nodes are rebuilt when the language changes: their labels and summaries are worded in it.
  const lang = useLanguage();
  const box = useRef<HTMLDivElement>(null);
  const editable = Boolean(edit);
  const editRef = useRef(edit);
  editRef.current = edit;

  const every = useMemo(() => [...walk(steps), ...unconnected.flatMap((c) => [...walk(c)])], [steps, unconnected]);
  const byId = useMemo(() => Object.fromEntries(every.map((s) => [s.id, s])), [every]);
  const inFlow = useMemo(() => new Set([...walk(steps)].map((s) => s.id)), [steps]);
  const placed = useMemo(() => {
    const auto = autoLayout(steps, unconnected);
    const at: Record<string, Point> = {};
    for (const step of every) {
      const saved = layout[step.id];
      at[step.id] = saved ? { x: saved[0], y: saved[1] } : auto[step.id];
    }
    return at;
  }, [every, steps, unconnected, layout]);

  const derivedNodes = useMemo(() => {
    const out: Node[] = [];
    for (const step of every) {
      if (kindOf(step) !== "foreach") continue;
      const inner = descendants(step).map((id) => placed[id]);
      const head = placed[step.id];
      const left = inner.length ? Math.min(...inner.map((p) => p.x)) - PAD : head.x + INDENT - PAD;
      const top = inner.length ? Math.min(...inner.map((p) => p.y)) - PAD : head.y + H + GAP_Y - PAD;
      const right = inner.length ? Math.max(...inner.map((p) => p.x)) + W + PAD : left + W + PAD * 2;
      const bottom = inner.length ? Math.max(...inner.map((p) => p.y)) + H + PAD : top + H + PAD * 2;
      out.push({
        id: `${step.id}::frame`,
        type: "frame",
        position: { x: left, y: top },
        data: { label: t("frame", { item: step.item ?? "item", step: step.id }) },
        style: { width: right - left, height: bottom - top },
        draggable: false,
        selectable: false,
        connectable: false,
        zIndex: 0,
      });
    }
    const first = steps[0] ? placed[steps[0].id] : { x: 0, y: 0 };
    out.push({
      id: START,
      type: "start",
      position: { x: first.x + W / 2 - 34, y: first.y - 64 },
      data: {},
      draggable: false,
      selectable: false,
      deletable: false,
      zIndex: 1,
    });
    for (const step of every) {
      out.push({
        id: step.id,
        type: "step",
        position: placed[step.id],
        data: {
          step,
          state: states[step.id],
          chosen: selected === step.id,
          problems: problems[step.id] ?? NOTHING,
          loose: !inFlow.has(step.id),
          editable,
        } satisfies StepData,
        selected: selected === step.id,
        draggable: editable,
        connectable: editable,
        deletable: editable,
        zIndex: 1,
      });
    }
    return out;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [every, steps, placed, states, selected, problems, inFlow, editable, lang]);

  const derivedEdges = useMemo(() => {
    const out: Edge<EdgeData>[] = [];
    const cut = (target: string) => (editable ? () => pinned(() => editRef.current?.onDisconnect(target)) : undefined);
    const list = (items: WorkflowStep[]) =>
      items.forEach((step, i) => {
        const kind = kindOf(step);
        const next = items[i + 1];
        if (next) out.push(edge(step.id, kind === "if" || kind === "foreach" ? "after" : "next", next.id, cut(next.id)));
        if (kind === "if") {
          if (step.then?.length) out.push(edge(step.id, "then", step.then[0].id, cut(step.then[0].id)));
          if (step.else?.length) out.push(edge(step.id, "else", step.else[0].id, cut(step.else[0].id)));
        }
        if (kind === "foreach" && step.do?.length) out.push(edge(step.id, "each", step.do[0].id, cut(step.do[0].id)));
        for (const branch of branchesOf(step)) list(step[branch] ?? []);
      });
    if (steps.length) out.push(edge(START, "start", steps[0].id, cut(steps[0].id)));
    list(steps);
    unconnected.forEach(list);
    return out;
  }, [steps, unconnected, editable]);

  // React Flow holds the nodes (with their measured size, which its handles need);
  // they are rebuilt from the workflow whenever it changes.
  const [nodes, setNodes] = useState<Node[]>(derivedNodes);
  const nodesRef = useRef(nodes);
  nodesRef.current = nodes;
  const [edges, setEdges] = useState<Edge[]>(derivedEdges);
  useEffect(() => {
    setNodes((previous) => {
      const old = new Map(previous.map((n) => [n.id, n]));
      return derivedNodes.map((n) => {
        const kept = old.get(n.id);
        return kept?.measured ? { ...n, measured: kept.measured } : n;
      });
    });
  }, [derivedNodes]);
  useEffect(() => {
    setEdges((previous) => {
      const chosen = new Set(previous.filter((e) => e.selected).map((e) => e.id));
      return derivedEdges.map((e) => (chosen.has(e.id) ? { ...e, selected: true } : e));
    });
  }, [derivedEdges]);

  // Steps moved by the current drag, saved into the layout when it ends.
  const moved = useRef<Set<string>>(new Set());
  const [dropped, setDropped] = useState(0);
  useEffect(() => {
    if (!dropped || !moved.current.size || !editRef.current) return;
    const saved = { ...layout };
    for (const node of nodes) if (moved.current.has(node.id)) saved[node.id] = [Math.round(node.position.x), Math.round(node.position.y)];
    moved.current = new Set();
    editRef.current.onLayout(saved);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dropped]);

  const onNodesChange = (changes: NodeChangeset<Node>) => {
    const kept = new NodeChangeset<Node>(changes.toArray().filter((c) => c.type !== "remove"));
    setNodes((current) => {
      const before = new Map(current.map((n) => [n.id, n.position]));
      let next = kept.applyTo(current);
      for (const change of kept) {
        if (change.type !== "position" || !change.position || !byId[change.id]) continue;
        const from = before.get(change.id)!;
        const dx = change.position.x - from.x;
        const dy = change.position.y - from.y;
        moved.current.add(change.id);
        // A block takes the steps inside it, and its frame, along.
        const inner = new Set([...descendants(byId[change.id]), `${change.id}::frame`]);
        for (const id of descendants(byId[change.id])) moved.current.add(id);
        if (dx || dy) next = next.map((n) => (inner.has(n.id) ? { ...n, position: { x: n.position.x + dx, y: n.position.y + dy } } : n));
      }
      return next;
    });
    if (changes.getByType("position").some((c) => c.dragging === false)) setDropped((n) => n + 1);
  };

  /** Runs a change to the flow with every step kept where it is shown: connecting
   * or cutting changes the arrows, not the picture. */
  function pinned(change: () => void) {
    const current = editRef.current;
    if (!current) return;
    const saved: Record<string, number[]> = {};
    for (const node of nodesRef.current) if (node.type === "step") saved[node.id] = [Math.round(node.position.x), Math.round(node.position.y)];
    current.onLayout(saved);
    change();
  }

  const onEdgesChange = (changes: EdgeChangeset<Edge>) => setEdges((current) => new EdgeChangeset<Edge>(changes.getByType("select")).applyTo(current));

  /** The whole workflow when it fits at a readable size; otherwise readable, from
   * the top, centred. */
  const onInit = (instance: ReactFlowInstance) => {
    const points = Object.values(placed);
    if (!points.length) return;
    const left = Math.min(...points.map((p) => p.x)) - 40;
    const top = Math.min(...points.map((p) => p.y)) - 90;
    const right = Math.max(...points.map((p) => p.x)) + W + 60;
    const bottom = Math.max(...points.map((p) => p.y)) + H + 40;
    const width = box.current?.clientWidth ?? 800;
    const height = box.current?.clientHeight ?? 600;
    const fit = Math.min(1, width / (right - left), height / (bottom - top));
    const zoom = fit >= MIN_READABLE_ZOOM ? fit : 0.85;
    const x = fit >= MIN_READABLE_ZOOM || (right - left) * zoom < width ? (width - (right - left) * zoom) / 2 - left * zoom : 16 - left * zoom;
    instance.setViewport({ x, y: (fit >= MIN_READABLE_ZOOM ? (height - (bottom - top) * zoom) / 2 : 0) - top * zoom, zoom });
  };

  const drop = (event: DragEvent) => {
    if (!edit) return;
    const kind = event.dataTransfer.getData(DRAG_TYPE) as StepKind;
    if (!KINDS.includes(kind)) return;
    event.preventDefault();
    const at = flow.screenToFlowPosition({ x: event.clientX, y: event.clientY });
    edit.onAdd(kind, { x: Math.round(at.x - W / 2), y: Math.round(at.y - H / 2) });
  };

  return (
    <div
      ref={box}
      className={cn("h-[70vh] min-h-[520px] rounded-xl border bg-background", className)}
      onDragOver={(e) => {
        if (edit && e.dataTransfer.types.includes(DRAG_TYPE)) {
          e.preventDefault();
          e.dataTransfer.dropEffect = "copy";
        }
      }}
      onDrop={drop}
    >
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        edgeTypes={EDGE_TYPES}
        onInit={onInit}
        minZoom={0.2}
        maxZoom={1.5}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        nodesDraggable={editable}
        nodesConnectable={editable}
        elementsSelectable
        edgesFocusable={editable}
        // React Flow 13 lifts a selected connection above the edge labels, which
        // would put it over its own cut button.
        elevateEdgesOnSelect={false}
        deleteKeyCode={editable ? ["Backspace", "Delete"] : null}
        // Deleting a step deletes only the step (what came after it closes up); a
        // connection alone is cut.
        onDelete={({ nodes: gone, edges: cut }) => {
          const stepsGone = gone.filter((n) => n.type === "step").map((n) => n.id);
          pinned(() => {
            if (stepsGone.length) edit?.onDelete(stepsGone);
            else cut.forEach((e) => edit?.onDisconnect(e.target));
          });
        }}
        isValidConnection={(c) => Boolean(edit && c.source && c.target && byId[c.target] && !edit.problem(c.source, c.target))}
        onConnect={(c: Connection) => {
          if (edit && c.source && c.target && c.sourceHandle) pinned(() => edit.onConnect(c.source, c.sourceHandle as StepHandle, c.target));
        }}
        onNodeClick={(_, node) => node.type === "step" && onSelect(node.id)}
        onPaneClick={() => onSelect(null)}
        connectionRadius={40}
      >
        <Background gap={16} />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}

/** The kinds of step, to drag onto the canvas or click to add. */
export function StepPalette({ onAdd }: { onAdd: (kind: StepKind) => void }) {
  const t = useT(workflowsWorkflowCanvasMessages);
  return (
    <div className="flex flex-wrap gap-1">
      {KINDS.map((kind) => {
        const Icon = KIND_ICON[kind];
        return (
          <button
            key={kind}
            type="button"
            draggable
            onDragStart={(e) => {
              e.dataTransfer.setData(DRAG_TYPE, kind);
              e.dataTransfer.effectAllowed = "copy";
            }}
            onClick={() => onAdd(kind)}
            title={t("paletteTitle")}
            className="flex cursor-grab items-center gap-1.5 rounded-md border bg-background px-2 py-1 text-xs shadow-sm hover:bg-muted active:cursor-grabbing"
          >
            <Icon className="size-3.5" /> {kindLabel(kind)}
          </button>
        );
      })}
    </div>
  );
}
