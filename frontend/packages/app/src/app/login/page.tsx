"use client";
import React, { useState, useEffect, Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Button, requestSignInLink, getAuthStatus } from "@knock/shared";

function LoginForm() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [devNote, setDevNote] = useState("");
  // Where to land after signing in — the portal sends people here mid-task.
  const next = useSearchParams().get("next") || "";

  useEffect(() => {
    // When mail isn't configured the link is written to the server log, and
    // saying so beats letting someone wait for an email that never arrives.
    getAuthStatus()
      .then((s) => {
        if (!s.email_delivery) {
          setDevNote("Email delivery isn't configured on this server — the sign-in link is printed in the server log.");
        }
      })
      .catch(() => {});
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      await requestSignInLink(email.trim());
      if (next) sessionStorage.setItem("knock_after_login", next);
      setSent(true);
    } catch (err: any) {
      setError(err.detail || err.message || "Couldn't send a sign-in link");
    } finally {
      setLoading(false);
    }
  };

  if (sent) {
    return (
      <div className="space-y-6 text-center py-10">
        <div className="text-4xl">📬</div>
        <h1 className="text-2xl font-bold text-gray-900">Check your inbox</h1>
        {/* Phrased so it doesn't reveal whether the address has an account. */}
        <p className="text-gray-600 max-w-sm mx-auto">
          If <span className="font-medium text-gray-900">{email}</span> has a Knock Knock
          account, a sign-in link is on its way. It works once and expires in 15 minutes.
        </p>
        {devNote && (
          <p className="text-xs text-amber-700 bg-amber-50 rounded-xl p-3 max-w-sm mx-auto">
            {devNote}
          </p>
        )}
        <button
          onClick={() => setSent(false)}
          className="text-sm text-knock-600 hover:text-knock-700 underline"
        >
          Use a different address
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="text-center space-y-2">
        <div className="text-4xl">🔑</div>
        <h1 className="text-2xl font-bold text-gray-900">Sign in</h1>
        <p className="text-gray-600">
          We&apos;ll email you a link. No password to remember.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="email">
            Email
          </label>
          <input
            id="email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            required
            autoComplete="email"
            className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-knock-500 focus:border-knock-500 outline-none"
          />
        </div>

        {error && <div className="p-3 bg-red-50 text-red-700 rounded-xl text-sm">{error}</div>}

        <Button
          variant="primary"
          label={loading ? "Sending..." : "Email me a link"}
          onClick={handleSubmit as any}
          disabled={loading}
          size="lg"
        />
      </form>

      {devNote && <p className="text-xs text-gray-400 text-center">{devNote}</p>}

      <p className="text-sm text-gray-500 text-center">
        New here?{" "}
        <Link href="/signup" className="text-knock-600 hover:text-knock-700 underline">
          Create an account
        </Link>
      </p>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={null}>
      <LoginForm />
    </Suspense>
  );
}
