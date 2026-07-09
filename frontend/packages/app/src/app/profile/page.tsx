"use client";
import React, { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import { SerendipitySlider, Button, LoadingSpinner, getProfile, updateSlider } from "@knock/shared";
import type { UserProfile } from "@knock/shared";
import { BottomNav } from "../../components/BottomNav";
import { getUserId, clearUserId } from "../../lib/session";

export default function ProfilePage() {
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [slider, setSlider] = useState(0.3);
  const [muted, setMuted] = useState(false);

  useEffect(() => {
    const userId = getUserId();
    if (!userId) {
      setLoading(false);
      return;
    }
    getProfile(userId)
      .then((p) => {
        setProfile(p);
        setSlider(p.serendipity_slider);
      })
      .catch((err: any) => setError(err.detail || err.message || "Couldn't load profile"))
      .finally(() => setLoading(false));
  }, []);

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

  const handleDelete = () => {
    if (confirm("Delete your profile and all data?")) {
      clearUserId();
      window.open("/signup", "_self");
    }
  };

  if (loading) {
    return <LoadingSpinner label="Loading profile..." />;
  }

  if (!profile) {
    return (
      <div className="space-y-6 pb-24 text-center py-12">
        <div className="text-4xl">👤</div>
        <h1 className="text-xl font-bold text-gray-900">You're not signed in</h1>
        <p className="text-sm text-gray-500 max-w-xs mx-auto">
          Sign up to save preferences and get personalized knocks.
        </p>
        <Link href="/signup">
          <Button variant="primary" label="Sign Up" />
        </Link>
        <BottomNav />
      </div>
    );
  }

  return (
    <div className="space-y-6 pb-24">
      <h1 className="text-xl font-bold text-gray-900">Profile</h1>

      {error && <div className="p-3 bg-red-50 text-red-700 rounded-xl text-sm">{error}</div>}

      {/* User card */}
      <div className="bg-gradient-to-br from-knock-500 to-knock-700 rounded-2xl p-6 text-white">
        <div className="w-12 h-12 bg-white/20 rounded-full flex items-center justify-center text-xl mb-3">
          {profile.email[0]?.toUpperCase() || "?"}
        </div>
        <p className="font-semibold text-lg">{profile.email}</p>
        <p className="text-sm text-white/80 capitalize">
          {profile.signup_tier.replace("_", " ")} · {profile.zip_code}
        </p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-gray-200 p-4 text-center">
          <div className="text-2xl font-bold text-knock-600">{profile.feedback_count}</div>
          <div className="text-xs text-gray-500 mt-1">Feedback Given</div>
        </div>
        <div className="bg-white rounded-xl border border-gray-200 p-4 text-center">
          <div className="text-2xl font-bold text-knock-600">{profile.knocked_recently.length}</div>
          <div className="text-xs text-gray-500 mt-1">Recent Knocks</div>
        </div>
      </div>

      {/* Serendipity */}
      <div className="bg-white rounded-xl border border-gray-200 p-4">
        <h2 className="font-semibold text-gray-900 mb-3">Serendipity Setting</h2>
        <SerendipitySlider value={slider} onChange={handleSliderChange} />
      </div>

      {/* Preferences */}
      <div className="bg-white rounded-xl border border-gray-200 p-4">
        <h2 className="font-semibold text-gray-900 mb-3">Preferences</h2>
        <div className="space-y-3 text-sm">
          <div className="flex justify-between">
            <span className="text-gray-500">Age</span>
            <span className="text-gray-900">{profile.age_bracket || "—"}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-500">ZIP Code</span>
            <span className="text-gray-900">{profile.zip_code}</span>
          </div>
          <div>
            <span className="text-gray-500 block mb-1">Interests</span>
            <div className="flex flex-wrap gap-1.5">
              {profile.preferences.categories.map((cat) => (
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
      {profile.signup_tier !== "tier_3" && (
        <div className="bg-indigo-50 rounded-xl p-4 border border-indigo-200">
          <h2 className="font-semibold text-indigo-900 mb-1">Upgrade to Tier 3</h2>
          <p className="text-sm text-indigo-700 mb-3">Unlock census-powered personalization</p>
          <Link href="/signup/tier3">
            <Button variant="primary" label="Upgrade" />
          </Link>
        </div>
      )}

      {/* Event owner */}
      <Link href="/portal" className="block w-full py-3 text-center text-sm text-knock-600 hover:text-knock-700 border border-knock-200 rounded-xl hover:bg-knock-50 transition-colors">
        I run an event or business →
      </Link>

      {/* Danger */}
      <button onClick={handleDelete}
        className="w-full py-3 text-center text-sm text-red-500 hover:text-red-700 border border-red-200 rounded-xl hover:bg-red-50 transition-colors">
        Delete My Data
      </button>

      <BottomNav />
    </div>
  );
}
