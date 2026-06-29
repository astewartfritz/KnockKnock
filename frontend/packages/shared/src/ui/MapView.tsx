"use client";
import React, { useEffect, useRef } from "react";
import type { ScoredKnock } from "../types";

interface MapViewProps {
  center: [number, number];
  zoom?: number;
  knocks: ScoredKnock[];
  onKnockTap?: (eventId: string) => void;
  height?: string;
}

export function MapView({ center, zoom = 13, knocks, onKnockTap, height = "400px" }: MapViewProps) {
  const mapRef = useRef<HTMLDivElement>(null);
  const mapInstance = useRef<any>(null);
  const markers = useRef<any[]>([]);

  useEffect(() => {
    if (typeof window === "undefined" || mapInstance.current) return;

    const loadMap = async () => {
      const L = await import("leaflet");
      await import("leaflet/dist/leaflet.css");

      if (!mapRef.current || mapInstance.current) return;

      mapInstance.current = L.map(mapRef.current, {
        center: center as [number, number],
        zoom,
        zoomControl: true,
      });

      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap contributors",
        maxZoom: 19,
      }).addTo(mapInstance.current);
    };

    loadMap();

    return () => {
      if (mapInstance.current) {
        mapInstance.current.remove();
        mapInstance.current = null;
      }
    };
  }, []);

  // Update center when it changes
  useEffect(() => {
    if (mapInstance.current && center) {
      mapInstance.current.setView(center, zoom);
    }
  }, [center[0], center[1], zoom]);

  // Render knock markers
  useEffect(() => {
    if (!mapInstance.current || typeof window === "undefined") return;

    const L = require("leaflet");

    // Clear old markers
    markers.current.forEach((m: any) => m.remove());
    markers.current = [];

    knocks.forEach((knock) => {
      // For demo purposes, place near center with small random offset
      const lat = center[0] + (Math.random() - 0.5) * 0.02;
      const lng = center[1] + (Math.random() - 0.5) * 0.02;

      const score = knock.score;
      const color = score > 0.7 ? "#4f46e5" : score > 0.4 ? "#f59e0b" : "#9ca3af";
      const size = 12 + score * 12;

      const icon = L.divIcon({
        className: "knock-marker",
        html: `<div style="
          width: ${size}px; height: ${size}px;
          background: ${color}; border: 2px solid white;
          border-radius: 50%; box-shadow: 0 2px 6px rgba(0,0,0,0.3);
          cursor: pointer; display: flex; align-items: center; justify-content: center;
          font-size: ${size * 0.4}px; color: white; font-weight: bold;
        ">${Math.round(score * 100)}</div>`,
        iconSize: [size + 8, size + 8],
        iconAnchor: [(size + 8) / 2, (size + 8) / 2],
      });

      const marker = L.marker([lat, lng], { icon }).addTo(mapInstance.current);
      marker.bindPopup(
        `<strong>${knock.event_name}</strong><br/>${knock.explain}<br/>${(knock.distance_miles).toFixed(1)} mi`
      );
      marker.on("click", () => onKnockTap?.(knock.event_id));
      markers.current.push(marker);
    });
  }, [knocks, center]);

  return (
    <div className="relative rounded-xl overflow-hidden border border-gray-200">
      <div ref={mapRef} style={{ height, width: "100%", zIndex: 0 }} />
      <style>{`
        .knock-marker {
          background: none !important;
          border: none !important;
        }
        .leaflet-container {
          font-family: inherit;
        }
      `}</style>
    </div>
  );
}
