import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { expect, it } from "vitest";
import type { RequirementAudit, SignOff, SignOffAsk } from "@/lib/api/types";
import { approvedCount, backing, openAsks, startingAnswers, toDecisions, withDetail, type Answers } from "./signoff";
import { SignOffList } from "./SignOffList";

const ask = (skill: string, match: SignOffAsk["match"], line = "", employer = "general") =>
  ({ skill, term: skill, match, line, employer, kind: "hard", because: `About ${skill}.` }) as SignOffAsk;
const ASKS = [ask("Excel", "basic"), ask("Looker", "close"), ask("Attribution", "close", "Added attribution to the model.", "Northwind"), ask("Jira", "ask")];

let latest: Answers = {};
function Harness({ asks = ASKS }: { asks?: SignOffAsk[] }) {
  const [answers, set] = useState(startingAnswers(asks));
  latest = answers;
  return <SignOffList asks={asks} answers={answers} companies={["Northwind"]} onChange={set} />;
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

it("a long group shows the first few, and yes to all covers only those", async () => {
  const many = (match: SignOffAsk["match"], line = "") => Array.from({ length: 9 }, (_, i) => ask(`${match} ${i}`, match, line));
  render(<Harness asks={[...many("basic", "Did it."), ...many("close")]} />);
  expect(screen.getByRole("group", { name: "basic 8" })).toBeInTheDocument(); // already a yes, so always in view
  expect(screen.queryByRole("group", { name: "close 5" })).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Yes to all" }));
  expect(approvedCount(latest)).toBe(9 + 5);
  await userEvent.click(screen.getByRole("button", { name: "Show 4 more" }));
  expect(screen.getByRole("group", { name: "close 8" })).toBeInTheDocument();
});

it("what a skill was used for counts only at the job they named", () => {
  const looker = [ask("Looker", "close")];
  const at = (employer: string, line: string) => toDecisions(looker, { Looker: { status: "yes", line, employer } })[0].line;
  expect(at("Northwind", "weekly sales dashboards")).toBe("Looker: weekly sales dashboards");
  expect(at("Northwind", "Built Looker dashboards")).toBe("Built Looker dashboards");
  expect(at("general", "weekly sales dashboards")).toBe("");
});

it("saying where a skill was used opens the question of what for", async () => {
  render(<Harness />);
  await pick("Looker", "Yes");
  expect(screen.queryByLabelText("What you used Looker for")).toBeNull();
});

it("cleared wording lists the skill without tying it to the job", async () => {
  render(<Harness />);
  await pick("Attribution", "Yes");
  await userEvent.clear(screen.getByRole("textbox"));
  expect(toDecisions(ASKS, latest)[1]).toMatchObject({ skill: "Attribution", status: "yes", line: "", employer: "general" });
});

it("the same question about two jobs keeps two answers", () => {
  const asks = ["Acme", "Borealis"].map((e) => ask("Team size", "detail", "", e));
  const answers = withDetail(withDetail({}, asks[0], "7"), asks[1], "3");
  expect(toDecisions(asks, answers).map((d) => [d.employer, d.line])).toEqual([["Acme", "7"], ["Borealis", "3"]]);
  expect(openAsks(asks, [{ skill: "Team size", kind: "detail", employer: "Acme" } as SignOff])).toEqual([asks[1]]);
});

it("a detail is saved only when it has an answer", async () => {
  const detail = { ...ask("Analysts hired", "detail", "", "Northwind"), because: "How many analysts have you hired?" };
  function Details() {
    const [answers, set] = useState<Answers>({});
    latest = answers;
    return <SignOffList asks={[detail]} answers={answers} companies={[]} onChange={set} />;
  }
  render(<Details />);
  const box = screen.getByLabelText(/how many analysts/i);
  await userEvent.type(box, "5 hired");
  expect(toDecisions([detail], latest)).toEqual([
    { skill: "Analysts hired", term: "Analysts hired", kind: "detail", status: "yes", line: "5 hired", employer: "Northwind" },
  ]);
  await userEvent.clear(box);
  expect(latest).toEqual({});
});

it("does not ask twice, and counts what the resume backs", () => {
  expect(openAsks(ASKS, [{ skill: "looker" } as SignOff]).map((a) => a.skill)).toEqual(["Excel", "Attribution", "Jira"]);
  const r = (status: string, in_output: boolean) => ({ status, in_output }) as RequirementAudit;
  expect(backing({ requirements: [r("covered", false), r("gap", false), r("adjacent", true)] })).toEqual({ total: 3, backed: 2 });
});
