import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render } from "@testing-library/react";
import { useEffect } from "react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, expect, it, vi } from "vitest";
import type { JobSummary } from "@/lib/api/types";
import { JobCenter, useJobs } from "./JobCenter";
import type { TrackOptions } from "./types";

const toast = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn() }));
vi.mock("sonner", () => ({ toast }));
vi.mock("@/lib/api/client", () => ({ withToken: (u: string) => u, api: { get: async () => [] } }));

const JOB = {
  id: "j1", kind: "render", label: "Rendering", project_id: null, status: "running", stage: "rendering", stages_seen: [], error: null,
  hint: null, deny: [], created: "", elapsed: 1, line_count: 0, result: null,
} as JobSummary;

let emit: Record<string, (e: { data: string }) => void> = {};
class FakeEventSource {
  addEventListener(name: string, fn: (e: { data: string }) => void) {
    emit[name] = fn;
  }
  close() {}
}

function Starter({ opts }: { opts: TrackOptions }) {
  const { track } = useJobs();
  useEffect(() => track(JOB, { open: false, ...opts }), [track, opts]);
  return null;
}

async function finishAs(status: JobSummary["status"], extra: TrackOptions = {}) {
  const opts = { onSuccess: vi.fn(), onFailure: vi.fn(), ...extra };
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <JobCenter>
          <Starter opts={opts} />
        </JobCenter>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  await act(async () => emit.end({ data: JSON.stringify({ ...JOB, status }) }));
  return opts;
}

beforeEach(() => {
  emit = {};
  vi.stubGlobal("EventSource", FakeEventSource);
  toast.success.mockReset();
  toast.error.mockReset();
});

it("tells the starter once that a cancelled job produced nothing, without an error message", async () => {
  const { onSuccess, onFailure } = await finishAs("cancelled");
  expect(onFailure).toHaveBeenCalledTimes(1);
  expect(onFailure).toHaveBeenCalledWith(expect.objectContaining({ status: "cancelled" }));
  expect(onSuccess).not.toHaveBeenCalled();
  expect(toast.error).not.toHaveBeenCalled();
});

it("says nothing when the result is already on screen", async () => {
  await finishAs("succeeded", { successMessage: () => null });
  expect(toast.success).not.toHaveBeenCalled();
});

it("still announces a real failure", async () => {
  const { onFailure } = await finishAs("failed");
  expect(onFailure).toHaveBeenCalledTimes(1);
  expect(toast.error).toHaveBeenCalledWith("Something went wrong", expect.anything());
});
