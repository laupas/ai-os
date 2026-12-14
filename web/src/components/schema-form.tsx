import { Lock, Pencil, Plus, RotateCcw, Trash2 } from "lucide-react";
import { createContext, Fragment, type ReactNode, useContext, useEffect, useId, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input, NativeSelect, Textarea } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { schemaFormMessages } from "@/i18n/messages/schema-form";

// A form drawn from a JSON schema, for a code connector's settings. It edits the
// values that are *set*: an empty field is a key left out, so its default applies,
// and the default is shown as the placeholder.
//
// Hints a schema may carry, all optional: `title` (the label, else the key),
// `x-group` (a heading the field is shown under), `x-order` (lower first, else the
// schema's order), `x-unit` (shown after the input), `x-widget` (`textarea` for a
// long string, `slider` for a number with `minimum` and `maximum`), `x-options` (the
// name of a list of choices the connector offers, asked through `options`; any
// other value can still be typed).

export type Schema = Record<string, any>;
export type Values = Record<string, unknown>;
export interface Option {
  value: string;
  label: string;
}
export interface Options {
  options: Option[];
  error: string;
}

const OptionsContext = createContext<((list: string) => Promise<Options>) | null>(null);

/** The choices for `list`, asked once per form; a datalist for the inputs that
 * offer them, and why there are none when the connector could not say. */
