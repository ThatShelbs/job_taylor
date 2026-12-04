import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { toDraft } from "../draft";
import { FALLBACK_LOOK, ResumePaper } from "./ResumePaper";
import type { ResumeResult } from "@/lib/api/types";

const result: ResumeResult = {
  schema: 1,
  contact: { first_name: "Jordan", last_name: "Rivera", email: "j@example.com", phone: "", location: "", linkedin: "" },
  summary: "Analytics leader.",
  education: [{ institution: "State University", location: "", dates: "2012", degree: "BS" }],
  experience: [{ company: "Northwind", location: "", dates: "2019 - Present", title: "Director", bullets: [{ text: "Did X.", ids: [] }] }],
  skills: ["Python", "SQL"],
  extra_sections: [{ key: "certifications", title: "Certifications", items: ["Tableau Desktop Specialist"] }],
  cover_letter: null,
};

class RO {
  observe() {}
  disconnect() {}
}
globalThis.ResizeObserver = globalThis.ResizeObserver ?? (RO as unknown as typeof ResizeObserver);

describe("ResumePaper", () => {
  it("follows the resolved section order, labels and visibility", () => {
    const look = {
      ...FALLBACK_LOOK,
      skills_layout: "pipe" as const,
      sections: [
        { key: "skills" as const, label: "Technical Skills", visible: true },
        { key: "experience" as const, label: "Professional Experience", visible: true },
        { key: "summary" as const, label: "Summary", visible: true },
        { key: "education" as const, label: "Education", visible: false },
        { key: "certifications" as const, label: "Certifications", visible: true },
      ],
    };
    const { container, getByText } = render(<ResumePaper draft={toDraft(result)} look={look} />);
    const order = [...container.querySelectorAll("[data-section]")].map((el) => el.getAttribute("data-section"));
    expect(order).toEqual(["skills", "experience", "summary", "certifications"]);
    expect(getByText("Technical Skills")).toBeTruthy();
    expect(getByText("Python | SQL")).toBeTruthy();
    expect(container.textContent).not.toContain("State University");
  });
});
