import { describe, expect, it } from "vitest";
import { contrastRatio, effectiveSections, sectionsToOptions, tint } from "./style";
import type { ResolvedStyle } from "@/lib/api/types";

const template: ResolvedStyle["sections"] = [
  { key: "summary", label: "Summary", visible: true },
  { key: "education", label: "Education", visible: true },
  { key: "experience", label: "Experience", visible: true },
  { key: "skills", label: "Skills", visible: true },
];

describe("style helpers", () => {
  it("matches the backend's color math", () => {
    expect(tint("1F2A44", 0)).toBe("1F2A44");
    expect(tint("000000", 1)).toBe("FFFFFF");
    expect(contrastRatio("000000")).toBeCloseTo(21, 0);
    expect(contrastRatio("FFFF00")).toBeLessThan(4.5);
  });

  it("applies chosen order, labels and visibility on top of the template", () => {
    const rows = effectiveSections(template, {
      sections: [
        { key: "skills", visible: true, label: "Core Competencies" },
        { key: "education", visible: false, label: null },
      ],
    });
    expect(rows.map((r) => r.key)).toEqual(["skills", "education", "summary", "experience"]);
    expect(rows[0].label).toBe("Core Competencies");
    expect(rows[1].visible).toBe(false);
    expect(sectionsToOptions(rows, template)[2]).toEqual({ key: "summary", visible: true, label: null });
  });
});
