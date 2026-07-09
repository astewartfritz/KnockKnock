"use client";
import React, { useState, useCallback, useRef, useEffect } from "react";
import type { GeoFence } from "../types";

interface GeoFenceDrawerProps {
  onFenceComplete: (fence: GeoFence) => void;
  initialPoints?: [number, number][];
  center?: [number, number];
}

export function GeoFenceDrawer({ onFenceComplete, initialPoints, center }: GeoFenceDrawerProps) {
  const [points, setPoints] = useState<[number, number][]>(initialPoints || []);
  const [mapReady, setMapReady] = useState(false);
  const mapRef = useRef<HTMLDivElement>(null);
  const mapInstance = useRef<any>(null);
  const drawnLayer = useRef<any>(null);

  useEffect(() => {
    if (typeof window === "undefined" || mapInstance.current) return;

    const initMap = async () => {
      const leafletModule: any = await import("leaflet");
      // leaflet-draw mutates the CJS leaflet module object directly (adding
      // L.Draw / L.Control.Draw) after the bundler's ESM-interop namespace
      // for `import("leaflet")` is already snapshotted, so those additions
      // never show up on the namespace object — read off .default instead,
      // which is the actual object leaflet-draw's UMD wrapper mutates.
      const L: any = leafletModule.default ?? leafletModule;
      await import("leaflet/dist/leaflet.css");
      await import("leaflet-draw");
      await import("leaflet-draw/dist/leaflet.draw.css");

      if (!mapRef.current) return;

      mapInstance.current = L.map(mapRef.current, {
        center: center || [39.8283, -98.5795],
        zoom: 13,
      });

      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap contributors",
      }).addTo(mapInstance.current);

      const drawnItems = new L.FeatureGroup();
      mapInstance.current.addLayer(drawnItems);
      drawnLayer.current = drawnItems;

      const drawControl = new L.Control.Draw({
        draw: {
          polygon: { allowIntersection: false, showArea: true },
          circle: false,
          rectangle: false,
          polyline: false,
          marker: false,
          circlemarker: false,
        },
        edit: false as unknown as any,
      });
      mapInstance.current.addControl(drawControl);

      mapInstance.current.on(L.Draw.Event.CREATED, (e: any) => {
        drawnItems.clearLayers();
        drawnItems.addLayer(e.layer);
        const latlngs = e.layer.getLatLngs()[0] as any[];
        const pts: [number, number][] = latlngs.map((ll: any) => [ll.lat, ll.lng]);
        setPoints(pts);
        onFenceComplete({ points: pts, radius_meters: 0 });
      });

      if (initialPoints && initialPoints.length > 0) {
        const polygon = L.polygon(initialPoints as any).addTo(drawnItems);
        mapInstance.current.fitBounds(polygon.getBounds());
      }

      setMapReady(true);
    };

    initMap();

    return () => {
      if (mapInstance.current) {
        mapInstance.current.remove();
        mapInstance.current = null;
      }
    };
  }, []);

  const clearFence = useCallback(() => {
    if (drawnLayer.current) {
      drawnLayer.current.clearLayers();
    }
    setPoints([]);
    onFenceComplete({ points: [], radius_meters: 0 });
  }, [onFenceComplete]);

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-gray-700">
          {points.length > 0
            ? `Polygon with ${points.length} points`
            : "Draw a geo-fence on the map"}
        </span>
        {points.length > 0 && (
          <button
            onClick={clearFence}
            className="text-sm text-red-600 hover:text-red-800"
          >
            Clear
          </button>
        )}
      </div>
      <div
        ref={mapRef}
        className="rounded-xl border border-gray-200"
        style={{ height: "350px", width: "100%" }}
      />
    </div>
  );
}
