/* Knock Knock service worker — receives Web Push and opens the right event. */

// Take over immediately so a freshly-registered worker can receive a push
// without the user having to reload first.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

const FALLBACK = {
  title: "Knock knock",
  body: "Something nearby might be for you.",
  url: "/feed",
};

function parsePayload(event) {
  if (!event.data) return FALLBACK;
  try {
    return { ...FALLBACK, ...event.data.json() };
  } catch {
    // A push service may deliver a plain string, or nothing at all.
    return { ...FALLBACK, body: event.data.text() || FALLBACK.body };
  }
}

self.addEventListener("push", (event) => {
  const payload = parsePayload(event);

  event.waitUntil(
    self.registration.showNotification(payload.title, {
      body: payload.body,
      icon: "/icon-192.png",
      badge: "/icon-192.png",
      // Collapse repeat knocks for the same event instead of stacking them.
      tag: payload.event_id ? `knock-${payload.event_id}` : "knock",
      renotify: false,
      data: {
        url: payload.url || FALLBACK.url,
        knock_id: payload.knock_id || "",
        event_id: payload.event_id || "",
      },
      actions: [
        { action: "open", title: "Take a look" },
        { action: "dismiss", title: "Not for me" },
      ],
    })
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  if (event.action === "dismiss") return;

  const target = (event.notification.data && event.notification.data.url) || FALLBACK.url;

  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((clients) => {
      // Reuse an open tab when there is one rather than piling up windows.
      for (const client of clients) {
        if ("focus" in client) {
          client.navigate(target);
          return client.focus();
        }
      }
      return self.clients.openWindow(target);
    })
  );
});
