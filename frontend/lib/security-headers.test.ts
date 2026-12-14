import { describe, expect, it } from "vitest";
import { SECURITY_HEADERS, SITE_CSP, adminCsp } from "./security-headers";

const directive = (csp: string, name: string) => csp.split("; ").find((part) => part.startsWith(`${name} `));

describe("security headers", () => {
  it("la tienda solo carga scripts propios y no se deja enmarcar", () => {
    expect(directive(SITE_CSP, "script-src")).toBe("script-src 'self' 'unsafe-inline'");
    expect(directive(SITE_CSP, "frame-ancestors")).toBe("frame-ancestors 'none'");
    expect(directive(SITE_CSP, "object-src")).toBe("object-src 'none'");
    expect(directive(SITE_CSP, "connect-src")).toBe("connect-src 'self'");
  });
  it("el panel exige el nonce y no acepta scripts en línea", () => {
    const csp = adminCsp("abc123");
    expect(directive(csp, "script-src")).toBe("script-src 'self' 'nonce-abc123' 'strict-dynamic'");
    expect(csp).not.toMatch(/script-src[^;]*unsafe-inline/);
  });
  it("incluye las cabeceras básicas", () => {
    const keys = SECURITY_HEADERS.map((header) => header.key);
    for (const key of ["X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy", "Permissions-Policy"]) {
      expect(keys).toContain(key);
    }
  });
});
