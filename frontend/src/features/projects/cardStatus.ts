/** What a project card says: where the application stands, and what to do next. */
import { OUTCOME_STAGES, STATUS_META } from "@/components/shared/status";
import type { Project, ProjectStatus } from "@/lib/api/types";
import { plural, relativeTime } from "@/lib/utils";

/** The card menu's single list. Picking a stage sets the status and the furthest stage together, so the card and Progress agree. */
export const STAGES: { key: string; label: string; dot: string; patch: { status: ProjectStatus; outcome_stage?: number } }[] = [
  { key: "draft", ...pick("draft"), patch: { status: "draft", outcome_stage: 0 } },
  { key: "applied", ...pick("applied"), patch: { status: "applied", outcome_stage: 1 } },
  { key: "screen", label: OUTCOME_STAGES[2].label, dot: OUTCOME_STAGES[2].dot, patch: { status: "interviewing", outcome_stage: 2 } },
  { key: "rounds", label: OUTCOME_STAGES[3].label, dot: OUTCOME_STAGES[3].dot, patch: { status: "interviewing", outcome_stage: 3 } },
  { key: "offer", ...pick("offer"), patch: { status: "offer", outcome_stage: 4 } },
  { key: "rejected", ...pick("rejected"), patch: { status: "rejected" } },
  { key: "archived", ...pick("archived"), patch: { status: "archived" } },
];

function pick(status: ProjectStatus) {
  const { label, dot } = STATUS_META[status];
  return { label, dot };
}

export function currentStage(p: Pick<Project, "status" | "outcome_stage">): string {
  if (p.status === "interviewing") return p.outcome_stage === 3 ? "rounds" : "screen";
  return p.status;
}

/** "today", "yesterday", "3 days ago" for a date with no time (YYYY-MM-DD), read as a local day. */
function relativeDay(date: string): string {
  const day = new Date(`${date}T00:00:00`);
  const days = Math.round((new Date().setHours(0, 0, 0, 0) - day.getTime()) / 86_400_000);
  if (Number.isNaN(days)) return "";
  if (days <= 0) return "today";
  if (days === 1) return "yesterday";
  return days < 7 ? `${plural(days, "day")} ago` : relativeTime(day.toISOString());
}

/** The card's bottom line. The badge above it already names the status, so this never repeats it. */
export function cardLine(p: Project): { text: string; tone?: "busy" | "problem" } {
  if (p.active_job) {
    const doing = { generate: "Writing your resume", render: "Updating your files", interview: "Preparing your questions" };
    return { text: `${doing[p.active_job.kind as keyof typeof doing] ?? "Working on it"}...`, tone: "busy" };
  }
  const reached = p.outcome_dates?.[OUTCOME_STAGES[p.outcome_stage]?.key];
  switch (p.status) {
    case "draft":
      if (p.last_generate && !p.last_generate.ok) {
        return { text: p.has_result ? "The last update didn't finish. Open to try again" : "Your resume didn't finish. Open to try again", tone: "problem" };
      }
      return { text: p.has_result ? "Next: review your resume, then apply" : "Next: create your resume" };
    case "applied":
      return { text: p.applied_on ? `Sent ${relativeDay(p.applied_on)}, waiting to hear back` : "Waiting to hear back" };
    case "interviewing":
      if (p.outcome_stage < 2) break;
      return { text: `${OUTCOME_STAGES[p.outcome_stage].label}${reached ? `, reached ${relativeDay(reached)}` : ""}` };
    case "offer":
      if (!reached || p.outcome_stage !== 4) break;
      return { text: `Received ${relativeDay(reached)}` };
  }
  return { text: `Updated ${relativeTime(p.updated_at)}` };
}
