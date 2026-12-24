import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, expect, it, vi } from "vitest";
import NewProjectPage from "./NewProjectPage";

const post = vi.hoisted(() => vi.fn());
vi.mock("@/lib/api/client", async (original) => ({ ...(await original<object>()), api: { post } }));
vi.mock("@/features/jobs/JobCenter", () => ({ useJobs: () => ({ track: vi.fn() }) }));
vi.mock("@/lib/api/queries", async (original) => ({
  ...(await original<object>()),
  useSystem: () => ({ data: { onboarding_needed: false, templates: [] } }),
  useSettings: () => ({ data: { default_template: "classic" } }),
}));

const LINK = "https://careers.example.com/jobs/1";
const TEXT = "Head of Data\nYou will lead the data team and report to the COO.";

const show = () => {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <NewProjectPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return screen.getByLabelText<HTMLTextAreaElement>("Job posting text");
};
const create = () => screen.getByRole("button", { name: /create my resume/i });

beforeEach(() => {
  post.mockReset();
});

it("reads a pasted link and fills in the posting, company and role", async () => {
  post.mockResolvedValue({ text: TEXT, company: "Example", role: "Head of Data", url: LINK });
  const box = show();
  fireEvent.change(box, { target: { value: `${LINK} ` } });
  expect(create()).toBeDisabled();
  await waitFor(() => expect(box.value).toBe(TEXT));
  expect(post).toHaveBeenCalledWith("/api/projects/read-link", { url: LINK });
  expect(screen.getByLabelText("Company")).toHaveValue("Example");
  expect(create()).toBeEnabled();
});

it("explains a link it cannot read and leaves the box ready for the text", async () => {
  post.mockRejectedValue(new Error("Copy the posting's text and paste it instead."));
  const box = show();
  fireEvent.change(box, { target: { value: LINK } });
  await screen.findByText("Copy the posting's text and paste it instead.");
  expect(box.value).toBe("");
});

it("does not treat text that mentions a link as a link", async () => {
  post.mockResolvedValue({ company: "", role: "" });
  const box = show();
  fireEvent.change(box, { target: { value: `${TEXT} See ${LINK}` } });
  await waitFor(() => expect(post).toHaveBeenCalled());
  expect(post.mock.calls.every(([path]) => path === "/api/projects/guess")).toBe(true);
  expect(create()).toBeEnabled();
});
