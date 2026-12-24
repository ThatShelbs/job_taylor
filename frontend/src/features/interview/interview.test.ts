import { expect, it } from "vitest";
import { buildPayload, describePayload, emptyDraft, hasContent } from "./interview";

const data = {
  questions: [
    { id: "q1", question: "Influencing a VP?", why: "" },
    { id: "q2", question: "Roadmap ownership?", why: "" },
  ],
};

it("sends only answered questions, with general as the employer nobody named", () => {
  const draft = emptyDraft();
  draft.answers.q1 = { text: "  I got the VP to fund it.  ", employer: "" };
  draft.answers.q2 = { text: "   ", employer: "Acme" };
  expect(buildPayload(data, draft).answers).toEqual([{ question: "Influencing a VP?", text: "I got the VP to fund it.", employer: "general" }]);
});

it("says what saving will do, and a no counts as something to save", () => {
  const draft = emptyDraft();
  draft.answers.q1 = { text: "Yes.", employer: "general" };
  const yesAndNo = { Airflow: { status: "yes" as const, line: "" }, Databricks: { status: "no" as const, line: "" } };
  expect(describePayload(buildPayload(data, draft, yesAndNo))).toBe("Saves 1 story and 1 skill for this and future applications.");
  expect(hasContent(buildPayload(data, emptyDraft(), { Databricks: { status: "no", line: "" } }))).toBe(true);
  expect(hasContent(buildPayload(data, emptyDraft()))).toBe(false);
});
