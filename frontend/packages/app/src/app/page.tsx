"use client";
import React from "react";
import Link from "next/link";

export default function WelcomePage() {
  return (
    <div className="flex flex-col items-center justify-center min-h-[80vh] text-center space-y-8">
      <div className="space-y-2">
        <div className="text-5xl mb-4">
          <span className="inline-block bg-knock-100 text-knock-600 px-4 py-2 rounded-2xl text-6xl">
            👋
          </span>
        </div>
        <h1 className="text-3xl font-bold text-gray-900">Knock Knock</h1>
        <p className="text-lg text-gray-600 max-w-sm">
          Knows your area, knows your people, sends the right knock.
        </p>
      </div>

      <div className="w-full space-y-3">
        <Link
          href="/signup"
          className="block w-full py-3 px-6 bg-knock-600 text-white text-center rounded-xl font-medium hover:bg-knock-700 transition-colors"
        >
          Get Started
        </Link>
        <Link
          href="/feed"
          className="block w-full py-3 px-6 bg-white text-gray-800 text-center rounded-xl font-medium border border-gray-200 hover:bg-gray-50 transition-colors"
        >
          See What&apos;s Nearby
        </Link>
        <Link
          href="/login"
          className="block w-full py-2 text-center text-sm text-gray-500 hover:text-gray-700"
        >
          Already have an account? Sign in
        </Link>
      </div>

      <div className="grid grid-cols-3 gap-4 w-full text-center">
        <div className="p-3 bg-white rounded-xl border border-gray-100">
          <div className="text-2xl mb-1">📍</div>
          <div className="text-xs text-gray-600">Location-triggered</div>
        </div>
        <div className="p-3 bg-white rounded-xl border border-gray-100">
          <div className="text-2xl mb-1">🎯</div>
          <div className="text-xs text-gray-600">For people like you</div>
        </div>
        <div className="p-3 bg-white rounded-xl border border-gray-100">
          <div className="text-2xl mb-1">⚡</div>
          <div className="text-xs text-gray-600">Real-time knocks</div>
        </div>
      </div>

      <p className="text-xs text-gray-400">
        No broker. Your data, your control.
      </p>

      <Link href="/portal" className="text-xs text-gray-400 hover:text-gray-600 underline">
        I run an event or business
      </Link>
    </div>
  );
}
