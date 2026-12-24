import type { ResumeResult, SignOff, SignOffAsk } from "@/lib/api/types";

/** The candidate's answers so far, by skill. No entry means not decided: it is left alone and asked again. */
export type Answers = Record<string, { status: "yes" | "no"; line: string; employer?: string }>;

/** One saved answer, as the server takes it. */
export type Decision = { skill: string; status: "yes" | "no"; term?: string; kind?: "hard" | "soft" | "detail"; line?: string; employer?: string };

/** Everyday skills start as yes, because leaving them off is the commoner mistake. Nothing else does. */
export const startingAnswers = (asks: SignOffAsk[]): Answers =>
  Object.fromEntries(asks.filter((a) => a.match === "basic").map((a) => [a.skill, { status: "yes" as const, line: a.line }]));

export const approvedCount = (answers: Answers) => Object.values(answers).filter((a) => a.status === "yes").length;

/** Answer a detail question; an emptied answer is no answer. */
export function withDetail(answers: Answers, skill: string, line: string): Answers {
  const next = { ...answers };
  if (line.trim()) next[skill] = { status: "yes", line };
  else delete next[skill];
  return next;
}

export function toDecisions(asks: SignOffAsk[], answers: Answers): Decision[] {
  return asks.flatMap((a): Decision[] => {
    const answer = answers[a.skill];
    if (!answer) return [];
    if (a.match === "detail") {
      const line = answer.line.trim();
      return line ? [{ skill: a.skill, term: a.term, kind: "detail" as const, status: "yes" as const, line, employer: a.employer }] : [];
    }
    return [{ skill: a.skill, term: a.term, kind: a.kind, status: answer.status, line: answer.status === "yes" ? answer.line.trim() : "", employer: answer.employer ?? a.employer }];
  });
}

/** What is still open: a decision made since this resume was written isn't asked again. */
export function openAsks(asks: SignOffAsk[] | undefined, decided: SignOff[] | undefined): SignOffAsk[] {
  const done = new Set((decided ?? []).map((d) => d.skill.toLowerCase()));
  return (asks ?? []).filter((a) => !done.has(a.skill.toLowerCase()));
}

/** How many of the posting's asks this resume answers. */
export function backing(result: Pick<ResumeResult, "requirements"> | null | undefined) {
  const all = result?.requirements ?? [];
  return { total: all.length, backed: all.filter((r) => r.in_output || r.status === "covered").length };
}
