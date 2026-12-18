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
    await waitFor(() => expect(screen.getByText("Live Git scan")).toBeTruthy());
    expect(screen.getByText("actual-repo")).toBeTruthy();
  });

  it("changes the appearance without a server", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new Error("offline"); }));
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "Toggle appearance" }));
    await waitFor(() => expect(document.documentElement.dataset.theme).toBe("dark"));
  });
});
