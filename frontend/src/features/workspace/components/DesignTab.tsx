import { useQueryClient, useMutation } from "@tanstack/react-query";
import { RotateCcw, Save, WandSparkles } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { StyleCustomizer } from "@/components/shared/StyleCustomizer";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { api } from "@/lib/api/client";
import { keys, usePatchProject, useSettings } from "@/lib/api/queries";
import type { Project, ResumeResult, SectionKey, Settings, StyleOptions, TemplateKey } from "@/lib/api/types";

type Style = Partial<StyleOptions> & { template: TemplateKey };

const LENGTH_KEYS = ["bullets_per_role", "summary_length"] as const;

/** True when two styles differ in anything a re-render would show. */
function looksDifferent(a: Style, b: Style): boolean {
  const strip = (s: Style) => {
    const copy: Record<string, unknown> = { ...s };
    LENGTH_KEYS.forEach((k) => delete copy[k]);
    return JSON.stringify(copy);
  };
  return strip(a) !== strip(b);
}

export function DesignTab({
  project,
  result,
  canRender,
  running,
  onRender,
  onRegenerate,
}: {
  project: Project;
  result: ResumeResult | null;
  canRender: boolean;
  running: boolean;
  onRender: () => void;
  onRegenerate: () => void;
}) {
  const qc = useQueryClient();
  const patch = usePatchProject(project.id);
  const { data: settings } = useSettings();
  const saved: Style = { ...project.style, template: project.template };
  const [style, setStyle] = useState<Style>(saved);
  const [pending, setPending] = useState(false);
  const timer = useRef<number>();

  // Follow server changes (another tab, a restored version) when nothing is being edited.
  const savedKey = JSON.stringify(saved);
  useEffect(() => {
    if (!pending) setStyle(JSON.parse(savedKey));
  }, [savedKey, pending]);

  // Re-render once edits settle and no job is busy with this project.
  useEffect(() => {
    if (!pending || running) return;
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => {
      setPending(false);
      if (canRender) onRender();
    }, 700);
    return () => window.clearTimeout(timer.current);
  }, [pending, running, canRender, onRender, style]);

  const change = async (next: Style) => {
    const rerender = looksDifferent(next, style);
    setStyle(next);
    try {
      await patch.mutateAsync({ style: next, template: next.template });
      if (rerender) setPending(true);
    } catch (e) {
      toast.error((e as Error).message);
      setStyle(saved);
    }
  };

  const saveDefault = useMutation({
    mutationFn: (s: Settings) => api.put<Settings>("/api/settings", s),
    onSuccess: (s) => {
      qc.setQueryData(keys.settings, s);
      toast.success("Saved as your default design", { description: "New projects will start with it." });
    },
    onError: (e) => toast.error((e as Error).message),
  });

  const present = (result?.extra_sections ?? []).filter((s) => s.items.length).map((s) => s.key as SectionKey);
  const lengthChanged = !!result?.style && LENGTH_KEYS.some((k) => (result.style?.[k] ?? null) !== (style[k] ?? null) && style[k] !== undefined);

  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold">Design</h3>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Template, color, type, sections and length. Layout changes re-render from your current content. No new draft, no
            Claude call.
          </p>
        </div>
        <div className="flex gap-2">
          <Button
            size="sm"
            variant="ghost"
            onClick={() => change({ template: style.template })}
            title="Clear every option and use the template as designed"
          >
            <RotateCcw /> Reset to template
          </Button>
          <Button
            size="sm"
            variant="outline"
            disabled={!settings || saveDefault.isPending}
            onClick={() => settings && saveDefault.mutate({ ...settings, default_template: style.template, default_style: style })}
          >
            <Save /> Save as my default
          </Button>
        </div>
      </div>
      <div className="mt-5">
        <StyleCustomizer
          value={style}
          onChange={change}
          presentSections={present}
          appliedDensity={result?.applied_density}
          lengthNote={
            lengthChanged ? (
              <>
                Changed since this draft.{" "}
                <button type="button" className="font-medium text-primary" onClick={onRegenerate}>
                  <WandSparkles className="mr-0.5 inline size-3" />
                  Regenerate
                </button>{" "}
                to apply.
              </>
            ) : undefined
          }
        />
      </div>
      <p className="mt-6 text-xs leading-relaxed text-muted-foreground">
        Every option keeps the resume single-column with standard fonts, standard headings and nothing in headers or footers,
        which is what applicant tracking systems parse reliably.
      </p>
    </Card>
  );
}
