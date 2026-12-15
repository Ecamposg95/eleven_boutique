import { describe, expect, it } from "vitest";
import { AdminApiError } from "./client";
import { codeErrorMessage, groupSecret, recoveryCodesText } from "./mfa";

describe("groupSecret", () => {
  it("agrupa de 4 en 4", () => {
    expect(groupSecret("ABCDEFGHIJ")).toBe("ABCD EFGH IJ");
  });
});

describe("recoveryCodesText", () => {
  it("lleva la cuenta y un código por línea", () => {
    const text = recoveryCodesText("ana@eleven.example", ["aaaaa-bbbbb", "ccccc-ddddd"]);
    expect(text).toContain("Cuenta: ana@eleven.example");
    expect(text.split("\n")).toEqual(expect.arrayContaining(["aaaaa-bbbbb", "ccccc-ddddd"]));
  });
});

describe("codeErrorMessage", () => {
  it("un código mal escrito deja reintentar", () => {
    expect(codeErrorMessage(new AdminApiError(401, "invalid_code", "x"))).toMatchObject({ restart: false });
  });
  it("sin sesión pendiente vuelve a la contraseña", () => {
    expect(codeErrorMessage(new AdminApiError(401, "unauthorized", "x"))).toMatchObject({ restart: true });
  });
  it("el bloqueo por correo vuelve a la contraseña; el límite por minuto no", () => {
    expect(codeErrorMessage(new AdminApiError(429, "too_many_attempts", "x")).restart).toBe(true);
    expect(codeErrorMessage(new AdminApiError(429, "too_many_requests", "x")).restart).toBe(false);
  });
});
