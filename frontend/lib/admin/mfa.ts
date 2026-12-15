import { renderSVG } from "uqr";
import { AdminApiError } from "./client";
import type { Me } from "./types";

/** Lo que responde el login: listo, o falta el código, o falta configurar la app. */
export type LoginStep = "done" | "mfa" | "enroll";
export type LoginOut = { step: LoginStep; me: Me | null };
export type MfaSetup = { secret: string; otpauth_uri: string };
export type MfaEnrolled = { me: Me; recovery_codes: string[] };

/** La clave en grupos de 4, como la piden las apps al escribirla a mano. */
export function groupSecret(secret: string): string {
  return secret.match(/.{1,4}/g)?.join(" ") ?? secret;
}

/** QR del enlace otpauth como imagen: la CSP del panel permite `data:` en img-src. */
export function qrDataUrl(uri: string): string {
  const svg = renderSVG(uri, { ecc: "M", border: 2, pixelSize: 8, whiteColor: "#ffffff", blackColor: "#000000" });
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

/** Texto del archivo de códigos de respaldo. */
export function recoveryCodesText(email: string, codes: string[]): string {
  return [
    "Eleven Boutique: códigos de respaldo del panel",
    `Cuenta: ${email}`,
    "",
    "Cada código sirve una sola vez, en lugar del código de la app.",
    "",
    ...codes,
    "",
  ].join("\n");
}

/** Qué pasó con el código, en palabras para el usuario. `restart`: hay que volver a la contraseña. */
export function codeErrorMessage(cause: unknown): { message: string; restart: boolean } {
  if (cause instanceof AdminApiError) {
    if (cause.code === "invalid_code" || cause.status === 422) {
      return { message: "Código incorrecto o ya usado. Use el más reciente de la app.", restart: false };
    }
    if (cause.status === 429 && cause.code === "too_many_attempts") {
      return { message: "Demasiados intentos fallidos. El acceso con este correo queda bloqueado 15 minutos.", restart: true };
    }
    if (cause.status === 429) {
      return { message: "Demasiados intentos seguidos. Espere un minuto e intente de nuevo.", restart: false };
    }
    if (cause.status === 401 || cause.status === 409) {
      return { message: "La verificación expiró o tuvo demasiados intentos. Vuelva a escribir su contraseña.", restart: true };
    }
  }
  return { message: "No fue posible verificar el código. Intente de nuevo en unos minutos.", restart: false };
}
