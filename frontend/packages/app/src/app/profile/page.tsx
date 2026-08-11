"use client";
import React, { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import { SerendipitySlider, Button, LoadingSpinner, getProfile, updateSlider, getPushStatus, sendTestPush } from "@knock/shared";
import type { UserProfile } from "@knock/shared";
import { BottomNav } from "../../components/BottomNav";
import { getUserId, clearUserId } from "../../lib/session";
import { enablePush, disablePush, pushSupported, currentSubscription } from "../../lib/push";

// The API explains the gap in operator terms (env vars, a setup command),
// which belongs in the server log rather than in front of a person looking at
// their own profile.
const PUSH_UNAVAILABLE = "Push notifications aren't switched on for this server yet.";

export default function ProfilePage() {
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [slider, setSlider] = useState(0.3);

  // Push state
  const [pushOn, setPushOn] = useState(false);
  const [pushBusy, setPushBusy] = useState(false);
  const [pushNote, setPushNote] = useState("");
  const [pushBlocked, setPushBlocked] = useState("");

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

  // Reflect the browser's actual subscription rather than a local flag, so
  // the toggle stays honest across reloads and permission changes.
  useEffect(() => {
    if (!pushSupported()) {
      setPushBlocked("This browser doesn't support push notifications.");
      return;
    }
    if (typeof Notification !== "undefined" && Notification.permission === "denied") {
      setPushBlocked("Notifications are blocked in your browser settings.");
    }
    currentSubscription()
      .then((sub) => setPushOn(Boolean(sub)))
      .catch(() => setPushOn(false));
    getPushStatus()
      .then((s) => {
        if (!s.available) setPushBlocked(PUSH_UNAVAILABLE);
      })
      .catch(() => {});
  }, []);

  const handleTogglePush = useCallback(async (next: boolean) => {
    setPushBusy(true);
    setPushNote("");
    try {
      if (next) {
        const { status, detail } = await enablePush();
        if (status === "ready") {
          setPushOn(true);
          setPushNote("You'll get a knock even when the app is closed.");
        } else if (status === "denied") {
          setPushBlocked("Notifications are blocked in your browser settings.");
        } else if (status === "unconfigured") {
          setPushBlocked(PUSH_UNAVAILABLE);
        } else if (status === "unreachable") {
          // Transient, so surface it as a retryable note rather than a
          // permanent block on the toggle.
          setPushNote(detail || "Couldn't reach your browser's push service.");
        } else {
          setPushBlocked("This browser doesn't support push notifications.");
        }
      } else {
        await disablePush();
        setPushOn(false);
        setPushNote("Push notifications turned off.");
      }
    } catch (err: any) {
      setPushNote(err.detail || err.message || "Couldn't update notifications");
    } finally {
      setPushBusy(false);
    }
  }, []);

  const handleTestPush = useCallback(async () => {
    setPushBusy(true);
    setPushNote("");
    try {
      const report = await sendTestPush();
      setPushNote(
        report.sent > 0
          ? `Test knock sent to ${report.sent} device${report.sent === 1 ? "" : "s"}.`
          : report.skipped_reason || "Couldn't send a test knock."
      );
    } catch (err: any) {
      setPushNote(err.detail || err.message || "Couldn't send a test knock");
    } finally {
      setPushBusy(false);
    }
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

  const handleSignOut = () => {
    // Only clears this device. The account stays, and a sign-in link brings
    // it back — which is the whole point of having a way back in.
    clearUserId();
    window.open("/login", "_self");
  };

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
          Sign in to pick up your knocks, or sign up if you&apos;re new.
        </p>
        <div className="flex flex-col items-center gap-2">
          <Link href="/login">
            <Button variant="primary" label="Sign In" />
          </Link>
          <Link href="/signup" className="text-sm text-knock-600 hover:text-knock-700 underline">
            Create an account
          </Link>
        </div>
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
        <p className="text-xs text-white/70 mt-2">
          {profile.email_verified
            ? "✓ Email verified — you can sign in on any device"
            : "Email not verified yet. Sign in with an emailed link to confirm it."}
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
      <div className="bg-white rounded-xl border border-gray-200 p-4 space-y-3">
        <h2 className="font-semibold text-gray-900">Notifications</h2>
        <label className="flex items-center justify-between gap-3">
          <span>
            <span className="block text-sm text-gray-700">Push knocks to this device</span>
            <span className="block text-xs text-gray-500">
              Get knocked even when Knock Knock isn&apos;t open.
            </span>
          </span>
          <input
            type="checkbox"
            checked={pushOn}
            disabled={pushBusy || Boolean(pushBlocked)}
            onChange={(e) => handleTogglePush(e.target.checked)}
            className="w-4 h-4 text-knock-600 rounded disabled:opacity-40"
          />
        </label>

        {pushBlocked && (
          <p className="text-xs text-amber-700 bg-amber-50 rounded-lg p-2">{pushBlocked}</p>
        )}
        {pushNote && <p className="text-xs text-gray-500">{pushNote}</p>}

        {pushOn && !pushBlocked && (
          <Button
            variant="secondary"
            size="sm"
            label={pushBusy ? "Sending..." : "Send a test knock"}
            onClick={handleTestPush}
            disabled={pushBusy}
          />
        )}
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

      <button
        onClick={handleSignOut}
        className="w-full py-3 text-center text-sm text-gray-600 hover:text-gray-900 border border-gray-200 rounded-xl hover:bg-gray-50 transition-colors"
      >
        Sign Out
      </button>

      {/* Danger */}
      <button onClick={handleDelete}
        className="w-full py-3 text-center text-sm text-red-500 hover:text-red-700 border border-red-200 rounded-xl hover:bg-red-50 transition-colors">
        Delete My Data
      </button>

      <BottomNav />
    </div>
  );
}
