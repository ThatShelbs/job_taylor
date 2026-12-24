import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { TooltipProvider } from "@/components/ui/tooltip";
import type { ResumeStructure, UploadResult } from "@/lib/api/types";
import { ResumeFlow } from "./ResumeFlow";

const mocks = vi.hoisted(() => ({
  post: vi.fn(),
  track: vi.fn(),
  claude: { found: true, logged_in: true as boolean | null },
}));

vi.mock("@/lib/api/client", async (original) => ({ ...(await original<object>()), api: { post: mocks.post } }));
vi.mock("@/features/jobs/JobCenter", () => ({ useJobs: () => ({ track: mocks.track }) }));
vi.mock("@/lib/api/queries", async (original) => ({
  ...(await original<object>()),
  useSystem: () => ({ data: { claude: mocks.claude } }),
}));

const structure = (company: string, extra: Partial<ResumeStructure> = {}) =>
  ({
    summary: "",
    education: [],
    jobs: [{ company, location: "", dates: "2019 - Present", title: "Analyst", bullets: ["Built reports"] }],
    other_sections: [],
    flags: [],
    source: "heuristic",
    source_file: "resume.pdf",
    raw_text: "",
    contact_lines: [],
    unread: [],
    ...extra,
  }) as ResumeStructure;

const upload = (needs_ai: boolean, s = structure("Partly Read Co", { unread: ["A stray line"] })) =>
  ({ upload_id: "u1", needs_ai, structure: s, prefill: {} }) as unknown as UploadResult;

const show = (u: UploadResult) =>
  render(
    <QueryClientProvider client={new QueryClient()}>
      <TooltipProvider>
        <ResumeFlow initialUpload={u} />
      </TooltipProvider>
    </QueryClientProvider>,
  );

const callbacks = () => mocks.track.mock.calls[0][1] as { onSuccess: (j: unknown) => void; onFailure: () => void };

beforeEach(() => {
  mocks.post.mockReset().mockResolvedValue({ id: "job" });
  mocks.track.mockReset();
  mocks.claude = { found: true, logged_in: true };
});

describe("ResumeFlow", () => {
  it("goes straight to review when the resume was read fully", () => {
    show(upload(false, structure("Contoso")));
    expect(screen.getByDisplayValue("Contoso")).toBeInTheDocument();
    expect(mocks.post).not.toHaveBeenCalled();
  });

  it("asks Claude once, without a click, when the layout could not be read", async () => {
    show(upload(true));
    await waitFor(() => expect(mocks.track).toHaveBeenCalledTimes(1));
    expect(mocks.post).toHaveBeenCalledWith("/api/resume/ai/u1");
    act(() => callbacks().onSuccess({ result: { structure: structure("Read By Claude", { source: "ai" }), prefill: {} } }));
    expect(screen.getByDisplayValue("Read By Claude")).toBeInTheDocument();
    expect(mocks.post).toHaveBeenCalledTimes(1);
  });

  it("falls back to what was read, and lists what was not, when Claude fails", async () => {
    show(upload(true));
    await waitFor(() => expect(mocks.track).toHaveBeenCalled());
    act(() => callbacks().onFailure());
    expect(screen.getByDisplayValue("Partly Read Co")).toBeInTheDocument();
    expect(screen.getByText("A stray line")).toBeInTheDocument();
  });

  it("never overwrites a form the person chose to fill in by hand", async () => {
    show(upload(true));
    await waitFor(() => expect(mocks.track).toHaveBeenCalled());
    await userEvent.click(screen.getByRole("button", { name: /fill in by hand/i }));
    act(() => callbacks().onSuccess({ result: { structure: structure("Too Late Inc"), prefill: {} } }));
    expect(screen.queryByDisplayValue("Too Late Inc")).toBeNull();
    expect(screen.getByDisplayValue("Partly Read Co")).toBeInTheDocument();
  });

  it("offers the choice, and sends nothing, when Claude is signed out", () => {
    mocks.claude = { found: true, logged_in: false };
    show(upload(true));
    expect(screen.getByRole("button", { name: /read it with claude/i })).toBeInTheDocument();
    expect(mocks.post).not.toHaveBeenCalled();
  });
});
