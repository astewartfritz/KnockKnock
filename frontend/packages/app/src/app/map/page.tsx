"use client";
import React, { useState, useCallback } from "react";
import Link from "next/link";
import { MapView, SerendipitySlider, LoadingSpinner, EmptyState, updateSlider } from "@knock/shared";
import type { ScoredKnock } from "@knock/shared";
import { BottomNav } from "../../components/BottomNav";
import { useLiveKnocks } from "../../lib/useLiveKnocks";
import { getUserId, isSignedIn } from "../../lib/session";

const DEMO_KNOCKS: ScoredKnock[] = [
  { event_id: "1", event_name: "Joe's Pizza", category: "food", distance_miles: 0.3, score: 0.92, precision: 0.88, explain: "People like you love this" },
  { event_id: "2", event_name: "Sunday Jazz", category: "music", distance_miles: 1.2, score: 0.85, precision: 0.72, explain: "Popular nearby" },
  { event_id: "3", event_name: "Farmers Market", category: "food", distance_miles: 0.8, score: 0.78, precision: 0.65, explain: "Weekend favorite" },
  { event_id: "4", event_name: "Hike Cleanup", category: "outdoors", distance_miles: 3.1, score: 0.71, precision: 0.58, explain: "Getting buzz" },
  { event_id: "5", event_name: "Art Opening", category: "arts", distance_miles: 1.5, score: 0.65, precision: 0.42, explain: "Try something new" },
  { event_id: "6", event_name: "Yoga in Park", category: "wellness", distance_miles: 0.6, score: 0.59, precision: 0.35, explain: "People your age are into it" },
];

export default function MapPage() {
  const { knocks, loading, error, signedIn } = useLiveKnocks();
  const [slider, setSlider] = useState(0.3);

  const displayKnocks = signedIn ? knocks : DEMO_KNOCKS;

  const handleSliderChange = useCallback(async (value: number) => {
    setSlider(value);
    const userId = getUserId();
    if (userId) {
      try {
        await updateSlider(userId, value);
      } catch {
        // non-fatal — slider still updates locally
      }
    }
  }, []);

  const handleKnockTap = useCallback((eventId: string) => {
    window.open(`/event/${eventId}`, "_self");
  }, []);

  return (
    <div className="space-y-4 pb-24">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold text-gray-900">Nearby</h1>
        <Link href="/profile" className="text-sm text-gray-500 hover:text-gray-700">
          Profile
        </Link>
      </div>

      {!signedIn && (
        <div className="p-3 bg-indigo-50 text-indigo-700 rounded-xl text-sm">
          Previewing demo knocks —{" "}
          <Link href="/signup" className="underline font-medium">
            sign up
          </Link>{" "}
          to see what's really nearby.
        </div>
      )}

      {signedIn && loading ? (
        <LoadingSpinner label="Finding knocks near you..." />
      ) : signedIn && error ? (
        <div className="p-3 bg-red-50 text-red-700 rounded-xl text-sm">{error}</div>
      ) : displayKnocks.length === 0 ? (
        <EmptyState icon="🗺️" title="Nothing nearby right now" description="Try widening your serendipity slider." />
      ) : (
        <MapView
          center={[34.0522, -118.2437]}
          knocks={displayKnocks}
          onKnockTap={handleKnockTap}
          height="calc(100vh - 280px)"
        />
      )}

      <div className="bg-white p-3 rounded-xl border border-gray-200">
        <SerendipitySlider value={slider} onChange={handleSliderChange} />
      </div>

      <BottomNav />
    </div>
  );
}
