import React from "react";

interface BadgeProps {
  text: string;
  color?: "indigo" | "green" | "amber" | "gray" | "blue";
}

const colors: Record<string, string> = {
  indigo: "bg-indigo-100 text-indigo-700",
  green: "bg-green-100 text-green-700",
  amber: "bg-amber-100 text-amber-700",
  gray: "bg-gray-100 text-gray-700",
  blue: "bg-blue-100 text-blue-700",
};

export function Badge({ text, color = "gray" }: BadgeProps) {
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${colors[color]}`}>
      {text}
    </span>
  );
}
