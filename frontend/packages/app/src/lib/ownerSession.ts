import { setToken, getToken } from "@knock/shared";

export function getOwnerId(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("knock_owner_id");
}

export function setOwnerId(ownerId: string): void {
  localStorage.setItem("knock_owner_id", ownerId);
}

/** Claimed only when we hold both the id and the token that scopes writes. */
export function isOwner(): boolean {
  return Boolean(getOwnerId() && getToken("owner"));
}

export function clearOwnerId(): void {
  localStorage.removeItem("knock_owner_id");
  setToken("owner", null);
}