function useOptionList(list: unknown): { id?: string; node: ReactNode } {
  const t = useT(schemaFormMessages);
  const load = useContext(OptionsContext);
  const id = useId();
  const [state, setState] = useState<Options | null>(null);
  const name = typeof list === "string" ? list : undefined;
  useEffect(() => {
    if (!name || !load) return;
    let live = true;
    load(name).then(
      (r) => live && setState(r),
      (e: Error) => live && setState({ options: [], error: e.message }),
    );
    return () => {
      live = false;
    };
  }, [name, load]);
  if (!name || !load) return { node: null };
  return {
    id,
    node: (
      <>
        <datalist id={id}>
          {state?.options.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </datalist>
        {state?.error ? <p className="text-xs text-muted-foreground">{t("noChoices", { error: state.error })}</p> : null}
      </>
    ),
  };
}

interface Resolved {
  schema: Schema;
  nullable: boolean;
}

function resolve(schema: Schema, defs: Schema): Resolved {
  if (schema.$ref) {
    const target = defs[String(schema.$ref).split("/").pop()!];
    return resolve({ ...target, ...schema, $ref: undefined }, defs);
  }
  if (schema.anyOf) {
    const rest = (schema.anyOf as Schema[]).filter((s) => s.type !== "null");
    if (rest.length === 1) {
      const inner = resolve(rest[0], defs);
      return { schema: { ...inner.schema, default: schema.default, description: schema.description ?? inner.schema.description }, nullable: true };
    }
  }
  return { schema, nullable: false };
}

const isObject = (s: Schema) => s.type === "object" && s.properties;
const isDict = (s: Schema) => s.type === "object" && !s.properties && s.additionalProperties;
const isPlain = (v: unknown): v is Values => typeof v === "object" && v !== null && !Array.isArray(v);

const tidy = (lines: string[]) => {
  const kept = lines.map((l) => l.trim()).filter(Boolean);
  return kept.length ? kept : undefined;
};

/** What is saved: empty objects dropped, so clearing every field of a section
 * removes the section, and lists of text without their blank lines. */
export function prune(values: Values): Values {
  const out: Values = {};
  for (const [k, v] of Object.entries(values)) {
    const value = Array.isArray(v) && v.every((x) => typeof x === "string") ? tidy(v as string[]) : v;
    if (value === undefined) continue;
    if (isPlain(value)) {
      const inner = prune(value);
      if (Object.keys(inner).length) out[k] = inner;
    } else out[k] = value;
  }
  return out;
}

function set(values: Values, key: string, value: unknown): Values {
  const next = { ...values };
  if (value === undefined) delete next[key];
  else next[key] = value;
  return next;
}

/** `code` in a docstring, and its line breaks undone. */
function Doc({ text }: { text?: string }) {
  if (!text) return null;
  const parts = text.replace(/\s*\n\s*/g, " ").split(/`([^`]+)`/);
  return (
    <>
      {parts.map((p, i) =>
        i % 2 ? (
          <code key={i} className="rounded bg-muted px-1 text-[0.85em]">
            {p}
          </code>
        ) : (
          <Fragment key={i}>{p}</Fragment>
        ),
      )}
    </>
  );
}

const label = (key: string, schema: Schema) => schema.title ?? key.replace(/_/g, " ");
const shown = (v: unknown) => (v === undefined || v === null ? "" : typeof v === "object" ? JSON.stringify(v) : String(v));

/** A code connector's settings: the fields of its schema, those `locked` marked as
 * out of reach of agents (they are still changed here). */
export function SettingsFields({
  schema,
  values,
  onChange,
  locked = [],
  options,
}: {
  schema: Schema;
  values: Values;
  onChange: (v: Values) => void;
  locked?: string[];
  /** Asks the connector for the choices of an `x-options` list. */
  options?: (list: string) => Promise<Options>;
}) {
  // Each list asked once while the form is open, however many fields offer it.
  const cached = useMemo(() => {
    if (!options) return null;
    const asked = new Map<string, Promise<Options>>();
    return (list: string) => {
      if (!asked.has(list)) asked.set(list, options(list));
      return asked.get(list)!;
    };
  }, [options]);
  return (
    <OptionsContext.Provider value={cached}>
      <ObjectFields schema={schema} defs={schema.$defs ?? {}} values={values} onChange={onChange} locked={locked} />
    </OptionsContext.Provider>
  );
}

function ObjectFields({
  schema,
  defs,
  values,
  onChange,
  locked = [],
}: {
  schema: Schema;
  defs: Schema;
  values: Values;
  onChange: (v: Values) => void;
  locked?: string[];
}) {
  const field = (k: string) => (
    <Field
      key={k}
      name={k}
      schema={schema.properties[k]}
      defs={defs}
      values={values}
      onChange={onChange}
      required={schema.required?.includes(k)}
      locked={locked.includes(k)}
    />
  );
  return (
    <div className="space-y-4">
      {groups(schema.properties ?? {}).map(([group, keys]) =>
        group ? (
          <section key={group} className="space-y-4 border-t pt-3">
            <h4 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{group}</h4>
            {keys.map(field)}
          </section>
        ) : (
          <Fragment key="">{keys.map(field)}</Fragment>
        ),
      )}
    </div>
  );
}

/** The keys in `x-order`, then the schema's order; ungrouped ones first, then each
 * `x-group` in the order it first appears. */
function groups(properties: Schema): [string, string[]][] {
  const order = (k: string) => (typeof properties[k]["x-order"] === "number" ? properties[k]["x-order"] : Infinity);
  const keys = Object.keys(properties)
    .map((k, i) => ({ k, i }))
    .sort((a, b) => order(a.k) - order(b.k) || a.i - b.i)
    .map(({ k }) => k);
  const out = new Map<string, string[]>([["", []]]);
  for (const k of keys) {
    const group = String(properties[k]["x-group"] ?? "");
    out.set(group, [...(out.get(group) ?? []), k]);
  }
  return [...out].filter(([, ks]) => ks.length);
}

/** One key of an object: its label, its help, its control, and a way back to the default. */
function Field({
  name,
  schema: raw,
  defs,
  values,
  onChange,
  required,
  locked,
}: {
  name: string;
  schema: Schema;
  defs: Schema;
  values: Values;
  onChange: (v: Values) => void;
  required?: boolean;
  locked?: boolean;
}) {
  const t = useT(schemaFormMessages);
  const { schema, nullable } = resolve(raw, defs);
  const value = values[name];
  const update = (v: unknown) => onChange(set(values, name, v));
  const isSet = name in values;
  return (
    <div className="space-y-1.5">
      <div className="flex items-center gap-2">
        <span className="text-sm font-medium">
          {label(name, schema)}
          {required ? <span className="text-destructive"> *</span> : null}
        </span>
        {locked ? (
          <span className="inline-flex items-center gap-1 rounded-md bg-muted px-1.5 py-0.5 text-xs text-muted-foreground" title={t("lockedTitle")}>
            <Lock className="size-3" /> {t("locked")}
          </span>
        ) : null}
        {isSet && !required ? (
          <button type="button" className="text-muted-foreground hover:text-foreground" onClick={() => update(undefined)} title={t("backToDefault")} aria-label={t("reset", { name })}>
            <RotateCcw className="size-3.5" />
          </button>
        ) : null}
      </div>
      {schema.description ? (
        <p className="text-xs text-muted-foreground">
          <Doc text={schema.description} />
        </p>
      ) : null}
      <Control schema={schema} nullable={nullable} defs={defs} value={value} onChange={update} />
    </div>
  );
}

function Control(props: { schema: Schema; nullable: boolean; defs: Schema; value: unknown; onChange: (v: unknown) => void }): ReactNode {
  const unit = props.schema["x-unit"];
  const control = <Plain {...props} />;
  if (!unit) return control;
  return (
    <div className="flex items-center gap-2">
      {control}
      <span className="text-sm text-muted-foreground">{unit}</span>
    </div>
  );
}

function Plain({ schema, nullable, defs, value, onChange }: { schema: Schema; nullable: boolean; defs: Schema; value: unknown; onChange: (v: unknown) => void }): ReactNode {
  const t = useT(schemaFormMessages);
  const common = useT(commonMessages);
  const fallback = schema.default;
  const widget = schema["x-widget"];
  if (schema.enum) {
    return (
      <NativeSelect className="w-auto min-w-48" value={shown(value)} onChange={(e) => onChange(e.target.value || undefined)}>
        <option value="">{fallback != null ? t("defaultWith", { value: String(fallback) }) : t("default")}</option>
        {(schema.enum as string[]).map((o) => (
          <option key={o}>{o}</option>
        ))}
      </NativeSelect>
    );
  }
  if (schema.type === "boolean") {
    return <Switch checked={Boolean(value ?? fallback)} onCheckedChange={onChange} />;
  }
  if (schema.type === "integer" || schema.type === "number") {
    const step = schema.type === "integer" ? 1 : "any";
    if (widget === "slider" && typeof schema.minimum === "number" && typeof schema.maximum === "number") {
      const current = typeof value === "number" ? value : typeof fallback === "number" ? fallback : schema.minimum;
      return (
        <div className="flex w-full max-w-md items-center gap-3">
          <input
            type="range"
            className="flex-1 accent-primary"
            min={schema.minimum}
            max={schema.maximum}
            step={schema.type === "integer" ? 1 : (schema.maximum - schema.minimum) / 100}
            value={current}
            onChange={(e) => onChange(Number(e.target.value))}
          />
          <span className={`w-16 text-right text-sm tabular-nums ${value === undefined ? "text-muted-foreground" : ""}`}>{current}</span>
        </div>
      );
    }
    return (
      <Input
        type="number"
        className="w-40"
        step={step}
        min={schema.minimum}
        max={schema.maximum}
        placeholder={shown(fallback)}
        value={shown(value)}
        onChange={(e) => onChange(e.target.value === "" ? undefined : Number(e.target.value))}
      />
    );
  }
  if (schema.type === "string") {
    if (widget === "textarea") {
      return <Textarea rows={4} placeholder={shown(fallback)} value={shown(value)} onChange={(e) => onChange(e.target.value || undefined)} />;
    }
    return <Text schema={schema} placeholder={nullable && fallback == null ? t("notSet") : shown(fallback)} value={shown(value)} onChange={onChange} />;
  }
  if (schema.type === "array") {
    const items = resolve(schema.items ?? {}, defs).schema;
    if (isObject(items)) return <ObjectList schema={items} defs={defs} value={Array.isArray(value) ? (value as Values[]) : []} onChange={onChange} />;
    return <Lines value={Array.isArray(value) ? (value as string[]) : undefined} fallback={fallback} onChange={onChange} />;
  }
  if (isDict(schema)) {
    const of = resolve(schema.additionalProperties, defs).schema;
    if (!isObject(of) && !isDict(of)) return <DictRows schema={of} value={isPlain(value) ? value : {}} fallback={fallback} onChange={onChange} />;
  }
  if (isObject(schema)) {
    if (nullable && !isPlain(value)) {
      return (
        <Button size="sm" variant="outline" onClick={() => onChange({})}>
          <Plus /> {t("configure")}
        </Button>
      );
    }
    return (
      <div className="space-y-3 rounded-lg border p-3">
        <ObjectFields schema={schema} defs={defs} values={isPlain(value) ? value : {}} onChange={onChange} />
        {nullable ? (
          <Button size="sm" variant="ghost" className="text-destructive" onClick={() => onChange(undefined)}>
            <Trash2 /> {common("remove")}
          </Button>
        ) : null}
      </div>
    );
  }
  return <p className="text-xs text-muted-foreground">{t("editOnJson")}</p>;
}

/** One line of text, with the connector's choices offered when the schema names a list. */
function Text({ schema, placeholder, value, onChange }: { schema: Schema; placeholder: string; value: string; onChange: (v: unknown) => void }) {
  const offered = useOptionList(schema["x-options"]);
  return (
    <div className="w-full space-y-1">
      <Input list={offered.id} placeholder={placeholder} value={value} onChange={(e) => onChange(e.target.value || undefined)} />
      {offered.node}
    </div>
  );
}

/** A list of strings, one per line. Empty means the default list. */
function Lines({ value, fallback, onChange }: { value: string[] | undefined; fallback: unknown; onChange: (v: unknown) => void }) {
  const t = useT(schemaFormMessages);
  const placeholder = Array.isArray(fallback) && fallback.length ? fallback.join("\n") : t("onePerLine");
  // Tall enough for the default list too, which is the placeholder while nothing is set.
  const lines = value?.length ? value.length + 1 : placeholder.split("\n").length;
  return (
    <Textarea
      rows={Math.min(12, Math.max(3, lines))}
      className="font-mono text-xs md:text-xs"
      placeholder={placeholder}
      value={value?.join("\n") ?? ""}
      // Kept as typed, blank lines and all, and tidied when the box is left (and by `prune`).
      onChange={(e) => onChange(e.target.value === "" ? undefined : e.target.value.split("\n"))}
      onBlur={() => value && onChange(tidy(value))}
    />
  );
}

/** A dict of plain values: one row per key. */
function DictRows({ schema, value, fallback, onChange }: { schema: Schema; value: Values; fallback: unknown; onChange: (v: unknown) => void }) {
  const t = useT(schemaFormMessages);
  const common = useT(commonMessages);
  const entries = Object.entries(value);
  const write = (next: [string, unknown][]) => onChange(next.length ? Object.fromEntries(next) : undefined);
  // Nothing set means the default map applies. Editing starts from it, or adding one
  // entry would silently replace all of it.
  const defaults = entries.length === 0 && isPlain(fallback) ? Object.entries(fallback) : [];
  const offered = useOptionList(schema["x-options"]);
  return (
    <div className="space-y-2">
      {entries.length === 0 && isPlain(fallback) && Object.keys(fallback).length ? (
        <p className="text-xs text-muted-foreground">{t("defaultMap", { entries: Object.entries(fallback).map(([k, v]) => `${k} = ${v}`).join(", ") })}</p>
      ) : null}
      {entries.map(([k, v], i) => (
        <div key={i} className="flex gap-2">
          <Input className="w-48" placeholder={t("key")} value={k} onChange={(e) => write(entries.map((x, j) => (j === i ? [e.target.value, x[1]] : x)))} />
          {schema.enum ? (
            <NativeSelect className="flex-1" value={shown(v)} onChange={(e) => write(entries.map((x, j) => (j === i ? [x[0], e.target.value] : x)))}>
              {(schema.enum as string[]).map((o) => (
                <option key={o}>{o}</option>
              ))}
            </NativeSelect>
          ) : (
            <Input
              className="flex-1"
              list={offered.id}
              type={schema.type === "number" || schema.type === "integer" ? "number" : "text"}
              placeholder={t("value")}
              value={shown(v)}
              onChange={(e) => write(entries.map((x, j) => (j === i ? [x[0], schema.type === "string" ? e.target.value : Number(e.target.value)] : x)))}
            />
          )}
          <Button size="icon" variant="ghost" onClick={() => write(entries.filter((_, j) => j !== i))} aria-label={common("remove")}>
            <Trash2 />
          </Button>
        </div>
      ))}
      {entries.length ? offered.node : null}
      {defaults.length ? (
        <Button size="sm" variant="outline" onClick={() => write(defaults)}>
          <Pencil /> {t("change")}
        </Button>
      ) : (
        <Button size="sm" variant="outline" onClick={() => write([...entries, ["", schema.enum ? schema.enum[0] : ""]])}>
          <Plus /> {common("add")}
        </Button>
      )}
    </div>
  );
}

/** A list of objects, each its own small form. */
function ObjectList({ schema, defs, value, onChange }: { schema: Schema; defs: Schema; value: Values[]; onChange: (v: unknown) => void }) {
  const common = useT(commonMessages);
  const write = (next: Values[]) => onChange(next.length ? next : undefined);
  return (
    <div className="space-y-2">
      {value.map((item, i) => (
        <div key={i} className="flex items-start gap-2 rounded-lg border p-3">
          <div className="min-w-0 flex-1">
            <ObjectFields schema={schema} defs={defs} values={item} onChange={(v) => write(value.map((x, j) => (j === i ? v : x)))} />
          </div>
          <Button size="icon" variant="ghost" onClick={() => write(value.filter((_, j) => j !== i))} aria-label={common("remove")}>
            <Trash2 />
          </Button>
        </div>
      ))}
      <Button size="sm" variant="outline" onClick={() => write([...value, {}])}>
        <Plus /> {common("add")}
      </Button>
    </div>
  );
}
