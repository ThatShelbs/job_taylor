import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, expect, it, vi } from "vitest";
import { TooltipProvider } from "@/components/ui/tooltip";
import type { Project } from "@/lib/api/types";
import { ProjectsPage } from "./ProjectsPage";

const patch = vi.hoisted(() => vi.fn());
const state = vi.hoisted(() => ({ projects: { data: [] } as object, system: {} as object, readiness: undefined as object | undefined }));
vi.mock("@/lib/api/client", async (original) => ({ ...(await original<object>()), api: { patch } }));
vi.mock("@/features/job-search/api", () => ({ useReadiness: () => ({ data: state.readiness }) }));
vi.mock("@/lib/api/queries", async (original) => ({
  ...(await original<object>()),
  useSystem: () => state.system,
  useProjects: () => state.projects,
  useTrash: () => ({ data: [] }),
}));

const project = (fields: Partial<Project>) =>
  ({
    id: "p1", name: "Lumen", company: "Lumen", role: "Head of Data", notes: "", status: "draft", outcome_stage: 0, outcome_dates: {},
    template: "classic", inputs_changed: [], has_result: false, active_job: null, last_generate: null, applied_on: null,
    created_at: "2026-01-01T09:00:00", updated_at: "2026-01-01T09:00:00", ...fields,
  }) as Project;

function show(projects?: Project[], system: object | null = { inputs: { profile: "p.docx", resume: "r.docx" } }, query: object = {}) {
  state.projects = { data: projects, ...query };
  state.system = { data: system ?? undefined, isLoading: !system };
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <TooltipProvider>
        <MemoryRouter>
          <Routes>
            <Route path="/" element={<ProjectsPage />} />
            <Route path="*" element={<p>Another page</p>} />
          </Routes>
        </MemoryRouter>
      </TooltipProvider>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  state.readiness = undefined;
  patch.mockReset().mockResolvedValue({});
});

it("offers only setup when there is no resume yet", () => {
  show([], { inputs: { profile: null, resume: null } });
  expect(screen.getAllByRole("link").map((a) => a.getAttribute("href"))).toEqual(["/welcome"]);
  expect(screen.queryByLabelText("Filter projects")).toBeNull();
});

it("does not wait for the slow system check to offer setup", () => {
  state.readiness = { has_profile: false, has_resume: true };
  show([], null);
  expect(screen.getByRole("link", { name: "Finish setup" })).toBeInTheDocument();
});

it("offers only a first posting once setup is done", () => {
  show([]);
  expect(screen.getAllByRole("link").map((a) => a.getAttribute("href"))).toEqual(["/projects/new"]);
  expect(screen.queryByRole("button", { name: /^All/ })).toBeNull();
});

it("never calls a list that failed to load empty", () => {
  show(undefined, undefined, { isError: true });
  expect(screen.getByText("Your projects didn't load")).toBeInTheDocument();
  expect(screen.queryByText("No matching projects")).toBeNull();
});

it("shows one project without filters", () => {
  show([project({ status: "applied", outcome_stage: 1 })]);
  expect(screen.getByText("Head of Data")).toBeInTheDocument();
  expect(screen.queryByLabelText("Filter projects")).toBeNull();
  expect(screen.queryByText("Interviewing")).toBeNull();
});

it("keeps the filters for a lone archived project, which All leaves out", () => {
  show([project({ status: "archived" })]);
  fireEvent.click(screen.getByRole("button", { name: /^Archived/ }));
  expect(screen.getByText("Head of Data")).toBeInTheDocument();
});

it("brings in filters with a second project", () => {
  show([project({}), project({ id: "p2" })]);
  expect(screen.getByLabelText("Filter projects")).toBeInTheDocument();
});

it("says Applied once on an applied card", () => {
  show([project({ status: "applied", outcome_stage: 1, applied_on: "2026-01-02" })]);
  expect(screen.getByRole("link", { name: /Head of Data/ }).textContent?.match(/applied/gi)).toHaveLength(1);
});

it("lists each stage once in the card menu and keeps Progress in step", async () => {
  show([project({})]);
  // Opening the menu from the keyboard must not open the project behind it.
  fireEvent.keyDown(screen.getByRole("button", { name: "Project actions" }), { key: "Enter" });
  const stages = await screen.findAllByRole("menuitemradio");
  expect(stages.map((s) => s.textContent)).toEqual(["Draft", "Applied", "Initial screen", "Additional rounds", "Offer", "Closed", "Archived"]);
  fireEvent.click(stages[1]);
  await waitFor(() => expect(patch).toHaveBeenCalledWith("/api/projects/p1", { status: "applied", outcome_stage: 1 }));
});

it("mentions changed details only while the resume is still unsent", () => {
  const changed = { has_result: true, inputs_changed: ["fact_bank"] };
  const first = show([project(changed)]);
  expect(screen.getByText("Your details changed")).toBeInTheDocument();
  first.unmount();
  show([project({ ...changed, status: "applied", outcome_stage: 1 })]);
  expect(screen.queryByText("Your details changed")).toBeNull();
});
