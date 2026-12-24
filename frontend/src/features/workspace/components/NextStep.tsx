import { ArrowUpRight, Check, ListChecks } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { LintResult, Project } from "@/lib/api/types";

/** What to do with a finished resume: look at anything flagged, then apply. Gone once applied. */
export function NextStep({
  project,
  lint,
  openQuestions = 0,
  applying,
  onReview,
  onApplied,
}: {
  project: Project;
  lint: LintResult | undefined;
  /** Sign-offs still waiting in the panel above. */
  openQuestions?: number;
  applying: boolean;
  onReview: () => void;
  onApplied: () => void;
}) {
  if (!lint || project.status !== "draft" || (project.outcome_stage ?? 0) > 0) return null;
  const flagged = lint.counts.error + lint.counts.warning;
  return (
    <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg border bg-card px-4 py-2.5 text-sm shadow-soft">
      {flagged ? (
        <span className="flex min-w-0 flex-1 items-center gap-2">
          <ListChecks className="size-4 shrink-0 text-warning" />
          <span>
            {flagged} {flagged === 1 ? "thing" : "things"} to check before you send this.{" "}
            <button type="button" className="font-medium text-primary hover:underline" onClick={onReview}>
              Show me
            </button>
          </span>
        </span>
      ) : (
        <span className="flex min-w-0 flex-1 items-center gap-2">
          <Check className="size-4 shrink-0 text-success" />
          <span>
            {openQuestions
              ? "Nothing was flagged. Each yes you add above brings it closer to the posting, then read it through and apply."
              : "Nothing was flagged. Read it through once, then apply."}
          </span>
        </span>
      )}
      <span className="flex gap-2">
        {project.url && (
          <Button asChild size="sm" variant="ghost">
            <a href={project.url} target="_blank" rel="noreferrer">
              Open posting <ArrowUpRight />
            </a>
          </Button>
        )}
        <Button size="sm" variant="outline" onClick={onApplied} loading={applying}>
          I applied
        </Button>
      </span>
    </div>
  );
}
