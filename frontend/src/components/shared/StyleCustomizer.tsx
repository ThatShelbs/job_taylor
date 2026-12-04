import { ArrowDown, ArrowUp, Check, Eye, EyeOff } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { TemplatePicker } from "@/components/shared/TemplatePicker";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useSystem } from "@/lib/api/queries";
import type { DesignChoices, SectionKey, StyleOptions, TemplateKey } from "@/lib/api/types";
import { contrastRatio, effectiveSections, isHex, sectionsToOptions } from "@/lib/style";
import { cn } from "@/lib/utils";

const RULE_LABELS: Record<string, string> = {
  under: "Underline",
  double: "Double rule",
  left_bar: "Bar on the left",
  band: "Shaded band",
  none: "No rule",
};
const SKILLS_LABELS: Record<string, string> = {
  comma: "One line, commas",
  pipe: "One line, pipes ( | )",
  grouped_inline: "Grouped, label then list",
  grouped_stacked: "Grouped, label above list",
};
const SECTION_NAMES: Record<SectionKey, string> = {
  summary: "Summary",
  skills: "Skills",
  experience: "Experience",
  education: "Education",
  certifications: "Certifications",
  projects: "Projects",
  awards: "Awards",
  volunteer: "Volunteer",
  publications: "Publications",
  languages: "Languages",
};
const OPTIONAL: SectionKey[] = ["certifications", "projects", "awards", "volunteer", "publications", "languages"];

