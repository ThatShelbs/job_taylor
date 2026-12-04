import { Plus, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { ExtraSection, SectionKey } from "@/lib/api/types";
import type { Draft, Update } from "../../draft";

const TITLES: Record<string, string> = {
  certifications: "Certifications",
  projects: "Projects",
  awards: "Awards",
  volunteer: "Volunteer Experience",
  publications: "Publications",
  languages: "Languages",
};

/**
 * Optional sections (certifications, projects...). The pipeline copies them word for
 * word from the profile and prior resume; edits here are the user's own, and the
 * render still runs the never-claim check over every line.
 */
export function ExtraSectionsEditor({ draft, update }: { draft: Draft; update: Update }) {
  const sections = draft.extra_sections ?? [];
  const missing = Object.keys(TITLES).filter((k) => !sections.some((s) => s.key === k));
  const setSections = (fn: (s: ExtraSection[]) => ExtraSection[]) =>
    update((d) => ({ ...d, extra_sections: fn(d.extra_sections ?? []) }));
  const setItems = (key: string, fn: (items: string[]) => string[]) =>
    setSections((all) => all.map((s) => (s.key === key ? { ...s, items: fn(s.items) } : s)));

  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold">Additional sections</h3>
          <p className="text-xs text-muted-foreground">
            Copied word for word from your profile and prior resume. Choose which show, and where, in the Design tab.
          </p>
        </div>
        {missing.length > 0 && (
          <Select
            aria-label="Add a section"
            className="h-8 w-44 text-[13px]"
            value=""
            placeholder="Add a section"
            onValueChange={(key) =>
              setSections((all) => [...all, { key: key as SectionKey, title: TITLES[key], items: [""] }])
            }
            options={missing.map((k) => ({ value: k, label: TITLES[k] }))}
          />
        )}
      </div>
      {sections.length === 0 ? (
        <p className="mt-3 text-xs text-muted-foreground">
          None yet. Add a Certifications, Projects, Awards, Volunteer, Publications or Languages section to your profile and
          they'll come through on the next draft.
        </p>
      ) : (
        <div className="mt-3 grid gap-4">
          {sections.map((section) => (
            <div key={section.key}>
              <div className="flex items-center justify-between">
                <span className="text-[13px] font-medium">{TITLES[section.key] ?? section.title}</span>
                <Button
                  variant="ghost"
                  size="sm"
                  className="h-7 text-muted-foreground"
                  onClick={() => setSections((all) => all.filter((s) => s.key !== section.key))}
                >
                  Remove section
                </Button>
              </div>
              <div className="mt-1 grid gap-1.5">
                {section.items.map((item, i) => (
                  <div key={i} className="flex items-center gap-1.5">
                    <Input
                      value={item}
                      aria-label={`${TITLES[section.key]} item ${i + 1}`}
                      onChange={(e) => setItems(section.key, (items) => items.map((x, j) => (j === i ? e.target.value : x)))}
                      className="h-8 text-[13px]"
                    />
                    <button
                      type="button"
                      aria-label="Remove item"
                      onClick={() => setItems(section.key, (items) => items.filter((_, j) => j !== i))}
                      className="rounded p-1 text-muted-foreground hover:bg-secondary hover:text-foreground"
                    >
                      <X className="size-3.5" />
                    </button>
                  </div>
                ))}
                <button
                  type="button"
                  onClick={() => setItems(section.key, (items) => [...items, ""])}
                  className="inline-flex w-fit items-center gap-1 text-xs font-medium text-primary"
                >
                  <Plus className="size-3" /> Add item
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}
