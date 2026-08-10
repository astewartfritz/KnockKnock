import { setToken, getToken } from "@knock/shared";

export function getUserId(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("knock_user_id");
}

export function setUserId(userId: string): void {
  localStorage.setItem("knock_user_id", userId);
}

/** Signed in only when we hold both the id and a token to act with. */
export function isSignedIn(): boolean {
  return Boolean(getUserId() && getToken("user"));
}

export function clearUserId(): void {
  localStorage.removeItem("knock_user_id");
  setToken("user", null);
}
