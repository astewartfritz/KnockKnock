"use client";
import React from "react";
import type { ScoredKnock } from "../types";
import { Badge } from "./Badge";
import { Button } from "./Button";

interface KnockCardProps {
  knock: ScoredKnock;
  onSave?: (eventId: string) => void;
  onNavigate?: (eventId: string) => void;
  onDismiss?: (eventId: string) => void;
  compact?: boolean;
}

const categoryColors: Record<string, string> = {
  food: "green",
  outdoors: "blue",
  arts: "indigo",
  music: "amber",
  sports: "green",
  shopping: "blue",
  nightlife: "indigo",
  family: "green",
  education: "amber",
  wellness: "blue",
};

const categoryEmoji: Record<string, string> = {
  food: "\uD83C\uDF54",
  outdoors: "\uD83C\uDF3F",
  arts: "\uD83C\uDFA8",
  music: "\uD83C\uDFB5",
  sports: "\u26BD",
  shopping: "\uD83D\uDED2",
  nightlife: "\uD83C\uDF83",
  family: "\uD83D\uDC6A",
  education: "\uD83D\uDCDA",
  wellness: "\uD83E\uDDD8",
};

export function KnockCard({ knock, onSave, onNavigate, onDismiss, compact }: KnockCardProps) {
  const color = (categoryColors[knock.category] || "gray") as "indigo" | "green" | "amber" | "gray" | "blue";
  const emoji = categoryEmoji[knock.category] || "\uD83D\uDCCD";

  if (compact) {
    return (
      <div className="flex items-center gap-3 p-3 bg-white rounded-lg border border-gray-200 hover:border-indigo-300 hover:shadow-sm transition-all cursor-pointer">
        <span className="text-xl">{emoji}</span>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <span className="font-medium text-gray-900 truncate">{knock.event_name}</span>
            <Badge text={knock.category} color={color} />
          </div>
          <div className="flex items-center gap-3 mt-0.5">
            <span className="text-xs flex items-center gap-1">
              <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
              </svg>
              {knock.distance_miles.toFixed(1)} mi
            </span>
            <span className="text-xs text-gray-500">{knock.explain}</span>
          </div>
        </div>
        <div className="flex items-center gap-1 shrink-0">
          <span className="text-xs font-medium text-indigo-600">{Math.round(knock.score * 100)}%</span>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden hover:shadow-md transition-shadow">
      <div className="p-5">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-3">
            <span className="text-2xl">{emoji}</span>
            <div>
              <h3 className="text-lg font-semibold text-gray-900">{knock.event_name}</h3>
              <div className="flex items-center gap-2 mt-1">
                <Badge text={knock.category} color={color} />
                <span className="text-sm text-gray-500">
                  {knock.distance_miles.toFixed(1)} miles away
                </span>
              </div>
            </div>
          </div>
          <div className="text-right">
            <div className="text-2xl font-bold text-indigo-600">{Math.round(knock.score * 100)}%</div>
            <div className="text-xs text-gray-500">match</div>
          </div>
        </div>

        <div className="mt-3 px-3 py-2 bg-indigo-50 rounded-lg">
          <p className="text-sm text-indigo-700">{knock.explain}</p>
        </div>

        <div className="flex items-center gap-2 mt-4">
          {onNavigate && (
            <Button
              variant="primary"
              label="Go"
              size="sm"
              onClick={() => onNavigate(knock.event_id)}
            />
          )}
          {onSave && (
            <Button
              variant="secondary"
              label="Save"
              size="sm"
              onClick={() => onSave(knock.event_id)}
            />
          )}
          {onDismiss && (
            <Button
              variant="ghost"
              label="Not for me"
              size="sm"
              onClick={() => onDismiss(knock.event_id)}
            />
          )}
        </div>
      </div>
    </div>
  );
}
