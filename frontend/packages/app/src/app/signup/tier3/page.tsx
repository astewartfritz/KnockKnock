"use client";
import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { signupTier3 } from "@knock/shared";
import { Button } from "@knock/shared";
import { setUserId } from "../../../lib/session";

export default function Tier3Page() {
  const router = useRouter();
  const [step, setStep] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [enriched, setEnriched] = useState<Record<string, any> | null>(null);

  const [email, setEmail] = useState("");
  const [zip, setZip] = useState("");
  const [ageBracket, setAgeBracket] = useState("");
  const [incomeTier, setIncomeTier] = useState(0);
  const [familyStatus, setFamilyStatus] = useState("");
  const [categories, setCategories] = useState<string[]>(["food", "music", "outdoors"]);
  const [priceTier, setPriceTier] = useState(2);
  const [adventureLevel, setAdventureLevel] = useState(3);
  const [maxRange, setMaxRange] = useState(10);
  const [hasKids, setHasKids] = useState(false);

  const handleZipSubmit = async () => {
    setStep(2);
    // Simulate census enrichment preview
    setEnriched({
      median_income: 85000,
      median_age: 34,
      age_bracket: "25-34",
      income_tier: 3,
      family_status: "couple",
    });
  };

  const handleSubmit = async () => {
    setLoading(true);
    setError("");
    try {
      const result = await signupTier3({
        email, zip_code: zip,
        age_bracket: ageBracket || undefined,
        income_tier: incomeTier || undefined,
        family_status: familyStatus || undefined,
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
        <div className="text-4xl">🤝</div>
        <h1 className="text-2xl font-bold text-gray-900">Best of Both</h1>
        <p className="text-gray-600">We enrich from census data. You override what matters.</p>
      </div>

      {step === 1 && (
        <div className="space-y-4">
          <h2 className="font-semibold text-gray-800">Start with your basic info</h2>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Email</label>
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com" required
              className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-knock-500 outline-none" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">ZIP Code</label>
            <input type="text" value={zip} onChange={(e) => setZip(e.target.value)}
              placeholder="90210" required maxLength={5}
              className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-knock-500 outline-none" />
          </div>
          <Button variant="primary" label="Look Up My Area" onClick={handleZipSubmit} size="lg" />
        </div>
      )}

      {step === 2 && enriched && (
        <div className="space-y-4">
          <h2 className="font-semibold text-gray-800">Your Area Says</h2>
          <div className="bg-indigo-50 rounded-xl p-4 space-y-1 text-sm text-indigo-800">
            <div><strong>Median Income:</strong> ${enriched.median_income.toLocaleString()}</div>
            <div><strong>Median Age:</strong> {enriched.median_age}</div>
            <div><strong>Suggests:</strong> {enriched.age_bracket}, Income Tier {enriched.income_tier}, {enriched.family_status}</div>
          </div>

          <p className="text-sm text-gray-600">Override anything that doesn&apos;t fit you:</p>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Age Bracket</label>
            <select value={ageBracket} onChange={(e) => setAgeBracket(e.target.value)}
              className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-knock-500 outline-none bg-white">
              <option value="">Use census suggestion ({enriched.age_bracket})</option>
              <option value="18-24">18-24</option>
              <option value="25-34">25-34</option>
              <option value="35-44">35-44</option>
              <option value="45-54">45-54</option>
              <option value="55-64">55-64</option>
              <option value="65+">65+</option>
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Income</label>
            <select value={incomeTier} onChange={(e) => setIncomeTier(parseInt(e.target.value) || 0)}
              className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-knock-500 outline-none bg-white">
              <option value={0}>Use census suggestion (Tier {enriched.income_tier})</option>
              {[1,2,3,4,5].map((t) => (
                <option key={t} value={t}>Tier {t}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Family Status</label>
            <select value={familyStatus} onChange={(e) => setFamilyStatus(e.target.value)}
              className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-knock-500 outline-none bg-white">
              <option value="">Use census suggestion ({enriched.family_status})</option>
              <option value="single">Single</option>
              <option value="couple">Couple</option>
              <option value="young_kids">Young Kids</option>
              <option value="teens">Teens</option>
              <option value="empty_nest">Empty Nest</option>
            </select>
          </div>

          <div className="flex gap-2">
            <Button variant="ghost" label="Back" onClick={() => setStep(1)} />
            <Button variant="primary" label="Continue to Interests" onClick={() => setStep(3)} />
          </div>
        </div>
      )}

      {step === 3 && (
        <div className="space-y-4">
          <h2 className="font-semibold text-gray-800">Your Interests</h2>
          {["food","outdoors","arts","music","sports","shopping","nightlife","family","education","wellness"].map((cat) => (
            <button key={cat} onClick={() => setCategories((p) => p.includes(cat) ? p.filter((c) => c !== cat) : [...p, cat])}
              className={`w-full py-3 px-4 rounded-xl border text-sm capitalize text-left transition-colors ${
                categories.includes(cat) ? "bg-knock-600 text-white border-knock-600" : "bg-white text-gray-700 border-gray-200"
              }`}>{cat}</button>
          ))}
          <div className="flex gap-2">
            <Button variant="ghost" label="Back" onClick={() => setStep(2)} />
            <Button variant="primary" label="Next" onClick={() => setStep(4)} />
          </div>
        </div>
      )}

      {step === 4 && (
        <div className="space-y-4">
          <h2 className="font-semibold text-gray-800">Almost Done</h2>
          <div className="space-y-3">
            <div>
              <label className="text-sm font-medium text-gray-700">Adventure Level: {adventureLevel}/5</label>
              <input type="range" min="1" max="5" value={adventureLevel}
                onChange={(e) => setAdventureLevel(parseInt(e.target.value))}
                className="w-full h-2 bg-gray-200 rounded-lg accent-knock-600" />
            </div>
            <div>
              <label className="text-sm font-medium text-gray-700">Max Range: {maxRange} miles</label>
              <input type="range" min="1" max="30" value={maxRange}
                onChange={(e) => setMaxRange(parseInt(e.target.value))}
                className="w-full h-2 bg-gray-200 rounded-lg accent-knock-600" />
            </div>
          </div>
          {error && <div className="p-3 bg-red-50 text-red-700 rounded-xl text-sm">{error}</div>}
          <div className="flex gap-2">
            <Button variant="ghost" label="Back" onClick={() => setStep(3)} />
          <Button variant="primary" label={loading ? "Creating..." : "Done!"}
            onClick={handleSubmit} disabled={loading} />
          </div>
        </div>
      )}
    </div>
  );
}
