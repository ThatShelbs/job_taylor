/** Pure helpers for the pre-generation interview: shapes from the API and the payload we send back. */
import { approvedCount, type Answers } from "@/features/signoff/signoff";
import type { SignOffAsk } from "@/lib/api/types";

export interface InterviewQuestion {
  id: string;
  question: string;
  why: string;
}

export interface InterviewData {
  exists: boolean;
  seniority?: string;
  target_title?: string;
  questions: InterviewQuestion[];
  signoffs?: SignOffAsk[];
  companies: string[];
}

export interface InterviewDraft {
  answers: Record<string, { text: string; employer: string }>;
}

export interface InterviewPayload {
  answers: { question: string; text: string; employer: string }[];
  /** How many skills were decided, and how many of those with a yes. */
  decided: number;
  approved: number;
}

export const emptyDraft = (): InterviewDraft => ({ answers: {} });

/** Only what the user actually answered is sent: blank answers and undecided skills are left out. */
export function buildPayload(data: Pick<InterviewData, "questions">, draft: InterviewDraft, decisions: Answers = {}): InterviewPayload {
  const answers = data.questions
    .map((q) => ({
      question: q.question,
      text: (draft.answers[q.id]?.text ?? "").trim(),
      employer: draft.answers[q.id]?.employer || "general",
    }))
    .filter((a) => a.text);
  return { answers, decided: Object.keys(decisions).length, approved: approvedCount(decisions) };
}

export const hasContent = (p: InterviewPayload): boolean => p.answers.length > 0 || p.decided > 0;

/** A one-line summary of what saving will do, shown beside the button. */
export function describePayload(p: InterviewPayload): string {
  const parts = [];
  if (p.answers.length) parts.push(`${p.answers.length} ${p.answers.length === 1 ? "story" : "stories"}`);
  if (p.approved) parts.push(`${p.approved} ${p.approved === 1 ? "skill" : "skills"}`);
  return parts.length ? `Saves ${parts.join(" and ")} for this and future applications.` : "Nothing to save yet.";
}
