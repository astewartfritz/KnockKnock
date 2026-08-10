"use client";
import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { signupTier2 } from "@knock/shared";
import { Button } from "@knock/shared";
import { setUserId } from "../../../lib/session";

const ALL_CATEGORIES = [
  "food", "outdoors", "arts", "music", "sports",
  "shopping", "nightlife", "family", "education", "wellness",
];

const AGE_OPTIONS = [
  "18-24", "25-34", "35-44", "45-54", "55-64", "65+",
];

const INCOME_OPTIONS = [
  { value: 1, label: "Under $50k" },
  { value: 2, label: "$50k - $100k" },
  { value: 3, label: "$100k - $150k" },
  { value: 4, label: "$150k - $200k" },
  { value: 5, label: "Over $200k" },
];

const FAMILY_OPTIONS = [
  { value: "single", label: "Single" },
  { value: "couple", label: "Couple" },
  { value: "young_kids", label: "Young Kids" },
  { value: "teens", label: "Teens" },
  { value: "empty_nest", label: "Empty Nest" },
];

export default function Tier2Page() {
  const router = useRouter();
  const [step, setStep] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // Form state
  const [email, setEmail] = useState("");
  const [zip, setZip] = useState("");
  const [ageBracket, setAgeBracket] = useState("");
  const [incomeTier, setIncomeTier] = useState(0);
  const [familyStatus, setFamilyStatus] = useState("");
  const [categories, setCategories] = useState<string[]>(["food", "outdoors"]);
  const [priceTier, setPriceTier] = useState(2);
  const [adventureLevel, setAdventureLevel] = useState(3);
  const [maxRange, setMaxRange] = useState(10);
  const [hasKids, setHasKids] = useState(false);

  const toggleCategory = (cat: string) => {
    setCategories((prev) =>
      prev.includes(cat) ? prev.filter((c) => c !== cat) : [...prev, cat]
    );
  };

  const handleSubmit = async () => {
    setLoading(true);
    setError("");
    try {
      const result = await signupTier2({
        email, zip_code: zip,
        age_bracket: ageBracket,
        income_tier: incomeTier,
        family_status: familyStatus,
        preferred_categories: categories,
        price_tier: priceTier,
        adventure_level: adventureLevel,
        max_range_miles: maxRange,
        has_kids: hasKids,
      });
      setUserId(result.user_id);
      router.push("/feed");
    } catch (err: any) {
      setError(err.detail || err.message || "Signup failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="text-center space-y-2">
        <div className="text-4xl">🎯</div>
        <h1 className="text-2xl font-bold text-gray-900">Your Preferences</h1>
        <p className="text-gray-600">Step {step} of 4</p>
      </div>

      {/* Step 1: Basic Info */}
      {step === 1 && (
        <div className="space-y-4">
          <h2 className="font-semibold text-gray-800">About You</h2>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Email</label>
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com" required
              className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-knock-500 outline-none" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">ZIP Code</label>
            <input type="text" value={zip} onChange={(e) => setZip(e.target.value)}
              placeholder="90210" required maxLength={5} pattern="[0-9]{5}"
              className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-knock-500 outline-none" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Age Bracket</label>
            <div className="grid grid-cols-3 gap-2">
              {AGE_OPTIONS.map((a) => (
                <button key={a} onClick={() => setAgeBracket(a)}
                  className={`py-2 px-3 rounded-lg border text-sm transition-colors ${
                    ageBracket === a ? "bg-knock-600 text-white border-knock-600" : "bg-white text-gray-700 border-gray-200 hover:border-knock-300"
                  }`}>{a}</button>
              ))}
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Income Range</label>
            <div className="grid grid-cols-2 gap-2">
              {INCOME_OPTIONS.map((o) => (
                <button key={o.value} onClick={() => setIncomeTier(o.value)}
                  className={`py-2 px-3 rounded-lg border text-sm transition-colors ${
                    incomeTier === o.value ? "bg-knock-600 text-white border-knock-600" : "bg-white text-gray-700 border-gray-200 hover:border-knock-300"
                  }`}>{o.label}</button>
              ))}
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Family Status</label>
            <div className="grid grid-cols-2 gap-2">
              {FAMILY_OPTIONS.map((f) => (
                <button key={f.value} onClick={() => setFamilyStatus(f.value)}
                  className={`py-2 px-3 rounded-lg border text-sm transition-colors ${
                    familyStatus === f.value ? "bg-knock-600 text-white border-knock-600" : "bg-white text-gray-700 border-gray-200 hover:border-knock-300"
                  }`}>{f.label}</button>
              ))}
            </div>
          </div>
          <Button variant="primary" label="Next" onClick={() => setStep(2)} size="lg" />
        </div>
      )}

      {/* Step 2: Interests */}
      {step === 2 && (
        <div className="space-y-4">
          <h2 className="font-semibold text-gray-800">What Interests You?</h2>
          <p className="text-sm text-gray-600">Select all that apply</p>
          <div className="grid grid-cols-2 gap-2">
            {ALL_CATEGORIES.map((cat) => (
              <button key={cat} onClick={() => toggleCategory(cat)}
                className={`py-3 px-4 rounded-xl border text-sm font-medium capitalize transition-colors ${
                  categories.includes(cat) ? "bg-knock-600 text-white border-knock-600" : "bg-white text-gray-700 border-gray-200 hover:border-knock-300"
                }`}>
                {cat}
              </button>
            ))}
          </div>
          <div className="flex gap-2">
            <Button variant="ghost" label="Back" onClick={() => setStep(1)} />
            <Button variant="primary" label="Next" onClick={() => setStep(3)} />
          </div>
        </div>
      )}

      {/* Step 3: Style */}
      {step === 3 && (
        <div className="space-y-4">
          <h2 className="font-semibold text-gray-800">Your Style</h2>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Price Preference</label>
            <div className="flex gap-2">
              {[1, 2, 3, 4].map((t) => (
                <button key={t} onClick={() => setPriceTier(t)}
                  className={`flex-1 py-3 rounded-xl border text-sm transition-colors ${
                    priceTier === t ? "bg-knock-600 text-white border-knock-600" : "bg-white text-gray-700 border-gray-200"
                  }`}>{"$".repeat(t)}</button>
              ))}
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Adventure Level: {adventureLevel}/5
            </label>
            <input type="range" min="1" max="5" value={adventureLevel}
              onChange={(e) => setAdventureLevel(parseInt(e.target.value))}
              className="w-full h-2 bg-gray-200 rounded-lg accent-knock-600" />
            <div className="flex justify-between text-xs text-gray-500 mt-1">
              <span>Stick to what I know</span>
              <span>Try anything</span>
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Max Range: {maxRange} miles
            </label>
            <input type="range" min="1" max="30" value={maxRange}
              onChange={(e) => setMaxRange(parseInt(e.target.value))}
              className="w-full h-2 bg-gray-200 rounded-lg accent-knock-600" />
          </div>
          <div className="flex items-center gap-2">
            <input type="checkbox" id="kids" checked={hasKids}
              onChange={(e) => setHasKids(e.target.checked)}
              className="w-4 h-4 text-knock-600 rounded" />
            <label htmlFor="kids" className="text-sm text-gray-700">I have kids</label>
          </div>
          <div className="flex gap-2">
            <Button variant="ghost" label="Back" onClick={() => setStep(2)} />
            <Button variant="primary" label="Next" onClick={() => setStep(4)} />
          </div>
        </div>
      )}

      {/* Step 4: Confirm */}
      {step === 4 && (
        <div className="space-y-4">
          <h2 className="font-semibold text-gray-800">Confirm & Go</h2>
          <div className="bg-gray-50 rounded-xl p-4 space-y-2 text-sm">
            <div><strong>Email:</strong> {email}</div>
            <div><strong>Age:</strong> {ageBracket}</div>
            <div><strong>Interests:</strong> {categories.join(", ")}</div>
            <div><strong>Price:</strong> {"$".repeat(priceTier)}</div>
            <div><strong>Adventure:</strong> {adventureLevel}/5</div>
            <div><strong>Range:</strong> {maxRange} miles</div>
          </div>
          {error && <div className="p-3 bg-red-50 text-red-700 rounded-xl text-sm">{error}</div>}
          <div className="flex gap-2">
            <Button variant="ghost" label="Back" onClick={() => setStep(3)} />
          <Button variant="primary" label={loading ? "Creating Profile..." : "Done!"}
            onClick={handleSubmit} disabled={loading} />
          </div>
        </div>
      )}
    </div>
  );
}
