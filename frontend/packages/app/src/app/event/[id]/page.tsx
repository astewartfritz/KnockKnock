"use client";
import React, { useState, useEffect, useCallback } from "react";
import { useParams, useRouter } from "next/navigation";
import { Button, MapView, LoadingSpinner, EmptyState, getEvent } from "@knock/shared";
import type { KnockEvent } from "@knock/shared";
import { dispatchFeedback } from "../../../lib/knockActions";
import { isSignedIn } from "../../../lib/session";

const FALLBACK_CENTER: [number, number] = [34.0522, -118.2437];

function centroid(event: KnockEvent): [number, number] {
  const points = event.geo_fence?.points;
  if (!points || points.length === 0) return FALLBACK_CENTER;
  const lat = points.reduce((sum, p) => sum + p[0], 0) / points.length;
  const lng = points.reduce((sum, p) => sum + p[1], 0) / points.length;
  return [lat, lng];
}

export default function EventDetailPage() {
  const params = useParams();
  const router = useRouter();
  const eventId = params.id as string;

  const [event, setEvent] = useState<KnockEvent | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [acting, setActing] = useState(false);

  useEffect(() => {
    getEvent(eventId)
      .then(setEvent)
      .catch((err: any) => setError(err.detail || err.message || "Event not found"))
      .finally(() => setLoading(false));
  }, [eventId]);

  const handleSave = useCallback(async () => {
    if (!isSignedIn()) {
      router.push("/signup");
      return;
    }
    setActing(true);
    try {
      await dispatchFeedback(eventId, "saved");
    } catch {
      // best-effort
    } finally {
      setActing(false);
    }
  }, [eventId, router]);

  const handleNotForMe = useCallback(async () => {
    if (isSignedIn()) {
      try {
        await dispatchFeedback(eventId, "not_interested");
      } catch {
        // best-effort
      }
    }
    router.push("/feed");
  }, [eventId, router]);

  if (loading) {
    return <LoadingSpinner label="Loading event..." />;
  }

  if (error || !event) {
    return (
      <EmptyState
        icon="🚪"
        title="Event not found"
        description={error || "This knock may have been deactivated."}
        action={{ label: "Back to Feed", onClick: () => router.push("/feed") }}
      />
    );
  }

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
        <p className="text-gray-700 text-sm">{event.location_name || event.address}</p>
      </div>

      {/* Description */}
      {event.description && (
        <div className="bg-white rounded-xl border border-gray-200 p-4">
          <h2 className="font-semibold text-gray-900 mb-2">About</h2>
          <p className="text-sm text-gray-600 leading-relaxed">{event.description}</p>
        </div>
      )}

      {/* Tags */}
      {event.tags.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {event.tags.map((tag) => (
            <span key={tag} className="px-2.5 py-1 bg-gray-100 rounded-full text-xs font-medium text-gray-600">
              #{tag}
            </span>
          ))}
        </div>
      )}

      {/* Info */}
      <div className="bg-white rounded-xl border border-gray-200 p-4 space-y-2 text-sm">
        <div className="flex justify-between">
          <span className="text-gray-500">Address</span>
          <span className="text-gray-900">{event.address || "—"}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-gray-500">Price</span>
          <span className="text-gray-900">{"$".repeat(Math.max(event.price_tier, 1))}</span>
        </div>
        {event.website && (
          <div className="flex justify-between">
            <span className="text-gray-500">Website</span>
            <a href={event.website} target="_blank" rel="noreferrer" className="text-knock-600 hover:underline truncate max-w-[60%]">
              {event.website}
            </a>
          </div>
        )}
      </div>

      {/* Map */}
      <div className="rounded-xl overflow-hidden border border-gray-200">
        <MapView center={centroid(event)} knocks={[]} onKnockTap={() => {}} height="200px" />
      </div>

      {/* Actions */}
      <div className="flex gap-2">
        <Button variant="primary" label={acting ? "Saving..." : "Save"} onClick={handleSave} disabled={acting} />
        <Button variant="secondary" label="Share" onClick={() => navigator.share?.({ url: window.location.href, title: event.name })} />
        <Button variant="ghost" label="Not for me" onClick={handleNotForMe} disabled={acting} />
      </div>
    </div>
  );
}
