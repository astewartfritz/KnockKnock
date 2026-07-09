"use client";
import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { Button, GeoFenceDrawer, createEvent } from "@knock/shared";
import type { GeoFence } from "@knock/shared";
import { getOwnerId } from "../../../lib/ownerSession";

const CATEGORIES = [
  "food", "outdoors", "arts", "music", "sports",
  "shopping", "nightlife", "family", "education", "wellness", "other",
];

export default function NewEventPage() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("food");
  const [priceTier, setPriceTier] = useState(2);
  const [locationName, setLocationName] = useState("");
  const [address, setAddress] = useState("");
  const [tags, setTags] = useState("");
  const [website, setWebsite] = useState("");
  const [fence, setFence] = useState<GeoFence>({ points: [], radius_meters: 0 });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const ownerId = getOwnerId();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ownerId) {
      router.push("/portal");
      return;
    }
    if (fence.points.length < 3) {
      setError("Draw a geo-fence with at least 3 points on the map.");
      return;
    }
    setLoading(true);
    setError("");
    try {
      await createEvent({
        owner_id: ownerId,
        name,
        description,
        category,
        price_tier: priceTier,
        location_name: locationName,
        address,
        geo_fence_points: fence.points,
        tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
        website,
      });
      router.push("/portal");
    } catch (err: any) {
      setError(err.detail || err.message || "Couldn't create event");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6 pb-8">
      <div className="text-center space-y-2">
        <div className="text-4xl">📍</div>
        <h1 className="text-2xl font-bold text-gray-900">New Event</h1>
        <p className="text-gray-600">Draw a geo-fence — knocks fire when people enter it.</p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Name</label>
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Joe's Pizza"
            required
            className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-knock-500 focus:border-knock-500 outline-none"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Description</label>
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Best slice in town."
            rows={3}
            className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-knock-500 focus:border-knock-500 outline-none"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Category</label>
          <div className="grid grid-cols-3 gap-2">
            {CATEGORIES.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setCategory(cat)}
                className={`py-2 px-3 rounded-lg border text-sm capitalize transition-colors ${
                  category === cat ? "bg-knock-600 text-white border-knock-600" : "bg-white text-gray-700 border-gray-200 hover:border-knock-300"
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Price</label>
          <div className="flex gap-2">
            {[1, 2, 3, 4].map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setPriceTier(t)}
                className={`flex-1 py-3 rounded-xl border text-sm transition-colors ${
                  priceTier === t ? "bg-knock-600 text-white border-knock-600" : "bg-white text-gray-700 border-gray-200"
                }`}
              >
                {"$".repeat(t)}
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Venue Name</label>
          <input
            type="text"
            value={locationName}
            onChange={(e) => setLocationName(e.target.value)}
            placeholder="Joe's Pizza — Main St"
            className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-knock-500 focus:border-knock-500 outline-none"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Address</label>
          <input
            type="text"
            value={address}
            onChange={(e) => setAddress(e.target.value)}
            placeholder="1422 W Washington Blvd, Los Angeles, CA"
            className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-knock-500 focus:border-knock-500 outline-none"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Geo-Fence</label>
          <GeoFenceDrawer onFenceComplete={setFence} />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Tags (comma-separated)</label>
          <input
            type="text"
            value={tags}
            onChange={(e) => setTags(e.target.value)}
            placeholder="pizza, family, date-night"
            className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-knock-500 focus:border-knock-500 outline-none"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Website</label>
          <input
            type="url"
            value={website}
            onChange={(e) => setWebsite(e.target.value)}
            placeholder="https://joespizza.example.com"
            className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-knock-500 focus:border-knock-500 outline-none"
          />
        </div>

        {error && (
          <div className="p-3 bg-red-50 text-red-700 rounded-xl text-sm">{error}</div>
        )}

        <div className="flex gap-2">
          <Button variant="ghost" label="Cancel" onClick={() => router.push("/portal")} />
          <Button variant="primary" label={loading ? "Creating..." : "Create Event"} onClick={handleSubmit as any} disabled={loading} size="lg" />
        </div>
      </form>
    </div>
  );
}
