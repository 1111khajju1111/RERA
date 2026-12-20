import React from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { CoverageBadge, StatusBadge, STATUS_PLAIN } from "@/components/ui/primitives";
import { WorkflowStepper } from "@/components/WorkflowStepper";
import { JurisdictionSelector } from "@/components/JurisdictionSelector";
import { fmt } from "@/features/evaluation/EvalCharts";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("Monochrome status system", () => {
  it("pairs every status with a word, an icon and a distinct pattern class", () => {
    const statuses = ["PASS", "FAIL", "NOT DETECTED", "NEEDS REVIEW", "NOT APPLICABLE"];
    const { container } = render(<div>{statuses.map((s) => <StatusBadge key={s} status={s} />)}</div>);
    const chips = Array.from(container.querySelectorAll("[data-status]"));
    expect(chips).toHaveLength(5);
    const classes = chips.map((c) => Array.from(c.classList).find((k) => k.startsWith("status-")));
    expect(new Set(classes).size).toBe(5); // no two statuses look alike
    chips.forEach((c) => expect(c.querySelector("svg")).toBeTruthy());
    expect(screen.getByText("Not detected").closest("[title]")?.getAttribute("title")).toBe(STATUS_PLAIN["NOT DETECTED"]);
  });

  it("labels coverage honestly", () => {
    render(<div><CoverageBadge status="NOT AVAILABLE" /><CoverageBadge status="NEEDS REVIEW" /><CoverageBadge status="VERIFIED" /><CoverageBadge status="NOT VERIFIED" /></div>);
    expect(screen.getByText("Not available")).toBeTruthy();
    expect(screen.getByText("Needs human review")).toBeTruthy();
    expect(screen.getByText("Source listed, not verified")).toBeTruthy();
    expect(screen.getByText("Rules verified")).toBeTruthy();
  });
});

describe("Metric formatting", () => {
  it("never invents a number for missing metrics", () => {
    expect(fmt(null)).toBe("Not enough data");
    expect(fmt(undefined)).toBe("Not enough data");
    expect(fmt(Number.NaN)).toBe("Not enough data");
    expect(fmt(0.91234)).toBe("0.912");
    expect(fmt(12)).toBe("12");
  });
});

describe("Guided workflow", () => {
  it("highlights the first unfinished step and opens it", () => {
    const onOpen = vi.fn();
    render(
      <WorkflowStepper
        onOpen={onOpen}
        steps={[
          { key: "a", title: "Create project", hint: "h1", done: true },
          { key: "b", title: "Upload drawing", hint: "Upload your building drawing.", done: false, target: "cad" },
          { key: "c", title: "Run compliance check", hint: "h3", done: false, target: "compliance" },
        ]}
      />
    );
    expect(screen.getByText("Step 2 of 3 · 1 done")).toBeTruthy();
    expect(screen.getByText("Upload your building drawing.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Go to this step" }));
    expect(onOpen).toHaveBeenCalledWith(expect.objectContaining({ key: "b" }));
  });
});

describe("India location selector", () => {
  const payload = {
    total_states: 28,
    total_union_territories: 8,
    coverage_summary: {},
    status_definitions: {},
    notice: "",
    items: [
      { code: "MH", iso_code: "IN-MH", name: "Maharashtra", kind: "STATE", capital: "Mumbai", rule_set_keys: [],
        cities: [{ name: "Pune", local_authorities: ["Pune Municipal Corporation"], reference_only: true }],
        coverage: { code: "MH", status: "NEEDS REVIEW", plain_message: "Not confirmed yet.", state_rule_count: 12, state_verified_rule_count: 0, state_document_count: 1, central_rule_count: 1, rule_categories: [], physical_rules_available: true } },
      { code: "LD", iso_code: "IN-LD", name: "Lakshadweep", kind: "UT", capital: "Kavaratti", rule_set_keys: [],
        cities: [{ name: "Kavaratti", local_authorities: [], reference_only: true }],
        coverage: { code: "LD", status: "NOT AVAILABLE", plain_message: "Rules not yet verified for this jurisdiction. Manual regulatory review is required.", state_rule_count: 0, state_verified_rule_count: 0, state_document_count: 0, central_rule_count: 1, rule_categories: [], physical_rules_available: false } },
    ],
  };

  it("searches places and explains coverage after choosing one", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify(payload), { status: 200, headers: { "content-type": "application/json" } })
    );
    const onChange = vi.fn();
    const qc = new QueryClient();
    const { rerender } = render(
      <QueryClientProvider client={qc}><JurisdictionSelector value={{ state_code: null, city: null, local_authority: null }} onChange={onChange} /></QueryClientProvider>
    );
    fireEvent.click(screen.getByTestId("state-selector"));
    await waitFor(() => expect(screen.getByText("Lakshadweep")).toBeTruthy());
    fireEvent.change(screen.getByPlaceholderText("Search a state, UT or city"), { target: { value: "kava" } });
    expect(screen.queryByText("Maharashtra")).toBeNull();
    fireEvent.click(screen.getByText("Lakshadweep"));
    expect(onChange).toHaveBeenCalledWith({ state_code: "LD", city: null, local_authority: null });
    rerender(
      <QueryClientProvider client={qc}><JurisdictionSelector value={{ state_code: "LD", city: null, local_authority: null }} onChange={onChange} /></QueryClientProvider>
    );
    expect(screen.getByTestId("coverage-note").textContent).toContain("Rules not yet verified for this jurisdiction");
  });
});
