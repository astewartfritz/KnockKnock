"use client";
import React from "react";
import { useParams, useRouter } from "next/navigation";
import { Button, MapView } from "@knock/shared";

const MOCK_EVENT = {
  id: "1",
  name: "Joe's Pizza",
  description: "Best slice in town. Family-owned since 1972. Known for their crispy thin-crust pepperoni and house-made marinara.",
  category: "food",
  venue: "1422 W Washington Blvd, Los Angeles, CA 90007",
  coordinates: [34.0522, -118.2437] as [number, number],
  price_tier: 2,
  score: 0.92,
  match_reason: "People like you in your area love Joe's Pizza",
  tags: ["pizza", "family-owned", "casual", "dinner"],
  hours: "Mon-Sat 11am-10pm, Sun 12pm-9pm",
  website: "https://joespizza.example.com",
};

export default function EventDetailPage() {
  const params = useParams();
  const router = useRouter();
  const event = MOCK_EVENT;

  return (
    <div className="space-y-4 pb-8">
      {/* Back */}
      <button onClick={() => router.back()} className="flex items-center gap-1 text-sm text-gray-500 hover:text-gray-700">
        <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 24 24"><path d="M20 11H7.83l5.59-5.59L12 4l-8 8 8 8 1.41-1.41L7.83 13H20v-2z"/></svg>
        Back
      </button>

      {/* Hero */}
      <div className="bg-gradient-to-br from-knock-100 to-knock-200 rounded-2xl p-6">
        <div className="inline-block px-2 py-0.5 bg-white/80 rounded-full text-xs font-medium text-knock-700 mb-2 capitalize">
          {event.category}
        </div>
        <h1 className="text-2xl font-bold text-gray-900 mb-1">{event.name}</h1>
        <p className="text-gray-700 text-sm">{event.venue}</p>
      </div>

      {/* Match reason */}
      <div className="bg-green-50 border border-green-200 rounded-xl p-3">
        <p className="text-sm text-green-800">
          <span className="font-medium">Why: </span>
          {event.match_reason}
        </p>
      </div>

      {/* Score */}
      <div className="bg-white rounded-xl border border-gray-200 p-4 flex items-center justify-between">
        <span className="text-sm font-medium text-gray-700">Match Score</span>
        <span className="text-2xl font-bold text-knock-600">{Math.round(event.score * 100)}%</span>
      </div>

      {/* Description */}
      <div className="bg-white rounded-xl border border-gray-200 p-4">
        <h2 className="font-semibold text-gray-900 mb-2">About</h2>
        <p className="text-sm text-gray-600 leading-relaxed">{event.description}</p>
      </div>

      {/* Tags */}
      <div className="flex flex-wrap gap-2">
        {event.tags.map((tag) => (
          <span key={tag} className="px-2.5 py-1 bg-gray-100 rounded-full text-xs font-medium text-gray-600">
            #{tag}
          </span>
        ))}
      </div>

      {/* Info */}
      <div className="bg-white rounded-xl border border-gray-200 p-4 space-y-2 text-sm">
        <div className="flex justify-between">
          <span className="text-gray-500">Hours</span>
          <span className="text-gray-900">{event.hours}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-gray-500">Price</span>
          <span className="text-gray-900">{"$".repeat(event.price_tier)}</span>
        </div>
      </div>

      {/* Map */}
      <div className="rounded-xl overflow-hidden border border-gray-200">
        <MapView center={event.coordinates} knocks={[]} onKnockTap={() => {}} height="200px" />
      </div>

      {/* Actions */}
      <div className="flex gap-2">
        <Button variant="primary" label="Save" />
        <Button variant="secondary" label="Share" />
        <Button variant="ghost" label="Not for me" onClick={() => router.push("/feed")} />
      </div>
    </div>
  );
}
