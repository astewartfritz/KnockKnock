export function getOwnerId(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("knock_owner_id");
}

export function setOwnerId(ownerId: string): void {
  localStorage.setItem("knock_owner_id", ownerId);
}

export function clearOwnerId(): void {
  localStorage.removeItem("knock_owner_id");
}
