import React from "react";
import { describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { AnimatedSwitch, Badge } from "@/components/ui/primitives";

describe("UI Design System Primitives", () => {
  it("renders compliance status badges accurately", () => {
    render(
      <div>
        <Badge variant="pass">PASS</Badge>
        <Badge variant="fail">FAIL</Badge>
        <Badge variant="unknown">NOT DETECTED</Badge>
        <Badge variant="review">NEEDS REVIEW</Badge>
      </div>
    );
    expect(screen.getByText("PASS")).toBeTruthy();
    expect(screen.getByText("FAIL")).toBeTruthy();
    expect(screen.getByText("NOT DETECTED")).toBeTruthy();
    expect(screen.getByText("NEEDS REVIEW")).toBeTruthy();
  });

  it("toggles AnimatedSwitch and displays ON/OFF indicator", () => {
    const onChange = vi.fn();
    render(
      <AnimatedSwitch
        checked={true}
        onChange={onChange}
        label="Building Compliance Rule Engine"
      />
    );
    expect(screen.getByText("ON")).toBeTruthy();
    const sw = screen.getByRole("switch", {
      name: "Building Compliance Rule Engine",
    });
    fireEvent.click(sw);
    expect(onChange).toHaveBeenCalledWith(false);
  });
});
