"use client";
import React from "react";

interface SerendipitySliderProps {
  value: number;
  onChange: (value: number) => void;
  disabled?: boolean;
}

const labels = [
  { value: 0.0, label: "Safe Bet", sub: "Stick to what you know" },
  { value: 0.5, label: "Balanced", sub: "Mix of familiar & new" },
  { value: 1.0, label: "Surprise Me", sub: "Try something different" },
];

export function SerendipitySlider({ value, onChange, disabled }: SerendipitySliderProps) {
  const current = labels.find(
    (l) => Math.abs(l.value - value) < 0.01
  ) || labels[1];

  return (
    <div className="space-y-2">
      <div className="flex justify-between text-sm">
        <span className="font-medium text-gray-700">Safe Bet</span>
        <span className="font-medium text-gray-700">Surprise Me</span>
      </div>
      <input
        type="range"
        min="0"
        max="1"
        step="0.05"
        value={value}
        onChange={(e) => onChange(parseFloat(e.target.value))}
        disabled={disabled}
        className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-indigo-600"
      />
      <div className="text-center">
        <span className="text-sm font-medium text-indigo-600">{current.label}</span>
        <span className="text-xs text-gray-500 ml-2">{current.sub}</span>
      </div>
    </div>
  );
}
