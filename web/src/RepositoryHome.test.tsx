// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import RepositoryHome from "./RepositoryHome";
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const mock = {
  repository: { full_name: "pallets/flask", description: "Framework",
    url: "https://github.com/pallets/flask", stars: 100, default_branch: "main" },
  architecture: { tracked_file_count: 3, tree_truncated: false,
    technologies: ["Python package"], languages: [{ name: "Python", files: 2 }],
    components: [{ name: "src", file_count: 2, languages: ["Python"] }] },
  commits: [{ sha: "a".repeat(40), short_sha: "aaaaaaa",
    date: "2026-12-01T00:00:00Z", message: "Update request handler",
    url: "https://github.com/pallets/flask/commit/" + "a".repeat(40),
    stats: { additions: 300, deletions: 40, files_changed: 7 },
    review: { level: "moderate", reasons: ["Moderate patch"],
              test_files_touched: false, basis: "Heuristic" } }],
  assessment: { result: "not_verified", message: "Not checked" },
};
describe("public repository landing", () => {
  it("shows one search box, no advanced clutter", () => {
    render(<RepositoryHome />);
    expect(screen.getByRole("heading", { name: /Understand what changed/i })).toBeTruthy();
    expect(screen.getByRole("textbox", { name: "Public GitHub repository URL" })).toBeTruthy();
    expect((screen.getByRole("button", { name: /Analyze repo/ }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByRole("button", { name: /Local analysis/ })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Copy CLI install command" })).toBeTruthy();
    expect(screen.getByText("npm install -g patch-docket-cli@0.6.1")).toBeTruthy();
  });
  it("loads actual API report and preserves honest readiness status", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, json: async () => mock })));
    render(<RepositoryHome />);
    fireEvent.change(screen.getByRole("textbox", { name: "Public GitHub repository URL" }), {
      target: { value: "pallets/flask" },
    });
    fireEvent.change(screen.getByLabelText("Commit history"), {target:{value:"10"}});
    fireEvent.click(screen.getByRole("button", { name: /Analyze repo/ }));
    await waitFor(() => expect(screen.getByText("pallets/flask")).toBeTruthy());
    expect(vi.mocked(fetch)).toHaveBeenCalledWith("/api/public/analyze", expect.objectContaining({body:JSON.stringify({repository_url:"pallets/flask",recent_commits:10})}));
    expect(screen.getByText("Architecture overview")).toBeTruthy();
    expect(screen.getByText("Release readiness: not verified")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Update request handler/ }));
    expect(screen.getByText("Moderate patch")).toBeTruthy();
  });
  it("shows readable upstream errors", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ({
      ok: false, status: 429, json: async () => ({ detail: "GitHub API rate limit reached" }),
    })));
    render(<RepositoryHome />);
    fireEvent.change(screen.getByRole("textbox", { name: "Public GitHub repository URL" }), {
      target: { value: "psf/requests" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Analyze repo/ }));
    await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("rate limit"));
  });
});
