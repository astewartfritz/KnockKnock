export function getUserId(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("knock_user_id");
}

export function clearUserId(): void {
  localStorage.removeItem("knock_user_id");
}
