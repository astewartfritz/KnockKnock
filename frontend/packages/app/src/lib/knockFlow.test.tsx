/**
 * Location fallback, feedback dispatch, and the live feed hook.
 */
import React from "react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, act, waitFor } from "@testing-library/react";
import { setToken } from "@knock/shared";
import { getCurrentPosition } from "./geo";
import { dispatchFeedback } from "./knockActions";
import { useLiveKnocks } from "./useLiveKnocks";
import { setUserId } from "./session";

const evaluateKnocks = vi.hoisted(() => vi.fn());
const sendKnock = vi.hoisted(() => vi.fn());
const submitFeedback = vi.hoisted(() => vi.fn());

vi.mock("@knock/shared", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@knock/shared")>()),
  evaluateKnocks,
  sendKnock,
  submitFeedback,
}));

const FALLBACK: [number, number] = [34.0522, -118.2437];

beforeEach(() => {
  evaluateKnocks.mockReset().mockResolvedValue({ knocks: [], cluster_id: null });
  sendKnock.mockReset().mockResolvedValue({ knock_id: "k1" });
  submitFeedback.mockReset().mockResolvedValue({});
  setUserId("u1");
  setToken("user", "t");
});

describe("locating the user", () => {
  it("uses the browser position when it's available", async () => {
    vi.stubGlobal("navigator", {
      geolocation: {
        getCurrentPosition: (ok: any) => ok({ coords: { latitude: 51.5, longitude: -0.1 } }),
      },
    });
    expect(await getCurrentPosition()).toEqual([51.5, -0.1]);
  });

  it("falls back when the user denies location", async () => {
    vi.stubGlobal("navigator", {
      geolocation: { getCurrentPosition: (_ok: any, fail: any) => fail(new Error("denied")) },
    });
    // A denied prompt should still leave something to look at.
    expect(await getCurrentPosition()).toEqual(FALLBACK);
  });

  it("falls back when the browser has no geolocation at all", async () => {
    vi.stubGlobal("navigator", {});
    expect(await getCurrentPosition()).toEqual(FALLBACK);
  });
});

describe("reacting to a knock", () => {
  it("dispatches a knock first, because feedback needs a real knock id", async () => {
    await dispatchFeedback("evt-1", "saved");
    expect(sendKnock).toHaveBeenCalledWith("evt-1", "manual");
    expect(submitFeedback).toHaveBeenCalledWith("k1", "saved");
  });

  it("skips the dispatch when the knock id is already known", async () => {
    await dispatchFeedback("evt-1", "saved", "existing-knock");
    expect(sendKnock).not.toHaveBeenCalled();
    expect(submitFeedback).toHaveBeenCalledWith("existing-knock", "saved");
  });

  it("refuses when signed out rather than calling the API", async () => {
    setToken("user", null);
    await expect(dispatchFeedback("evt-1", "saved")).rejects.toThrow(/signed in/i);
    expect(sendKnock).not.toHaveBeenCalled();
  });
});

function Feed() {
  const { knocks, loading, signedIn, react } = useLiveKnocks();
  return (
    <div>
      <output data-testid="signedIn">{String(signedIn)}</output>
      <output data-testid="loading">{String(loading)}</output>
      <output data-testid="count">{knocks.length}</output>
      <button onClick={() => react("evt-1", "dismissed")}>dismiss</button>
    </div>
  );
}

describe("the live feed", () => {
  it("doesn't call the API when signed out", async () => {
    setToken("user", null);
    render(<Feed />);
    await waitFor(() => expect(screen.getByTestId("loading").textContent).toBe("false"));
    expect(screen.getByTestId("signedIn").textContent).toBe("false");
    expect(evaluateKnocks).not.toHaveBeenCalled();
  });

  it("loads scored knocks when signed in", async () => {
    vi.stubGlobal("navigator", {});      // fall back to the demo area
    evaluateKnocks.mockResolvedValue({
      knocks: [{ event_id: "evt-1" }, { event_id: "evt-2" }], cluster_id: "c1",
    });
    render(<Feed />);
    await waitFor(() => expect(screen.getByTestId("count").textContent).toBe("2"));
    expect(evaluateKnocks).toHaveBeenCalledWith(...FALLBACK);
  });

  it("removes a card as soon as it's dismissed", async () => {
    vi.stubGlobal("navigator", {});
    evaluateKnocks.mockResolvedValue({
      knocks: [{ event_id: "evt-1" }, { event_id: "evt-2" }], cluster_id: null,
    });
    render(<Feed />);
    await waitFor(() => expect(screen.getByTestId("count").textContent).toBe("2"));

    await act(async () => { screen.getByText("dismiss").click(); });
    // Optimistic: the card goes without waiting for the round trip.
    expect(screen.getByTestId("count").textContent).toBe("1");
    expect(submitFeedback).toHaveBeenCalled();
  });

  it("keeps the card dismissed even if recording the feedback fails", async () => {
    vi.stubGlobal("navigator", {});
    evaluateKnocks.mockResolvedValue({ knocks: [{ event_id: "evt-1" }], cluster_id: null });
    sendKnock.mockRejectedValue(new Error("offline"));
    render(<Feed />);
    await waitFor(() => expect(screen.getByTestId("count").textContent).toBe("1"));

    await act(async () => { screen.getByText("dismiss").click(); });
    expect(screen.getByTestId("count").textContent).toBe("0");
  });

  it("surfaces an error instead of hanging on the spinner", async () => {
    vi.stubGlobal("navigator", {});
    evaluateKnocks.mockRejectedValue({ detail: "Server exploded" });
    render(<Feed />);
    await waitFor(() => expect(screen.getByTestId("loading").textContent).toBe("false"));
  });
});
