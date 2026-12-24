import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import type { FileInfo, LintResult, Project } from "@/lib/api/types";
import { resumeFile } from "../files";
import { NextStep } from "./NextStep";

const project = { status: "draft", outcome_stage: 0, url: "https://careers.example.com/1" } as Project;
const lint = (warning: number) => ({ counts: { error: 0, warning, info: 2 } }) as LintResult;
const show = (p: Project, warnings: number) => {
  const on = { onReview: vi.fn(), onApplied: vi.fn() };
  render(<NextStep project={p} lint={lint(warnings)} applying={false} {...on} />);
  return on;
};

it("says a clean resume is ready and records the application in one click", async () => {
  const on = show(project, 0);
  expect(screen.getByText(/nothing was flagged/i)).toBeInTheDocument();
  expect(screen.getByRole("link", { name: /open posting/i })).toHaveAttribute("href", project.url);
  await userEvent.click(screen.getByRole("button", { name: /i applied/i }));
  expect(on.onApplied).toHaveBeenCalled();
});

it("doesn't say apply while there are quick questions left", () => {
  render(<NextStep project={project} lint={lint(0)} openQuestions={4} applying={false} onReview={vi.fn()} onApplied={vi.fn()} />);
  expect(screen.getByText(/each yes you add above/i)).toBeInTheDocument();
});

it("points at what needs a look first", async () => {
  const on = show(project, 2);
  expect(screen.getByText(/2 things to check/i)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: /show me/i }));
  expect(on.onReview).toHaveBeenCalled();
});

it("is gone once applied", () => {
  show({ ...project, status: "applied", outcome_stage: 1 } as Project, 0);
  expect(screen.queryByRole("button")).toBeNull();
});

it("a plain download is the PDF resume, or Word where there is no PDF", () => {
  const files = ["out_cover_letter_a.pdf", "out_resume_a.docx", "out_resume_a_report.md", "out_resume_a.pdf"].map((name) => ({ name }) as FileInfo);
  expect(resumeFile(files)?.name).toBe("out_resume_a.pdf");
  expect(resumeFile(files.slice(0, 3))?.name).toBe("out_resume_a.docx");
});
