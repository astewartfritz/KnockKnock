"use client";
import React, { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import { Button, Badge, LoadingSpinner, EmptyState, claimOwner, listMyEvents, deactivateEvent, getMe } from "@knock/shared";
import type { KnockEvent } from "@knock/shared";
import { getOwnerId, setOwnerId, clearOwnerId, isOwner } from "../../lib/ownerSession";
import { isSignedIn } from "../../lib/session";

export default function PortalPage() {
  const [ownerId, setOwnerIdState] = useState<string | null>(null);
  const [ownerInput, setOwnerInput] = useState("");
  const [events, setEvents] = useState<KnockEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  // A business name now belongs to a verified account, so the portal has to
  // know who is asking before it can let them claim one.
  const [account, setAccount] = useState<{ email: string; verified: boolean } | null>(null);
  const [checkingAccount, setCheckingAccount] = useState(true);

  useEffect(() => {
    // Only treat the stored id as claimed if we also hold its owner token.
    if (isOwner()) setOwnerIdState(getOwnerId());

    if (!isSignedIn()) {
      setCheckingAccount(false);
      return;
    }
    getMe()
      .then((me) => setAccount({ email: me.email, verified: me.email_verified }))
      .catch(() => setAccount(null))
      .finally(() => setCheckingAccount(false));
  }, []);

  const loadEvents = useCallback(() => {
    setLoading(true);
    setError("");
    listMyEvents()
      .then((result) => setEvents(result.events))
      .catch((err: any) => setError(err.detail || err.message || "Couldn't load your events"))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (ownerId) loadEvents();
    else setLoading(false);
  }, [ownerId, loadEvents]);

  const handleClaim = async (e: React.FormEvent) => {
    e.preventDefault();
    const id = ownerInput.trim();
    if (!id) return;
    setError("");
    try {
      // Exchanges the owner id for a signed token that scopes every write.
      const result = await claimOwner(id);
      setOwnerId(result.owner_id);
      setOwnerIdState(result.owner_id);
    } catch (err: any) {
      setError(err.detail || err.message || "Couldn't claim that owner ID");
    }
  };

  const handleSwitch = () => {
    clearOwnerId();
    setOwnerIdState(null);
    setEvents([]);
  };

  const handleDeactivate = async (eventId: string) => {
    if (!confirm("Deactivate this event? It will stop firing knocks.")) return;
    try {
      await deactivateEvent(eventId);
      setEvents((prev) => prev.map((e) => (e.id === eventId ? { ...e, is_active: false } : e)));
    } catch (err: any) {
      alert(err.detail || err.message || "Couldn't deactivate event");
    }
  };

  if (!ownerId) {
    if (checkingAccount) {
      return <LoadingSpinner label="Checking your account..." />;
    }

    const intro = (
      <div className="text-center space-y-2">
        <div className="text-4xl">🏪</div>
        <h1 className="text-2xl font-bold text-gray-900">Knock Knock for Business</h1>
        <p className="text-gray-600">
          Create events, draw a geo-fence, and knock on the right doors.
        </p>
      </div>
    );

    const back = (
      <Link href="/" className="block text-center text-sm text-gray-500 hover:text-gray-700">
        ← Back to Knock Knock
      </Link>
    );

    if (!account) {
      return (
        <div className="space-y-6 pb-8">
          {intro}
          <div className="bg-white border border-gray-200 rounded-xl p-5 space-y-3 text-center">
            <p className="text-sm text-gray-700">
              Sign in first. A business name belongs to the account that claims it, so
              nobody else can take yours.
            </p>
            <Link href="/login?next=/portal">
              <Button variant="primary" label="Sign in to continue" size="lg" />
            </Link>
          </div>
          {back}
        </div>
      );
    }

    if (!account.verified) {
      return (
        <div className="space-y-6 pb-8">
          {intro}
          <div className="bg-amber-50 border border-amber-200 rounded-xl p-5 space-y-3 text-center">
            <p className="text-sm text-amber-900">
              Confirm <span className="font-medium">{account.email}</span> before claiming a
              business name — that email is what proves the name is yours.
            </p>
            <Link href="/login?next=/portal">
              <Button variant="primary" label="Send me a confirmation link" />
            </Link>
          </div>
          {back}
        </div>
      );
    }

    return (
      <div className="space-y-6 pb-8">
        {intro}

        <form onSubmit={handleClaim} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="owner">
              Business name
            </label>
            <input
              id="owner"
              type="text"
              value={ownerInput}
              onChange={(e) => setOwnerInput(e.target.value)}
              placeholder="e.g. joes-pizza"
              required
              className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-knock-500 focus:border-knock-500 outline-none"
            />
            <p className="text-xs text-gray-400 mt-1">
              Claimed to {account.email}. Once you take a name it&apos;s yours — no one else
              can manage its events.
            </p>
          </div>

          {error && <div className="p-3 bg-red-50 text-red-700 rounded-xl text-sm">{error}</div>}

          <Button variant="primary" label="Claim this name" onClick={handleClaim as any} size="lg" />
        </form>

        {back}
      </div>
    );
  }

  return (
    <div className="space-y-6 pb-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-gray-900">Your Events</h1>
          <p className="text-sm text-gray-500">{ownerId}</p>
        </div>
        <button onClick={handleSwitch} className="text-sm text-gray-500 hover:text-gray-700">
          Switch
        </button>
      </div>

      <Link href="/portal/new">
        <Button variant="primary" label="+ New Event" size="lg" />
      </Link>

      {error && <div className="p-3 bg-red-50 text-red-700 rounded-xl text-sm">{error}</div>}

      {loading ? (
        <LoadingSpinner label="Loading your events..." />
      ) : events.length === 0 ? (
        <EmptyState
          icon="📭"
          title="No events yet"
          description="Create your first event to start sending knocks to nearby people."
          action={{ label: "Create Event", onClick: () => (window.location.href = "/portal/new") }}
        />
      ) : (
        <div className="space-y-3">
          {events.map((event) => {
            const rate = event.knock_count > 0 ? Math.round((event.conversion_count / event.knock_count) * 100) : 0;
            return (
              <div key={event.id} className="bg-white rounded-xl border border-gray-200 p-4 space-y-3">
                <div className="flex items-start justify-between">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="font-semibold text-gray-900">{event.name}</h3>
                      <Badge text={event.category} color="indigo" />
                      {!event.is_active && <Badge text="inactive" color="gray" />}
                      {event.is_expired && event.is_active && <Badge text="finished" color="amber" />}
                    </div>
                    <p className="text-sm text-gray-500 mt-0.5">{event.location_name || event.address || "No location set"}</p>
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-2 text-center text-sm">
                  <div className="bg-gray-50 rounded-lg py-2">
                    <div className="font-semibold text-gray-900">{event.knock_count}</div>
                    <div className="text-xs text-gray-500">Knocks Sent</div>
                  </div>
                  <div className="bg-gray-50 rounded-lg py-2">
                    <div className="font-semibold text-gray-900">{event.conversion_count}</div>
                    <div className="text-xs text-gray-500">Conversions</div>
                  </div>
                  <div className="bg-gray-50 rounded-lg py-2">
                    <div className="font-semibold text-gray-900">{rate}%</div>
                    <div className="text-xs text-gray-500">Conv. Rate</div>
                  </div>
                </div>

                {event.is_expired && event.is_active && (
                  <p className="text-xs text-amber-700 bg-amber-50 rounded-lg p-2">
                    This event&apos;s end time has passed, so it has stopped sending knocks.
                  </p>
                )}

                {event.is_active && (
                  <Button variant="danger" label="Deactivate" size="sm" onClick={() => handleDeactivate(event.id)} />
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
