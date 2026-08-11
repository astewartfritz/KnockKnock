"use client";
import React, { useState, useEffect, useRef, Suspense } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Button, LoadingSpinner, verifySignInToken } from "@knock/shared";
import { setUserId } from "../../../lib/session";

type State = "working" | "done" | "failed" | "missing";

function VerifyInner() {
  const router = useRouter();
  const params = useSearchParams();
  const token = params.get("token") || "";

  const [state, setState] = useState<State>(token ? "working" : "missing");
  const [error, setError] = useState("");
  // React runs effects twice in development; without this the second pass
  // would redeem an already-consumed token and report a failed sign-in.
  const attempted = useRef(false);

  useEffect(() => {
    if (!token || attempted.current) return;
    attempted.current = true;

    // Redeeming happens here, on a POST from the page — not by loading the
    // link itself. Mail scanners and prefetchers follow links, and a token
    // spent by that GET would be gone before the recipient clicked it.
    verifySignInToken(token)
      .then((result) => {
        setUserId(result.user_id);
        setState("done");
        const next = sessionStorage.getItem("knock_after_login");
        sessionStorage.removeItem("knock_after_login");
        router.replace(next || "/feed");
      })
      .catch((err: any) => {
        setError(err.detail || err.message || "That link didn't work.");
        setState("failed");
      });
  }, [token, router]);

  if (state === "working") {
    return <LoadingSpinner label="Signing you in..." />;
  }

  if (state === "done") {
    return (
      <div className="text-center py-12 space-y-3">
        <div className="text-4xl">👋</div>
        <h1 className="text-xl font-bold text-gray-900">You&apos;re in</h1>
        <p className="text-sm text-gray-500">Taking you to your knocks...</p>
      </div>
    );
  }

  return (
    <div className="text-center py-12 space-y-4">
      <div className="text-4xl">🔒</div>
      <h1 className="text-xl font-bold text-gray-900">
        {state === "missing" ? "No sign-in link found" : "That link didn't work"}
      </h1>
      <p className="text-sm text-gray-600 max-w-sm mx-auto">
        {state === "missing"
          ? "Open the link from your email, or request a new one."
          : error}
      </p>
      <Link href="/login">
        <Button variant="primary" label="Get a new link" />
      </Link>
    </div>
  );
}

export default function VerifyPage() {
  // useSearchParams needs a Suspense boundary during prerender.
  return (
    <Suspense fallback={<LoadingSpinner label="Signing you in..." />}>
      <VerifyInner />
    </Suspense>
  );
}
