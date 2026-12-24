import { expect, it } from "vitest";
import { reconcileSkillGroups } from "./skillGroups";

it("a skill added later joins the smallest group of its own sort", () => {
  const groups = [{ label: "Tools", skills: ["Python", "SQL"] }, { label: "Leading Analytics Teams", skills: ["Team Leadership"] }];
  expect(reconcileSkillGroups(groups, ["Python", "SQL", "Team Leadership", "Terraform", "Stakeholder Management"])).toEqual([
    { label: "Tools", skills: ["Python", "SQL", "Terraform"] },
    { label: "Leading Analytics Teams", skills: ["Stakeholder Management", "Team Leadership"] },
  ]);
});
