"use client";
import React from "react";
import Link from "next/link";

const tiers = [
  {
    id: "tier1",
    name: "Fast Start",
    desc: "Email + ZIP code. We enrich from public census data.",
    emoji: "⚡",
    href: "/signup/tier1",
    color: "border-knock-200 hover:border-knock-500",
  },
  {
    id: "tier2",
    name: "Full Control",
    desc: "You fill the quiz. No broker, no enrichment — your data, your rules.",
    emoji: "🎯",
    href: "/signup/tier2",
    color: "border-green-200 hover:border-green-500",
  },
  {
    id: "tier3",
    name: "Best of Both",
    desc: "Census enrichment + your preferences override where they differ.",
    emoji: "🤝",
    href: "/signup/tier3",
    color: "border-amber-200 hover:border-amber-500",
  },
];

export default function SignupPage() {
  return (
    <div className="space-y-6">
      <div className="text-center space-y-2">
        <h1 className="text-2xl font-bold text-gray-900">Choose Your Path</h1>
        <p className="text-gray-600">How much do you want to tell us?</p>
      </div>

      <div className="space-y-3">
        {tiers.map((tier) => (
          <Link
            key={tier.id}
            href={tier.href}
            className={`block p-4 bg-white rounded-xl border-2 ${tier.color} transition-all hover:shadow-sm`}
          >
            <div className="flex items-start gap-3">
              <span className="text-2xl">{tier.emoji}</span>
              <div>
                <h3 className="font-semibold text-gray-900">{tier.name}</h3>
                <p className="text-sm text-gray-600 mt-0.5">{tier.desc}</p>
              </div>
            </div>
          </Link>
        ))}
      </div>

      <Link href="/feed" className="block text-center text-sm text-gray-500 hover:text-gray-700">
        Skip — see what&apos;s nearby
      </Link>
      <p className="text-center text-sm text-gray-500">
        Already have an account?{" "}
        <Link href="/login" className="text-knock-600 hover:text-knock-700 underline">
          Sign in
        </Link>
      </p>
    </div>
  );
}
