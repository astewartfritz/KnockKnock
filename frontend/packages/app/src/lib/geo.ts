// Falls back to the seeded demo area (downtown LA) when geolocation is
// denied, unavailable, or times out, so the feed still has something to show.
const FALLBACK_COORDS: [number, number] = [34.0522, -118.2437];

export function getCurrentPosition(fallback: [number, number] = FALLBACK_COORDS): Promise<[number, number]> {
  return new Promise((resolve) => {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      resolve(fallback);
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => resolve([pos.coords.latitude, pos.coords.longitude]),
      () => resolve(fallback),
      { timeout: 5000 }
    );
  });
}
