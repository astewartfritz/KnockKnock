import { apiGet, apiPost, setToken } from "./client";

interface RequestLinkResult {
  sent: boolean;
  message: string;
}

interface VerifyResult {
  user_id: string;
  token: string;
  email: string;
  email_verified: boolean;
}

interface MeResult {
  user_id: string;
  email: string;
  email_verified: boolean;
  signup_tier: string;
}

/**
 * Ask for a sign-in link. The reply is deliberately the same whether or not
 * the address has an account, so the UI must not imply otherwise.
 */
export function requestSignInLink(email: string) {
  return apiPost<RequestLinkResult>("/api/auth/request-link", { email });
}

/** Redeem a sign-in link and adopt the session it returns. */
export function verifySignInToken(token: string) {
  return apiPost<VerifyResult>("/api/auth/verify", { token }).then((result) => {
    setToken("user", result.token);
    return result;
  });
}

export function getMe() {
  return apiGet<MeResult>("/api/auth/me", undefined, "user");
}

export function getAuthStatus() {
  return apiGet<{ email_delivery: boolean; reason: string }>("/api/auth/status");
}