function Segmented<T extends string>({
  value,
  options,
  onChange,
  disabled,
  label,
}: {
  value: T;
  options: { value: T; label: ReactNode }[];
  onChange: (v: T) => void;
  disabled?: boolean;
  label: string;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex flex-wrap gap-1 rounded-lg bg-secondary p-1">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          disabled={disabled}
          onClick={() => onChange(o.value)}
          className={cn(
            "rounded-md px-3 py-1.5 text-[13px] font-medium text-muted-foreground transition-all disabled:opacity-60",
            value === o.value && "bg-background text-foreground shadow-soft",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

function Group({ title, hint, children }: { title: string; hint?: ReactNode; children: ReactNode }) {
  return (
    <div className="grid gap-2 sm:grid-cols-[150px_1fr] sm:gap-6">
      <div>
        <div className="text-sm font-medium">{title}</div>
        {hint && <p className="mt-0.5 text-xs leading-snug text-muted-foreground">{hint}</p>}
      </div>
      <div className="min-w-0">{children}</div>
    </div>
  );
}

function InkPicker({
  value,
  design,
  templateInk,
  onChange,
  disabled,
}: {
  value: string | null | undefined;
  design: DesignChoices;
  templateInk: string | undefined;
  onChange: (ink: string | null) => void;
  disabled?: boolean;
}) {
  const custom = value && !design.inks.some((i) => i.key === value) ? value : "";
  const [draft, setDraft] = useState(custom);
  useEffect(() => setDraft(custom), [custom]);
  const valid = isHex(draft);
  const ratio = valid ? contrastRatio(draft) : null;
  const tooLight = ratio !== null && ratio < design.min_contrast;
  const swatch = (key: string | null, color: string, label: string) => {
    const selected = (value ?? null) === key;
    return (
      <button
        key={key ?? "template"}
        type="button"
        role="radio"
        aria-checked={selected}
        aria-label={label}
        title={label}
        disabled={disabled}
        onClick={() => onChange(key)}
        className={cn(
          "flex size-8 items-center justify-center rounded-full border-2 transition-transform hover:scale-110 disabled:opacity-60",
          selected ? "border-foreground" : "border-transparent",
        )}
      >
        <span className="flex size-6 items-center justify-center rounded-full" style={{ background: color }}>
          {selected && <Check className="size-3.5 text-white" strokeWidth={3} />}
        </span>
      </button>
    );
  };
  return (
    <div>
      <div role="radiogroup" aria-label="Ink color" className="flex flex-wrap items-center gap-1">
        {swatch(null, templateInk ? `#${templateInk}` : "#1F2A44", "Template's color")}
        <span className="mx-1 h-5 w-px bg-border" />
        {design.inks.map((i) => swatch(i.key, i.hex, i.label))}
      </div>
      <div className="mt-2 flex items-center gap-2">
        <Input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && valid && !tooLight) onChange(`#${draft.replace(/^#/, "").toUpperCase()}`);
          }}
          placeholder="#RRGGBB"
          aria-label="Custom ink color"
          className="h-8 w-32 font-mono text-xs"
          disabled={disabled}
        />
        {valid && <span className="size-6 shrink-0 rounded-full border" style={{ background: `#${draft.replace(/^#/, "")}` }} />}
        <button
          type="button"
          className="text-xs font-medium text-primary disabled:text-muted-foreground"
          disabled={disabled || !valid || tooLight}
          onClick={() => onChange(`#${draft.replace(/^#/, "").toUpperCase()}`)}
        >
          Use color
        </button>
      </div>
      {ratio !== null && (
        <p className={cn("mt-1 text-xs", tooLight ? "text-destructive" : "text-muted-foreground")}>
          {tooLight
            ? `Too light to read or print (${ratio.toFixed(1)}:1 on white; it needs ${design.min_contrast}:1).`
            : `${ratio.toFixed(1)}:1 contrast on white. Readable in print.`}
        </p>
      )}
    </div>
  );
}

export function StyleCustomizer({
  value,
  onChange,
  disabled,
  appliedDensity,
  presentSections,
  lengthNote,
}: {
  value: Partial<StyleOptions> & { template: TemplateKey };
  onChange: (next: Partial<StyleOptions> & { template: TemplateKey }) => void;
  disabled?: boolean;
  /** The density the last render ended at (fit-to-page may tighten it). */
  appliedDensity?: string;
  /** Optional sections the current resume has content for. */
  presentSections?: SectionKey[];
  lengthNote?: ReactNode;
}) {
  const { data: system } = useSystem();
  const design = system?.design;
  const templateSpec = system?.templates.find((t) => t.key === value.template)?.spec;
  if (!design || !templateSpec) {
    return <TemplatePicker value={value.template} onChange={(t) => onChange({ template: t })} disabled={disabled} />;
  }
  const set = (patch: Partial<StyleOptions>) => onChange({ ...value, ...patch });
  const rows = effectiveSections(templateSpec.sections, value);
  const labelsFor = (key: SectionKey) => design.sections.find((s) => s.key === key)?.labels ?? [SECTION_NAMES[key]];
  const setRows = (next: typeof rows) => set({ sections: sectionsToOptions(next, templateSpec.sections) });
  const move = (i: number, by: number) => {
    const next = [...rows];
    const [row] = next.splice(i, 1);
    next.splice(i + by, 0, row);
    setRows(next);
  };
  const fontDefault = `Template's (${templateSpec.font})`;
  const pageTarget = value.page_target ?? null;

  return (
    <div className="grid gap-6">
      <TemplatePicker
        value={value.template}
        disabled={disabled}
        onChange={(t) => onChange({ ...value, template: t, sections: [] })}
      />

      <div className="grid gap-5 border-t pt-5">
        <Group title="Ink color" hint="Name and headings. Dark inks print well in color or grayscale.">
          <InkPicker value={value.ink} design={design} templateInk={templateSpec.ink} disabled={disabled} onChange={(ink) => set({ ink })} />
        </Group>

        <Group title="Font" hint="Standard fonts that every ATS and Word install can read.">
          <Select
            aria-label="Font"
            className="max-w-xs"
            disabled={disabled}
            value={value.font ?? "__template"}
            onValueChange={(v) => set({ font: v === "__template" ? null : v })}
            options={[
              { value: "__template", label: fontDefault },
              ...design.fonts.map((f) => ({ value: f.name, label: <span style={{ fontFamily: f.stack }}>{f.name}</span> })),
            ]}
          />
        </Group>

        <Group title="Headings" hint="A paragraph rule or shading; parsers read the heading text and ignore it.">
          <Select
            aria-label="Heading style"
            className="max-w-xs"
            disabled={disabled}
            value={value.heading_rule ?? "__template"}
            onValueChange={(v) => set({ heading_rule: v === "__template" ? null : (v as StyleOptions["heading_rule"]) })}
            options={[
              { value: "__template", label: `Template's (${RULE_LABELS[templateSpec.rule_style]})` },
              ...design.rule_styles.map((r) => ({ value: r, label: RULE_LABELS[r] })),
            ]}
          />
        </Group>

        <Group title="Spacing" hint="Compact also trims margins and type half a point, never below 10 pt.">
          <Segmented
            label="Spacing"
            disabled={disabled}
            value={value.density ?? "standard"}
            onChange={(density) => set({ density })}
            options={[
              { value: "comfortable", label: "Comfortable" },
              { value: "standard", label: "Standard" },
              { value: "compact", label: "Compact" },
            ]}
          />
        </Group>

        <Group
          title="Page target"
          hint="Auto: one page under about 10 years of experience, two at 10+ (ResumeGo, 7,712 applications). Over target, spacing tightens to fit; content is never cut."
        >
          <Segmented
            label="Page target"
            disabled={disabled}
            value={pageTarget ?? "__template"}
            onChange={(v) => set({ page_target: v === "__template" ? null : (v as StyleOptions["page_target"]) })}
            options={[
              { value: "__template", label: templateSpec.page_target === "auto" ? "Auto" : `Template's (${templateSpec.page_target})` },
              ...(templateSpec.page_target === "auto" ? [] : [{ value: "auto", label: "Auto" }]),
              { value: "1", label: "1 page" },
              { value: "2", label: "2 pages" },
            ]}
          />
        </Group>

        <Group title="Skills layout">
          <Select
            aria-label="Skills layout"
            className="max-w-xs"
            disabled={disabled}
            value={value.skills_layout ?? "__template"}
            onValueChange={(v) => set({ skills_layout: v === "__template" ? null : (v as StyleOptions["skills_layout"]) })}
            options={[
              { value: "__template", label: `Template's (${SKILLS_LABELS[templateSpec.skills_layout]})` },
              ...design.skills_layouts.map((s) => ({ value: s, label: SKILLS_LABELS[s] })),
            ]}
          />
        </Group>

        <Group
          title="Sections"
          hint="Order, headings and what shows. Optional sections come word for word from your profile or prior resume."
        >
          <ul className="grid gap-1.5" aria-label="Sections">
            {rows.map((row, i) => {
              const optional = OPTIONAL.includes(row.key);
              const empty = optional && presentSections && !presentSections.includes(row.key);
              return (
                <li key={row.key} className={cn("flex items-center gap-2 rounded-md border bg-background px-2 py-1.5", !row.visible && "opacity-60")}>
                  <div className="flex flex-col">
                    <button type="button" aria-label={`Move ${SECTION_NAMES[row.key]} up`} disabled={disabled || i === 0} onClick={() => move(i, -1)} className="text-muted-foreground hover:text-foreground disabled:opacity-30">
                      <ArrowUp className="size-3.5" />
                    </button>
                    <button type="button" aria-label={`Move ${SECTION_NAMES[row.key]} down`} disabled={disabled || i === rows.length - 1} onClick={() => move(i, 1)} className="text-muted-foreground hover:text-foreground disabled:opacity-30">
                      <ArrowDown className="size-3.5" />
                    </button>
                  </div>
                  <div className="flex min-w-0 flex-1 items-center gap-2">
                    {labelsFor(row.key).length > 1 ? (
                      <Select
                        aria-label={`${SECTION_NAMES[row.key]} heading`}
                        className="h-8 max-w-[240px] text-[13px]"
                        disabled={disabled}
                        value={row.label}
                        onValueChange={(label) => setRows(rows.map((r, j) => (j === i ? { ...r, label } : r)))}
                        options={labelsFor(row.key).map((l) => ({ value: l, label: l }))}
                      />
                    ) : (
                      <span className="px-1 text-[13px] font-medium">{row.label}</span>
                    )}
                    {empty && <span className="shrink-0 text-[11px] text-muted-foreground">Nothing to show yet</span>}
                  </div>
                  <button
                    type="button"
                    aria-label={`${row.visible ? "Hide" : "Show"} ${SECTION_NAMES[row.key]}`}
                    aria-pressed={row.visible}
                    disabled={disabled}
                    onClick={() => setRows(rows.map((r, j) => (j === i ? { ...r, visible: !r.visible } : r)))}
                    className="rounded p-1 text-muted-foreground hover:bg-secondary hover:text-foreground"
                  >
                    {row.visible ? <Eye className="size-4" /> : <EyeOff className="size-4" />}
                  </button>
                </li>
              );
            })}
          </ul>
        </Group>

        <div className="grid gap-4 rounded-lg border border-dashed p-4">
          <div>
            <div className="text-sm font-medium">Length on the next draft</div>
            <p className="mt-0.5 text-xs text-muted-foreground">
              {lengthNote ?? "These shape what Claude writes, so they apply when you generate, not on a re-render."} A range is a
              ceiling for strong material: a short career is never padded.
            </p>
          </div>
          <Group title="Bullets per role" hint="For recent, relevant roles. Older roles keep 1-2.">
            <Segmented
              label="Bullets per role"
              disabled={disabled}
              value={value.bullets_per_role ?? "auto"}
              onChange={(bullets_per_role) => set({ bullets_per_role })}
              options={[
                { value: "auto", label: "Auto" },
                { value: "concise", label: `Concise ${design.bullet_ranges.concise}` },
                { value: "standard", label: `Standard ${design.bullet_ranges.standard}` },
                { value: "detailed", label: `Detailed ${design.bullet_ranges.detailed}` },
              ]}
            />
          </Group>
          <Group title="Summary">
            <Segmented
              label="Summary length"
              disabled={disabled}
              value={value.summary_length ?? "standard"}
              onChange={(summary_length) => set({ summary_length })}
              options={[
                { value: "short", label: "Short (2 sentences)" },
                { value: "standard", label: "Standard (2-4)" },
              ]}
            />
          </Group>
        </div>
      </div>
      {appliedDensity && appliedDensity !== (value.density ?? "standard") && (
        <p className="text-xs text-muted-foreground">
          The last render tightened spacing to {appliedDensity} to meet the page target.
        </p>
      )}
    </div>
  );
}
