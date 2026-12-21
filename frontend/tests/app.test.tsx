import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import LandingPage from "@/app/page";
import PricingPage from "@/app/pricing/page";
import { statusTone, formatDate } from "@/lib/utils";

describe("BuildWitness Frontend", () => {
  it("renders the landing page hero, workflow loop, and trust guarantees", () => {
    render(<LandingPage />);
    expect(screen.getAllByText(/BuildWitness/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/The BuildWitness Loop/i)).toBeInTheDocument();
    expect(screen.getByText("CAPTURE")).toBeInTheDocument();
    expect(screen.getByText(/Built for developers who hate fake hype/i)).toBeInTheDocument();
  });

  it("renders the transparent pricing tiers", () => {
    render(<PricingPage />);
    expect(screen.getByText("Free")).toBeInTheDocument();
    expect(screen.getByText("Pro")).toBeInTheDocument();
    expect(screen.getByText("Team")).toBeInTheDocument();
    expect(screen.getByText("$29")).toBeInTheDocument();
  });

  it("formats status badges and dates accurately", () => {
    expect(statusTone("approved")).toContain("emerald");
    expect(statusTone("failed")).toContain("rose");
    expect(formatDate(null)).toBe("—");
  });
});
