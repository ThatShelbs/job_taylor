/** What the Job Search screens show while a background job runs, with the real JobCenter and a fake server. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Link, MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { JobCenter } from "@/features/jobs/JobCenter";
import DiscoverPage from "./DiscoverPage";
import PreferencesPage from "./PreferencesPage";

type Job = { id: string; kind: string; label: string; status: string; stage: string };
const server = vi.hoisted(() => ({
  jobs: [] as Record<string, unknown>[],
  firstRun: false,
  prefs: {} as Record<string, unknown>,
  posts: [] as string[],
}));

const PREFS = {
  titles: [], equivalent_titles: [], title_keywords: [], min_level: "", skill_terms: [], industries: [], admired_companies: [],
  about_me: "", home_location: "", radius_miles: 0, anchor_cities: [], allowed_cities: [], remote_states: [], relocation: "yes",
  remote_country: "US", base_floor: 0, exclusions: [], recency_days: 14, count: 5, depth: "standard", sources: ["targets"], linkedin_direct: false,
};
const account = (site: string, label: string) => ({
  site, label, connected: false, login_optional: false, ready: false, cooldown_until: null, cooldown_reason: "", budget: { search: 10, detail: 20 }, last_run: null,
});
const makeJob = (id: string, kind: string, label: string, stage: string): Job & Record<string, unknown> => ({
  id, kind, label, stage, status: "running", project_id: null, stages_seen: [stage], error: null, hint: null, deny: [], created: "", elapsed: 1, line_count: 0, result: null,
});

vi.mock("@/lib/api/client", () => ({
  withToken: (u: string) => u,
  api: {
    get: async (path: string) => {
      if (path === "/api/jobs") return server.jobs;
      if (path.endsWith("/preferences")) return server.prefs;
      if (path.endsWith("/targets")) return { targets: [], max: 100 };
      if (path.endsWith("/readiness")) {
        return {
          tier: "full", has_profile: true, has_resume: true, first_run: server.firstRun, accounts: [account("linkedin", "LinkedIn"), account("indeed", "Indeed")],
          options: { counts: [3, 5], depths: [], sources: ["targets"], clusters: {} },
        };
      }
      return path === "/api/settings" ? {} : [];
    },
    post: async (path: string) => {
      server.posts.push(path);
      const job = path.endsWith("/connect")
        ? makeJob("login", "job_search_login", "Sign in to LinkedIn in the browser window", "waiting for sign-in")
        : path.endsWith("/draft")
          ? makeJob("draft", "job_search_draft", "Drafting", "profiling")
          : path.endsWith("/search")
            ? makeJob("search", "job_search", "Searching", "sweeping")
            : null;
      if (job) server.jobs = [job];
      return job ?? { cancelled: ["login"] };
    },
  },
}));

const streams: Record<string, Record<string, (e: { data: string }) => void>> = {};
class FakeEventSource {
  onerror: unknown = null;
  private id: string;
  constructor(url: string) {
    this.id = url.split("/")[3];
    streams[this.id] = {};
  }
  addEventListener(name: string, fn: (e: { data: string }) => void) {
    streams[this.id][name] = fn;
  }
  close() {}
}

const end = (id: string, status: string) =>
  act(async () => {
    const job = { ...server.jobs.find((j) => j.id === id), status };
    server.jobs = server.jobs.filter((j) => j.id !== id);
    streams[id].end({ data: JSON.stringify(job) });
  });

function open(path: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[path]}>
        <JobCenter>
          <Link to="/discover">go discover</Link>
          <Link to="/prefs">go prefs</Link>
          <Routes>
            <Route path="/discover" element={<DiscoverPage />} />
            <Route path="/prefs" element={<PreferencesPage />} />
          </Routes>
        </JobCenter>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.stubGlobal("EventSource", FakeEventSource);
  Object.assign(server, { jobs: [], firstRun: false, prefs: { ...PREFS }, posts: [] });
  for (const id of Object.keys(streams)) delete streams[id];
});

describe("signing in to a job site", () => {
  it("offers Cancel sign-in only while a sign-in is under way", async () => {
    open("/prefs");
    const [connect] = await screen.findAllByRole("button", { name: "Connect" });
    expect(screen.queryByRole("button", { name: "Cancel sign-in" })).toBeNull();

    await userEvent.click(connect);
    expect(await screen.findAllByRole("button", { name: "Cancel sign-in" })).toHaveLength(1);
    expect(connect).toBeDisabled();

    await end("login", "cancelled");
    expect(screen.queryByRole("button", { name: "Cancel sign-in" })).toBeNull();
    expect(connect).toBeEnabled();
  });

  it("shows a sign-in that was already running when the page loaded", async () => {
    server.jobs = [makeJob("login", "job_search_login", "Sign in to Indeed in the browser window", "waiting for sign-in")];
    open("/prefs");
    expect(await screen.findByRole("button", { name: "Cancel sign-in" })).toBeInTheDocument();
  });

  it("does not offer it for other jobs", async () => {
    server.jobs = [makeJob("search", "job_search", "Searching", "sweeping")];
    open("/prefs");
    await screen.findAllByRole("button", { name: "Connect" });
    await waitFor(() => expect(streams.search).toBeDefined());
    expect(screen.queryByRole("button", { name: "Cancel sign-in" })).toBeNull();
  });
});

describe("the first visit", () => {
  it("says it is reading the resume, survives a change of page, then searches once", async () => {
    server.firstRun = true;
    open("/discover");
    expect(await screen.findByText(/no search is running yet/i)).toBeInTheDocument();

    await userEvent.click(screen.getByText("go prefs"));
    await screen.findByLabelText("Titles to search");
    await userEvent.click(screen.getByText("go discover"));
    expect(await screen.findByText(/no search is running yet/i)).toBeInTheDocument();
    expect(server.posts).toEqual(["/api/job-search/preferences/draft"]);

    await end("draft", "succeeded");
    expect(await screen.findByText("Looking for openings")).toBeInTheDocument();
    expect(server.posts).toEqual(["/api/job-search/preferences/draft", "/api/job-search/search"]);
  });
});

describe("drafting preferences while the form is open", () => {
  it("fills the untouched fields and keeps unsaved edits", async () => {
    open("/prefs");
    await userEvent.type(await screen.findByLabelText("About you"), "Prefers retail");
    await userEvent.click(screen.getByRole("button", { name: /fill empty fields/i }));
    await waitFor(() => expect(streams.draft).toBeDefined());
    server.prefs = { ...PREFS, titles: ["Director, Analytics"] };
    await end("draft", "succeeded");
    await waitFor(() => expect(screen.getByLabelText("Titles to search")).toHaveValue("Director, Analytics"));
    expect(screen.getByLabelText("About you")).toHaveValue("Prefers retail");
  });
});
