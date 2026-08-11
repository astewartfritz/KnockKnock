/**
 * The serendipity slider.
 *
 * It used to start at a hardcoded 0.3 whatever the user had saved, and
 * changing it wrote to the server without re-scoring anything on screen — so
 * it both misreported the setting and looked broken until a reload. Both
 * halves are covered here.
 */
import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, act, waitFor } from "@testing-library/react";
import { setToken } from "@knock/shared";
import { useSerendipity } from "./useSerendipity";
import { setUserId } from "./session";

const getProfile = vi.hoisted(() => vi.fn());
const updateSlider = vi.hoisted(() => vi.fn());

vi.mock("@knock/shared", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@knock/shared")>()),
  getProfile,
  updateSlider,
}));

function Harness({ onCommitted }: { onCommitted?: () => void }) {
  const { value, change, saving } = useSerendipity(onCommitted);
  return (
    <div>
      <output data-testid="value">{value}</output>
      <output data-testid="saving">{String(saving)}</output>
      <button onClick={() => change(0.9)}>set</button>
    </div>
  );
}

beforeEach(() => {
  getProfile.mockReset().mockResolvedValue({ serendipity_slider: 0.75 });
  updateSlider.mockReset().mockResolvedValue({ serendipity_slider: 0.9 });
  setUserId("u1");
  setToken("user", "t");
});

afterEach(() => {
  vi.useRealTimers();
});

describe("initial value", () => {
  it("shows what the account actually has saved", async () => {
    render(<Harness />);
    await waitFor(() => expect(screen.getByTestId("value").textContent).toBe("0.75"));
  });

  it("falls back to the default when the profile can't be read", async () => {
    getProfile.mockRejectedValue(new Error("offline"));
    render(<Harness />);
    await waitFor(() => expect(screen.getByTestId("value").textContent).toBe("0.3"));
  });

  it("doesn't ask for a profile when signed out", async () => {
    setToken("user", null);
    render(<Harness />);
    await waitFor(() => expect(screen.getByTestId("value").textContent).toBe("0.3"));
    expect(getProfile).not.toHaveBeenCalled();
  });
});

describe("changing it", () => {
  it("moves immediately, before anything is saved", async () => {
    vi.useFakeTimers();
    render(<Harness />);
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });

    act(() => { screen.getByText("set").click(); });
    // Responsive while dragging: no waiting on the network.
    expect(screen.getByTestId("value").textContent).toBe("0.9");
    expect(updateSlider).not.toHaveBeenCalled();
  });

  it("saves once after the drag settles, not once per step", async () => {
    vi.useFakeTimers();
    render(<Harness />);
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });

    act(() => {
      screen.getByText("set").click();
      screen.getByText("set").click();
      screen.getByText("set").click();
    });
    await act(async () => { await vi.advanceTimersByTimeAsync(500); });

    expect(updateSlider).toHaveBeenCalledTimes(1);
    expect(updateSlider).toHaveBeenCalledWith("u1", 0.9);
  });

  it("re-scores the feed once the new value is saved", async () => {
    // The actual bug: the value was persisted and nothing on screen changed.
    vi.useFakeTimers();
    const onCommitted = vi.fn();
    render(<Harness onCommitted={onCommitted} />);
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });

    act(() => { screen.getByText("set").click(); });
    expect(onCommitted).not.toHaveBeenCalled();     // not before the save

    await act(async () => { await vi.advanceTimersByTimeAsync(500); });
    expect(onCommitted).toHaveBeenCalledTimes(1);   // and exactly once after
  });

  it("keeps the user's choice even if saving fails", async () => {
    vi.useFakeTimers();
    updateSlider.mockRejectedValue(new Error("500"));
    render(<Harness />);
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });

    act(() => { screen.getByText("set").click(); });
    await act(async () => { await vi.advanceTimersByTimeAsync(500); });

    expect(screen.getByTestId("value").textContent).toBe("0.9");
    expect(screen.getByTestId("saving").textContent).toBe("false");
  });

  it("does not call the server when signed out", async () => {
    vi.useFakeTimers();
    setToken("user", null);
    render(<Harness />);
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });

    act(() => { screen.getByText("set").click(); });
    await act(async () => { await vi.advanceTimersByTimeAsync(500); });

    expect(screen.getByTestId("value").textContent).toBe("0.9");  // local preview still moves
    expect(updateSlider).not.toHaveBeenCalled();
  });
});
