import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { expect, it } from "vitest";
import type { RequirementAudit, SignOff, SignOffAsk } from "@/lib/api/types";
import { approvedCount, backing, openAsks, startingAnswers, toDecisions, type Answers } from "./signoff";
import { SignOffList } from "./SignOffList";

const ask = (skill: string, match: SignOffAsk["match"], line = "", employer = "general") =>
  ({ skill, term: skill, match, line, employer, kind: "hard", because: `About ${skill}.` }) as SignOffAsk;
const ASKS = [ask("Excel", "basic"), ask("Looker", "close"), ask("Attribution", "close", "Added attribution to the model.", "Northwind"), ask("Jira", "ask")];

let latest: Answers = {};
function Harness() {
  const [answers, set] = useState(startingAnswers(ASKS));
  latest = answers;
  return <SignOffList asks={ASKS} answers={answers} onChange={set} />;
}
const pick = (skill: string, label: string) => userEvent.click(within(screen.getByRole("group", { name: skill })).getByRole("button", { name: label }));

it("only everyday skills start as yes", () => {
  render(<Harness />);
  expect(Object.keys(latest)).toEqual(["Excel"]);
});

it("yes, no and a second tap to undo, with wording that can be changed", async () => {
  render(<Harness />);
  await userEvent.click(screen.getByRole("button", { name: "Excel" }));
  await pick("Jira", "No");
  await pick("Attribution", "Yes");
  const wording = screen.getByRole("textbox");
  await userEvent.clear(wording);
  await userEvent.type(wording, "Built attribution reports.");
  expect(toDecisions(ASKS, latest)).toEqual([
    { skill: "Excel", term: "Excel", kind: "hard", status: "no", line: "", employer: "general" },
    { skill: "Attribution", term: "Attribution", kind: "hard", status: "yes", line: "Built attribution reports.", employer: "Northwind" },
    { skill: "Jira", term: "Jira", kind: "hard", status: "no", line: "", employer: "general" },
  ]);
});

it("yes to all takes the close ones and leaves the open questions to be asked", async () => {
  render(<Harness />);
  await userEvent.click(screen.getByRole("button", { name: "Yes to all" }));
  expect(approvedCount(latest)).toBe(3);
  expect(latest.Jira).toBeUndefined();
});

it("does not ask twice, and counts what the resume backs", () => {
  expect(openAsks(ASKS, [{ skill: "looker" } as SignOff]).map((a) => a.skill)).toEqual(["Excel", "Attribution", "Jira"]);
  const r = (status: string, in_output: boolean) => ({ status, in_output }) as RequirementAudit;
  expect(backing({ requirements: [r("covered", false), r("gap", false), r("adjacent", true)] })).toEqual({ total: 3, backed: 2 });
});
