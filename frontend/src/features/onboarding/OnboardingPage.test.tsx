import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { TooltipProvider } from "@/components/ui/tooltip";
import type { Profile, ResumeStructure } from "@/lib/api/types";
import OnboardingPage from "./OnboardingPage";
import { resumeSkills } from "./profile";

const DRAFT = "/api/facts/first-draft";
const RESUME = {
  summary: "",
  education: [],
  jobs: [{ company: "Contoso", location: "Boise, ID", dates: "2019 - Present", title: "Analyst", bullets: ["Built reports"] }],
  other_sections: [{ title: "Skills", lines: ["Tools: SQL, Excel (pivots, macros)"] }],
  flags: [],
  source: "heuristic",
  source_file: "resume.pdf",
  raw_text: "",
  contact_lines: [],
  unread: [],
} as ResumeStructure;

const server = vi.hoisted(() => ({
  resume: null as string | null,
  profile: null as unknown,
  email: "sam@example.com",
  calls: [] as string[],
  draftFails: false,
}));

vi.mock("@/features/jobs/JobCenter", () => ({ useJobs: () => ({ track: vi.fn() }) }));
vi.mock("@/components/layout/ThemeToggle", () => ({ ThemeToggle: () => null }));
vi.mock("@/lib/api/client", async (original) => {
  const get = async (path: string) => {
    if (path === "/api/system")
      return {
        claude: { found: true, logged_in: true },
        inputs: { resume: server.resume, profile: server.profile ? "in_profile.docx" : null, fact_bank: null },
        onboarding_needed: !(server.resume && server.profile),
      };
    if (path === "/api/resume") return { exists: true, structure: RESUME };
    const blank = { contact: { name: "", email: "", phone: "", location: "", linkedin: "" }, sections: [] };
    return { exists: !!server.profile, profile: server.profile ?? blank };
  };
  const post = async (path: string) => {
    server.calls.push(path);
    if (path === "/api/resume/confirm") {
      server.resume = "in_resume.docx";
      return { file: server.resume, fact_bank_issues: [] };
    }
    if (path === "/api/facts/first-draft" && server.draftFails) throw new Error("Claude is not signed in");
    return { started: true };
  };
  const put = async (path: string, body: unknown) => {
    server.calls.push(path);
    server.profile = body;
    return { exists: true, profile: body };
  };
  const upload = async () => ({
    upload_id: "u1",
    needs_ai: false,
    structure: RESUME,
    prefill: { name: "Sam Rivers", email: server.email, phone: "", location: "", linkedin: "", skills: [] },
  });
  return { ...(await original<object>()), api: { get, post, put, upload } };
});

const show = () =>
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter>
        <TooltipProvider>
          <OnboardingPage />
        </TooltipProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
const add = async () => {
  await screen.findByText("Just looking?", { exact: false });
  await userEvent.upload(document.querySelector<HTMLInputElement>("input[type=file]")!, new File(["x"], "resume.pdf"));
  await screen.findByText("Check what we read");
};
const confirm = () => userEvent.click(screen.getByRole("button", { name: "Looks right" }));

beforeEach(() => {
  vi.stubGlobal("scrollTo", vi.fn());
  Element.prototype.scrollIntoView = vi.fn();
  Object.assign(server, { resume: null, profile: null, email: "sam@example.com", calls: [], draftFails: false });
});

describe("setup", () => {
  it("is add, confirm, done, and the facts are drafted without a word about them", async () => {
    show();
    await add();
    expect(document.body.textContent).not.toMatch(/fact/i);
    await confirm();
    await screen.findByText("You're all set");
    await waitFor(() => expect(server.calls.filter((c) => c === DRAFT)).toHaveLength(1));
    const saved = server.profile as Profile;
    expect(saved.contact.name).toBe("Sam Rivers");
    expect(saved.sections.find((s) => s.title === "Skills")?.items).toEqual(["SQL", "Excel (pivots, macros)"]);
    expect(document.body.textContent).not.toMatch(/fact/i);
  });

  it("finishes just the same when the draft can't start", async () => {
    server.draftFails = true;
    show();
    await add();
    await confirm();
    await screen.findByText("You're all set");
    await waitFor(() => expect(server.calls).toContain(DRAFT));
    expect(document.body.textContent).not.toMatch(/signed in|wrong|fail/i);
  });

  it("points out a missing email before anything is saved", async () => {
    server.email = "";
    show();
    await add();
    expect(screen.getByText(/Add your email/)).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Email"), "sam@example.com");
    expect(screen.queryByText(/Add your email/)).not.toBeInTheDocument();
  });

  it("keeps something true that isn't on the resume", async () => {
    show();
    await add();
    await userEvent.click(screen.getByRole("button", { name: /your resume leaves out/ }));
    await userEvent.type(screen.getByPlaceholderText(/Something specific and true/), "Ran the 2023 food drive");
    await confirm();
    await screen.findByText("You're all set");
    expect((server.profile as Profile).sections[0]).toMatchObject({ title: "Accomplishments", items: ["Ran the 2023 food drive"] });
  });

  it("goes straight to the details when the resume is already in", async () => {
    server.resume = "in_resume.docx";
    show();
    await screen.findByText("Check your contact details");
  });

  it("never drafts for someone who was already set up", async () => {
    server.resume = "in_resume.docx";
    server.profile = {
      contact: { name: "Sam Rivers", email: "sam@example.com", phone: "", location: "", linkedin: "" },
      sections: [{ id: "a", title: "Projects", items: ["Kept"] }],
    };
    show();
    await userEvent.click(await screen.findByRole("button", { name: /Continue/ }));
    await screen.findByText("Check your contact details");
    await confirm();
    await screen.findByText("You're all set");
    expect(server.calls).toEqual(["/api/profile"]);
    expect((server.profile as Profile).sections[0].items).toEqual(["Kept"]);
  });
});

it("reads skills from skill sections only, once each", () => {
  const sections = [
    { title: "Technical Skills", lines: ["Languages: Python, SQL", "SQL | Git"] },
    { title: "Awards", lines: ["Best, 2020"] },
  ];
  expect(resumeSkills({ ...RESUME, other_sections: sections })).toEqual(["Python", "SQL", "Git"]);
});
