import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Project } from "@/lib/api/types";
import { cardLine, currentStage } from "./cardStatus";

const line = (p: Partial<Project>) =>
  cardLine({ status: "draft", outcome_stage: 0, outcome_dates: {}, updated_at: "2026-03-10T09:00:00", ...p } as Project);

beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date(2026, 2, 10, 21, 0));
});
afterEach(() => {
  vi.useRealTimers();
});

it("tells a draft what to do next", () => {
  expect(line({}).text).toBe("Next: create your resume");
  expect(line({ has_result: true }).text).toBe("Next: review your resume, then apply");
  expect(line({ last_generate: { ok: false } as Project["last_generate"] })).toMatchObject({ tone: "problem" });
  expect(line({ active_job: { kind: "generate" } as Project["active_job"] })).toEqual({ text: "Writing your resume...", tone: "busy" });
});

it("counts calendar days since it was sent", () => {
  const sent = (applied_on: string | null) => line({ status: "applied", outcome_stage: 1, applied_on }).text;
  expect(sent("2026-03-10")).toBe("Sent today, waiting to hear back");
  expect(sent("2026-03-09")).toBe("Sent yesterday, waiting to hear back");
  expect(sent("2026-03-07")).toBe("Sent 3 days ago, waiting to hear back");
  expect(sent(null)).toBe("Waiting to hear back");
});

it("gives an interview's stage, and falls back when a status was set on its own", () => {
  expect(line({ status: "interviewing", outcome_stage: 2, outcome_dates: { initial_screen: "2026-03-09" } }).text).toBe("Initial screen, reached yesterday");
  expect(line({ status: "interviewing" }).text).toMatch(/^Updated/);
  expect(currentStage({ status: "interviewing", outcome_stage: 0 })).toBe("screen");
  expect(currentStage({ status: "rejected", outcome_stage: 3 })).toBe("rejected");
});
