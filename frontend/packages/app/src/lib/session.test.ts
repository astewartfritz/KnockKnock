/**
 * Signed in means holding both an id and a token to act with.
 *
 * An id alone is what the app used to treat as a session, which meant a
 * cleared or expired token still looked signed in and every call 401'd.
 */
import { describe, it, expect, beforeEach } from "vitest";
import { setToken } from "@knock/shared";
import { getUserId, setUserId, isSignedIn, clearUserId } from "./session";
import { getOwnerId, setOwnerId, isOwner, clearOwnerId } from "./ownerSession";

beforeEach(() => {
  setToken("user", null);
  setToken("owner", null);
});

describe("user session", () => {
  it("is not signed in with neither piece", () => {
    expect(isSignedIn()).toBe(false);
  });

  it("is not signed in with only an id", () => {
    setUserId("u1");
    expect(isSignedIn()).toBe(false);
  });

  it("is not signed in with only a token", () => {
    setToken("user", "t");
    expect(isSignedIn()).toBe(false);
  });

  it("is signed in with both", () => {
    setUserId("u1");
    setToken("user", "t");
    expect(isSignedIn()).toBe(true);
    expect(getUserId()).toBe("u1");
  });

  it("signing out drops the id and the token together", () => {
    setUserId("u1");
    setToken("user", "t");
    clearUserId();
    expect(getUserId()).toBeNull();
    expect(isSignedIn()).toBe(false);
  });
});

describe("owner session", () => {
  it("needs both the name and its token", () => {
    setOwnerId("joes");
    expect(isOwner()).toBe(false);
    setToken("owner", "o");
    expect(isOwner()).toBe(true);
    expect(getOwnerId()).toBe("joes");
  });

  it("switching business clears both", () => {
    setOwnerId("joes");
    setToken("owner", "o");
    clearOwnerId();
    expect(isOwner()).toBe(false);
    expect(getOwnerId()).toBeNull();
  });

  it("is independent of the user session", () => {
    setUserId("u1");
    setToken("user", "t");
    setOwnerId("joes");
    setToken("owner", "o");

    clearOwnerId();
    // Signing out of a business must not sign you out of your account.
    expect(isSignedIn()).toBe(true);
    expect(isOwner()).toBe(false);
  });
});
