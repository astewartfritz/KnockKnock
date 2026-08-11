/**
 * The knock card is what a person actually reads and acts on, so what it says
 * about a match and which handler each button reaches matter.
 */
import React from "react";
import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { KnockCard } from "./KnockCard";
import type { ScoredKnock } from "../types";

const knock: ScoredKnock = {
  event_id: "evt-1",
  event_name: "Joe's Pizza",
  category: "food",
  distance_miles: 0.34,
  score: 0.92,
  precision: 0.88,
  explain: "People like you in your area love Joe's Pizza",
};

describe("what it shows", () => {
  it("names the event, its category and why it was surfaced", () => {
    render(<KnockCard knock={knock} />);
    expect(screen.getByText("Joe's Pizza")).toBeInTheDocument();
    expect(screen.getByText("food")).toBeInTheDocument();
    expect(screen.getByText(knock.explain)).toBeInTheDocument();
  });

  it("renders the score as a whole percentage", () => {
    render(<KnockCard knock={knock} />);
    expect(screen.getByText("92%")).toBeInTheDocument();
  });

  it("rounds distance to one decimal rather than showing raw floats", () => {
    render(<KnockCard knock={knock} />);
    expect(screen.getByText("0.3 miles away")).toBeInTheDocument();
  });

  it("copes with a category it has no icon for", () => {
    render(<KnockCard knock={{ ...knock, category: "unheard-of" }} />);
    expect(screen.getByText("unheard-of")).toBeInTheDocument();
  });
});

describe("what it does", () => {
  it("passes the event id to each handler", async () => {
    const onSave = vi.fn();
    const onNavigate = vi.fn();
    const onDismiss = vi.fn();
    render(
      <KnockCard knock={knock} onSave={onSave} onNavigate={onNavigate} onDismiss={onDismiss} />
    );

    await userEvent.click(screen.getByRole("button", { name: "Go" }));
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    await userEvent.click(screen.getByRole("button", { name: "Not for me" }));

    expect(onNavigate).toHaveBeenCalledWith("evt-1");
    expect(onSave).toHaveBeenCalledWith("evt-1");
    expect(onDismiss).toHaveBeenCalledWith("evt-1");
  });

  it("hides actions it wasn't given, so nothing dead is on screen", () => {
    render(<KnockCard knock={knock} onSave={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Save" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Go" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Not for me" })).not.toBeInTheDocument();
  });

  it("still shows name and score in compact form", () => {
    render(<KnockCard knock={knock} compact />);
    expect(screen.getByText("Joe's Pizza")).toBeInTheDocument();
    expect(screen.getByText("92%")).toBeInTheDocument();
  });
});
