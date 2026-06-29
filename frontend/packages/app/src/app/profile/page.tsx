"use client";
import React, { useState } from "react";
import Link from "next/link";
import { SerendipitySlider, Button } from "@knock/shared";
import { BottomNav } from "../../components/BottomNav";

const DEMO_USER = {
  email: "you@example.com",
  tier: "tier2",
  zip_code: "90210",
  age_bracket: "25-34",
  categories: ["food", "music", "outdoors"],
  knocks_received: 47,
  knocks_saved: 12,
};

export default function ProfilePage() {
  const [slider, setSlider] = useState(0.3);
  const [muted, setMuted] = useState(false);

  const handleDelete = () => {
    if (confirm("Delete your profile and all data?")) {
      localStorage.removeItem("knock_user_id");
      window.open("/signup", "_self");
    }
  };

  return (
    <div className="space-y-6 pb-24">
      <h1 className="text-xl font-bold text-gray-900">Profile</h1>

      {/* User card */}
      <div className="bg-gradient-to-br from-knock-500 to-knock-700 rounded-2xl p-6 text-white">
        <div className="w-12 h-12 bg-white/20 rounded-full flex items-center justify-center text-xl mb-3">
          {DEMO_USER.email[0].toUpperCase()}
        </div>
        <p className="font-semibold text-lg">{DEMO_USER.email}</p>
        <p className="text-sm text-white/80 capitalize">Tier {DEMO_USER.tier.replace("tier", "")} · {DEMO_USER.zip_code}</p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-gray-200 p-4 text-center">
          <div className="text-2xl font-bold text-knock-600">{DEMO_USER.knocks_received}</div>
          <div className="text-xs text-gray-500 mt-1">Knocks Received</div>
        </div>
        <div className="bg-white rounded-xl border border-gray-200 p-4 text-center">
          <div className="text-2xl font-bold text-knock-600">{DEMO_USER.knocks_saved}</div>
          <div className="text-xs text-gray-500 mt-1">Knocks Saved</div>
        </div>
      </div>

      {/* Serendipity */}
      <div className="bg-white rounded-xl border border-gray-200 p-4">
        <h2 className="font-semibold text-gray-900 mb-3">Serendipity Setting</h2>
        <SerendipitySlider value={slider} onChange={setSlider} />
      </div>

      {/* Preferences */}
      <div className="bg-white rounded-xl border border-gray-200 p-4">
        <h2 className="font-semibold text-gray-900 mb-3">Preferences</h2>
        <div className="space-y-3 text-sm">
          <div className="flex justify-between">
            <span className="text-gray-500">Age</span>
            <span className="text-gray-900">{DEMO_USER.age_bracket}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-500">ZIP Code</span>
            <span className="text-gray-900">{DEMO_USER.zip_code}</span>
          </div>
          <div>
            <span className="text-gray-500 block mb-1">Interests</span>
            <div className="flex flex-wrap gap-1.5">
              {DEMO_USER.categories.map((cat) => (
                <span key={cat} className="px-2 py-0.5 bg-knock-50 text-knock-700 rounded-full text-xs font-medium capitalize">
                  {cat}
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Notifications */}
      <div className="bg-white rounded-xl border border-gray-200 p-4">
        <h2 className="font-semibold text-gray-900 mb-3">Notifications</h2>
        <label className="flex items-center justify-between">
          <span className="text-sm text-gray-700">Mute all knocks</span>
          <input type="checkbox" checked={muted} onChange={(e) => setMuted(e.target.checked)}
            className="w-4 h-4 text-knock-600 rounded" />
        </label>
      </div>

      {/* Upgrade */}
      <div className="bg-indigo-50 rounded-xl p-4 border border-indigo-200">
        <h2 className="font-semibold text-indigo-900 mb-1">Upgrade to Tier 3</h2>
        <p className="text-sm text-indigo-700 mb-3">Unlock census-powered personalization</p>
        <Link href="/signup/tier3">
          <Button variant="primary" label="Upgrade" />
        </Link>
      </div>

      {/* Danger */}
      <button onClick={handleDelete}
        className="w-full py-3 text-center text-sm text-red-500 hover:text-red-700 border border-red-200 rounded-xl hover:bg-red-50 transition-colors">
        Delete My Data
      </button>

      <BottomNav />
    </div>
  );
}
