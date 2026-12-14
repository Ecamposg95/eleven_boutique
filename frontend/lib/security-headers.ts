/**
 * Cabeceras de seguridad del sitio.
 *
 * La tienda se genera estática (ISR), así que su CSP no puede llevar nonce: permite los scripts
 * en línea que Next inyecta, pero nada de fuera. El panel siempre se renderiza por petición, y
 * ahí proxy.ts pone una CSP estricta con nonce: solo corre el JavaScript que el servidor firmó.
 * Imágenes de https: porque las fotos llegan de Cloudinary y de los hosts que diga el entorno.
 */

const isDev = process.env.NODE_ENV === "development";

function policy(script: string): string {
  return [
    "default-src 'self'",
    `script-src ${script}${isDev ? " 'unsafe-eval'" : ""}`,
    // Los atributos style= de React no aceptan nonce: el estilo en línea queda permitido.
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob: https:",
    "font-src 'self'",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    ...(isDev ? [] : ["upgrade-insecure-requests"]),
  ].join("; ");
}

export const SITE_CSP = policy("'self' 'unsafe-inline'");

export function adminCsp(nonce: string): string {
  return policy(`'self' 'nonce-${nonce}' 'strict-dynamic'`);
}

export const SECURITY_HEADERS: { key: string; value: string }[] = [
  ...(isDev ? [] : [{ key: "Strict-Transport-Security", value: "max-age=31536000" }]),
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=(), usb=()" },
  { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
];
