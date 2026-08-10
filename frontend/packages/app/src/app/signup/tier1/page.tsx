"use client";
import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { signupTier1 } from "@knock/shared";
import { Button } from "@knock/shared";
import { setUserId } from "../../../lib/session";

export default function Tier1Page() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [zip, setZip] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const result = await signupTier1(email, zip);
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
        <div className="text-4xl">⚡</div>
        <h1 className="text-2xl font-bold text-gray-900">Fast Start</h1>
        <p className="text-gray-600">
          Email + ZIP. We enrich with public census data. Simple.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Email</label>
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            required
            className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-knock-500 focus:border-knock-500 outline-none"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">ZIP Code</label>
          <input
            type="text"
            value={zip}
            onChange={(e) => setZip(e.target.value)}
            placeholder="90210"
            required
            maxLength={5}
            pattern="[0-9]{5}"
            className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-knock-500 focus:border-knock-500 outline-none"
          />
        </div>

        {error && (
          <div className="p-3 bg-red-50 text-red-700 rounded-xl text-sm">{error}</div>
        )}

        <Button
          variant="primary"
          label={loading ? "Setting up..." : "Start Getting Knocks"}
          onClick={handleSubmit as any}
          disabled={loading}
          size="lg"
        />
      </form>

      <div className="bg-indigo-50 rounded-xl p-4">
        <p className="text-sm text-indigo-700">
          <strong>What happens:</strong> We use your ZIP to find your census tract, then pull income,
          age, and family data from the Census Bureau. You&apos;ll get knocks based on what people
          like you in your area enjoy.
        </p>
      </div>
    </div>
  );
}
