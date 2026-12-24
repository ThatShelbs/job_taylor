import type { ResumeResult, SignOff, SignOffAsk } from "@/lib/api/types";

/** One question's key. "Team size" at two employers is two questions. */
export const askKey = (a: Pick<SignOffAsk, "skill" | "employer" | "match">) => (a.match === "detail" ? `${a.employer}|${a.skill}` : a.skill);

/** The candidate's answers so far, by askKey. No entry means not decided: it is left alone and asked again. */
export type Answers = Record<string, { status: "yes" | "no"; line: string; employer?: string }>;

/** One saved answer, as the server takes it. */
export type Decision = { skill: string; status: "yes" | "no"; term?: string; kind?: "hard" | "soft" | "detail"; line?: string; employer?: string };

/** Everyday skills start as yes, because leaving them off is the commoner mistake. Nothing else does. */
export const startingAnswers = (asks: SignOffAsk[]): Answers =>
  Object.fromEntries(asks.filter((a) => a.match === "basic").map((a) => [a.skill, { status: "yes" as const, line: a.line }]));

export const approvedCount = (answers: Answers) => Object.values(answers).filter((a) => a.status === "yes").length;

/** Answer a detail question; an emptied answer is no answer. */
export function withDetail(answers: Answers, ask: SignOffAsk, line: string): Answers {
  const next = { ...answers };
  if (line.trim()) next[askKey(ask)] = { status: "yes", line };
  else delete next[askKey(ask)];
  return next;
}

export function toDecisions(asks: SignOffAsk[], answers: Answers): Decision[] {
  return asks.flatMap((a): Decision[] => {
    const answer = answers[askKey(a)];
    if (!answer) return [];
    if (a.match === "detail") {
      const line = answer.line.trim();
      return line ? [{ skill: a.skill, term: a.term, kind: "detail" as const, status: "yes" as const, line, employer: a.employer }] : [];
    }
    let line = answer.status === "yes" ? answer.line.trim() : "";
    if (!a.line && line) {
      // What they used it for only counts at the job they named, and reads "Looker: weekly sales dashboards".
      if (!answer.employer || answer.employer === "general") line = "";
      else if (!line.toLowerCase().includes(a.skill.toLowerCase())) line = `${a.skill}: ${line}`;
    }
    // Clearing the wording means "list the skill only", so it isn't tied to that job either.
    const employer = answer.employer ?? (line ? a.employer : "general");
    return [{ skill: a.skill, term: a.term, kind: a.kind, status: answer.status, line, employer }];
  });
}

/** What is still open: a decision made since this resume was written isn't asked again. */
export function openAsks(asks: SignOffAsk[] | undefined, decided: SignOff[] | undefined): SignOffAsk[] {
  const key = (skill: string, detailAt: string | false) => `${skill.toLowerCase()}|${detailAt || ""}`;
  const done = new Set((decided ?? []).map((d) => key(d.skill, d.kind === "detail" && d.employer)));
  return (asks ?? []).filter((a) => !done.has(key(a.skill, a.match === "detail" && a.employer)));
}

/** How many of the posting's asks this resume answers. */
export function backing(result: Pick<ResumeResult, "requirements"> | null | undefined) {
  const all = result?.requirements ?? [];
  return { total: all.length, backed: all.filter((r) => r.in_output || r.status === "covered").length };
}
