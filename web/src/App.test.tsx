// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import App from "./App";
import { sampleReport } from "./demo";
import { isScanReport } from "./types";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("Phase 4 dashboard", () => {
  it("accepts a genuine JSON-shape report and rejects broken objects", () => {
    expect(isScanReport(sampleReport)).toBe(true);
    expect(isScanReport({ repository: "fake", findings: [] })).toBe(false);
  });

  it("shows an explicitly labeled sample, and navigation works", () => {
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true })));
    render(<App />);
    expect(screen.getByRole("heading", { name: "Understand every change." })).toBeTruthy();
    expect(screen.getByText("Previewing sample data.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Change analysis" }));
    expect(screen.getByText("Findings and impacted files")).toBeTruthy();
    expect(screen.getByText("Function verify_token gained a required argument.")).toBeTruthy();
  });

  it("requires a repository path before starting local analysis", () => {
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true })));
    render(<App />);
    const button = screen.getByRole("button", { name: "Run analysis" }) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    fireEvent.change(screen.getByRole("textbox", { name: "Repository path" }), {
      target: { value: "C:\\projects\\example" },
    });
    expect(button.disabled).toBe(false);
  });

  it("loads a real API response into the dashboard", async () => {
    vi.stubGlobal("fetch", vi.fn(async (request: string) => {
      if (request === "/api/health") return { ok: true };
      return { ok: true, json: async () => ({ ...sampleReport, repository: "actual-repo" }) };
    }));
    render(<App />);
    fireEvent.change(screen.getByRole("textbox", { name: "Repository path" }), {
      target: { value: "C:\\projects\\actual-repo" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
    await waitFor(() => expect(screen.queryAllByText("actual-repo").length).toBeGreaterThan(0));
  });

  it("changes the appearance without a server", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new Error("offline"); }));
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "Toggle appearance" }));
    await waitFor(() => expect(document.documentElement.dataset.theme).toBe("dark"));
  });
});


describe("Real Git demo controls", () => {
  it("prepares staged demo through local API and scans the repaired state", async () => {
    const demoToken = "demo-session-token";
    const realReport = { ...sampleReport, repository: "patch-docket-demo", staged_files: 1 };
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      if (url === "/api/health") return { ok: true };
      if (url === "/api/demo/prepare") return {
        ok: true, json: async () => ({
          demo_token: demoToken,
          repository_path: "C:\\temp\\patch-docket-demo",
          scenario: "intentional_argument_mismatch",
          report: realReport,
        }),
      };
      if (url === "/api/demo/fix") return {
        ok: true, json: async () => ({
          demo_token: demoToken,
          repository_path: "C:\\temp\\patch-docket-demo",
          scenario: "repaired_caller",
          report: {
            ...realReport, staged_files: 2,
            possible_call_mismatches: [],
            summary: { ...realReport.summary, staged_files: 2, possible_call_mismatches: 0 },
          },
        }),
      };
      throw new Error("Unexpected API request");
    }));
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "Generate real test project" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Apply fix & rescan" })).toBeTruthy());
    fireEvent.click(screen.getByRole("button", { name: "Apply fix & rescan" }));
    await waitFor(() => expect(screen.getByText("Repair scanned")).toBeTruthy());
    expect(screen.queryByText("Previewing sample data.")).toBeNull();
  });
});
