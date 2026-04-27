import { describe, it, expect, beforeEach } from "vitest";
import {
  getAccessToken,
  storeTokens,
  clearTokens,
  decodePayload,
  isExpired,
} from "../lib/auth";

const FUTURE_TOKEN =
  // header.{"sub":"test@x","user_id":1,"name":"Test","role":"owner","exp":9999999999}.sig
  "eyJhbGciOiJIUzI1NiJ9." +
  btoa(
    JSON.stringify({
      sub: "test@x",
      user_id: 1,
      name: "Test",
      role: "owner",
      exp: 9999999999,
    }),
  ).replace(/=/g, "") +
  ".sig";

const EXPIRED_TOKEN =
  "eyJhbGciOiJIUzI1NiJ9." +
  btoa(
    JSON.stringify({
      sub: "test@x",
      user_id: 1,
      name: "Test",
      role: "owner",
      exp: 1,
    }),
  ).replace(/=/g, "") +
  ".sig";

beforeEach(() => {
  clearTokens();
});

describe("auth token storage", () => {
  it("returns null when no token stored", () => {
    expect(getAccessToken()).toBeNull();
  });

  it("stores and retrieves access token", () => {
    storeTokens("access123", "refresh456");
    expect(getAccessToken()).toBe("access123");
  });

  it("clears tokens", () => {
    storeTokens("access123", "refresh456");
    clearTokens();
    expect(getAccessToken()).toBeNull();
  });
});

describe("decodePayload", () => {
  it("decodes a valid JWT payload", () => {
    const payload = decodePayload(FUTURE_TOKEN);
    expect(payload).not.toBeNull();
    expect(payload!.sub).toBe("test@x");
    expect(payload!.role).toBe("owner");
  });

  it("returns null for garbage input", () => {
    expect(decodePayload("not.a.jwt")).toBeNull();
  });
});

describe("isExpired", () => {
  it("returns false for a future token", () => {
    expect(isExpired(FUTURE_TOKEN)).toBe(false);
  });

  it("returns true for an expired token", () => {
    expect(isExpired(EXPIRED_TOKEN)).toBe(true);
  });
});
