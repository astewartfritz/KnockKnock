"use client";
import React, { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { KnockCard, MapView, SerendipitySlider, EmptyState } from "@knock/shared";
import type { ScoredKnock } from "@knock/shared";
import { BottomNav } from "../../components/BottomNav";

const DEMO_KNOCKS: ScoredKnock[] = [
  { event_id: "1", event_name: "Joe's Pizza", category: "food", distance_miles: 0.3, score: 0.92, precision: 0.88, explain: "People like you in your area love Joe's Pizza" },
  { event_id: "2", event_name: "Sunday Jazz at The Yard", category: "music", distance_miles: 1.2, score: 0.85, precision: 0.72, explain: "Popular with your age group nearby" },
  { event_id: "3", event_name: "Farmers Market", category: "food", distance_miles: 0.8, score: 0.78, precision: 0.65, explain: "People in your area go here on weekends" },
  { event_id: "4", event_name: "Hiking Trail Cleanup", category: "outdoors", distance_miles: 3.1, score: 0.71, precision: 0.58, explain: "People like you are curious about this" },
  { event_id: "5", event_name: "Art Gallery Opening", category: "arts", distance_miles: 1.5, score: 0.65, precision: 0.42, explain: "Not your usual thing, but getting buzz" },
  { event_id: "6", event_name: "Yoga in the Park", category: "wellness", distance_miles: 0.6, score: 0.59, precision: 0.35, explain: "Try something different — people your age are into it" },
];

export default function FeedPage() {
  const [knocks, setKnocks] = useState<ScoredKnock[]>(DEMO_KNOCKS);
  const [slider, setSlider] = useState(0.3);
  const [view, setView] = useState<"feed" | "map">("feed");

  const handleSave = useCallback((eventId: string) => {
    setKnocks((prev) => prev.filter((k) => k.event_id !== eventId));
  }, []);

  const handleDismiss = useCallback((eventId: string) => {
    setKnocks((prev) => prev.filter((k) => k.event_id !== eventId));
  }, []);

  const handleNavigate = useCallback((eventId: string) => {
    window.open(`/event/${eventId}`, "_self");
  }, []);

  // Sort by score when slider changes
  useEffect(() => {
    setKnocks((prev) => [...prev].sort((a, b) => b.score - a.score));
  }, [slider]);

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold text-gray-900">Knock Knock</h1>
        <div className="flex items-center gap-2">
          <Link href="/profile" className="text-sm text-gray-500 hover:text-gray-700">
            Profile
          </Link>
          <Link href="/signup" className="text-sm text-knock-600 font-medium hover:text-knock-700">
            Sign In
          </Link>
        </div>
      </div>

      {/* View toggle */}
      <div className="flex bg-gray-100 rounded-xl p-1">
        <button
          onClick={() => setView("feed")}
          className={`flex-1 py-2 text-sm font-medium rounded-lg transition-colors ${
            view === "feed" ? "bg-white text-gray-900 shadow-sm" : "text-gray-600"
          }`}
        >
          Feed
        </button>
        <button
          onClick={() => setView("map")}
          className={`flex-1 py-2 text-sm font-medium rounded-lg transition-colors ${
            view === "map" ? "bg-white text-gray-900 shadow-sm" : "text-gray-600"
          }`}
        >
          Map
        </button>
      </div>

      {/* Serendipity slider */}
      <div className="bg-white p-4 rounded-xl border border-gray-200">
        <SerendipitySlider value={slider} onChange={setSlider} />
      </div>

      {view === "feed" ? (
        <>
          {/* Live knocks */}
          <div className="space-y-3">
            <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wide">
              Live Knocks ({knocks.length})
            </h2>
            {knocks.length === 0 ? (
              <EmptyState
                icon="🕊️"
                title="No knocks right now"
                description="Sign up or adjust your serendipity slider to get more knocks."
                action={{ label: "Sign Up", onClick: () => window.open("/signup", "_self") }}
              />
            ) : (
              knocks.slice(0, 10).map((knock) => (
                <KnockCard
                  key={knock.event_id}
                  knock={knock}
                  onSave={handleSave}
                  onNavigate={handleNavigate}
                  onDismiss={handleDismiss}
                />
              ))
            )}
          </div>
        </>
      ) : (
        <MapView
          center={[34.0522, -118.2437]}
          knocks={knocks}
          onKnockTap={handleNavigate}
          height="500px"
        />
      )}

      <BottomNav />
    </div>
  );
}
