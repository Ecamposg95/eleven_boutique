"use client";

import { type FormEvent, useState } from "react";
import { Wordmark } from "@/components/Wordmark";
import { AdminApiError, api } from "@/lib/admin/client";
import {
  codeErrorMessage,
  groupSecret,
  qrDataUrl,
  type LoginOut,
  type MfaEnrolled,
  type MfaSetup,
  recoveryCodesText,
} from "@/lib/admin/mfa";
import { TextField } from "./ui";

type Stage =
  | { kind: "password" }
  | { kind: "code" }
  | { kind: "enroll"; setup: MfaSetup }
  | { kind: "recovery"; email: string; codes: string[] };

export function LoginForm({ next, expired }: { next: string; expired: boolean }) {
  const [stage, setStage] = useState<Stage>({ kind: "password" });
  const [notice, setNotice] = useState<string | null>(expired ? "La sesión terminó. Vuelva a entrar para continuar." : null);

  // Navegación completa para que todo el panel se renderice ya con la sesión.
  const enter = () => window.location.assign(next);
  const restart = (message: string) => {
    setNotice(message);
    setStage({ kind: "password" });
  };

  return (
    <main id="contenido" tabIndex={-1} className="flex min-h-svh items-center justify-center p-4 outline-none">
      <div className="w-full max-w-sm">
        <Wordmark className="h-20" />
        <h1 className="a-h2 mt-1">Panel de administración</h1>
        {notice && stage.kind === "password" ? (
          <p role="status" className="a-notice mt-4">
            {notice}
          </p>
        ) : null}
        {stage.kind === "password" ? (
          <PasswordStep
            onDone={enter}
            onCode={() => setStage({ kind: "code" })}
            onEnroll={(setup) => setStage({ kind: "enroll", setup })}
          />
        ) : null}
        {stage.kind === "code" ? <CodeStep onDone={enter} onRestart={restart} /> : null}
        {stage.kind === "enroll" ? (
          <EnrollStep
            setup={stage.setup}
            onDone={(result) => setStage({ kind: "recovery", email: result.me.email, codes: result.recovery_codes })}
            onRestart={restart}
          />
        ) : null}
        {stage.kind === "recovery" ? <RecoveryCodes email={stage.email} codes={stage.codes} onDone={enter} /> : null}
      </div>
    </main>
  );
}

function PasswordStep({
  onDone,
  onCode,
  onEnroll,
}: {
  onDone: () => void;
  onCode: () => void;
  onEnroll: (setup: MfaSetup) => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [emailError, setEmailError] = useState<string | null>(null);
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const missingEmail = email.trim() ? null : "Escriba el correo.";
    const missingPassword = password ? null : "Escriba la contraseña.";
    setEmailError(missingEmail);
    setPasswordError(missingPassword);
    setError(null);
    if (missingEmail || missingPassword) return;
    setBusy(true);
    try {
      const result = await api<LoginOut>("/auth/login", { json: { email: email.trim(), password }, noSessionRedirect: true });
      if (result.step === "done") return onDone();
      if (result.step === "mfa") return onCode();
      onEnroll(await api<MfaSetup>("/auth/mfa/setup", { method: "POST", noSessionRedirect: true }));
    } catch (cause) {
      setBusy(false);
      setPassword("");
      if (cause instanceof AdminApiError && cause.status === 429) {
        setError("Demasiados intentos fallidos. El acceso con este correo queda bloqueado 15 minutos.");
      } else if (cause instanceof AdminApiError && (cause.status === 401 || cause.status === 400 || cause.status === 422)) {
        setError("Correo o contraseña incorrectos.");
      } else {
        setError("No fue posible iniciar sesión. Intente de nuevo en unos minutos.");
      }
    }
  };

  return (
    <form onSubmit={submit} noValidate className="mt-6 space-y-4">
      <TextField
        label="Correo"
        type="email"
        autoComplete="username"
        value={email}
        onChange={setEmail}
        error={emailError}
        required
        autoFocus
      />
      <TextField
        label="Contraseña"
        type="password"
        autoComplete="current-password"
        value={password}
        onChange={setPassword}
        error={passwordError}
        required
      />
      {error ? (
        <p role="alert" className="a-alert">
          {error}
        </p>
      ) : null}
      <button type="submit" disabled={busy} className="a-btn a-btn-primary w-full">
        {busy ? "Entrando" : "Entrar"}
      </button>
    </form>
  );
}

/** Campo de código y envío; lo comparten la verificación y la configuración. */
function useCodeForm<T>(path: string, onDone: (result: T) => void, onRestart: (message: string) => void) {
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!code.trim()) {
      setError("Escriba el código.");
      return;
    }
    setError(null);
    setBusy(true);
    try {
      onDone(await api<T>(path, { json: { code: code.trim() }, noSessionRedirect: true }));
    } catch (cause) {
      setBusy(false);
      setCode("");
      const { message, restart } = codeErrorMessage(cause);
      if (restart) onRestart(message);
      else setError(message);
    }
  };
  return { code, setCode, error, busy, submit };
}

function CodeStep({ onDone, onRestart }: { onDone: () => void; onRestart: (message: string) => void }) {
  const [useRecovery, setUseRecovery] = useState(false);
  const form = useCodeForm("/auth/mfa/verify", onDone, onRestart);

  return (
    <form onSubmit={form.submit} noValidate className="mt-6 space-y-4">
      <p>
        {useRecovery
          ? "Escriba uno de sus códigos de respaldo. Cada uno sirve una sola vez."
          : "Abra su app de autenticación y escriba el código de 6 dígitos de Eleven Boutique."}
      </p>
      <TextField
        key={useRecovery ? "recovery" : "totp"}
        label={useRecovery ? "Código de respaldo" : "Código de verificación"}
        inputMode={useRecovery ? "text" : "numeric"}
        autoComplete="one-time-code"
        autoCapitalize="none"
        spellCheck={false}
        maxLength={useRecovery ? 32 : 7}
        value={form.code}
        onChange={form.setCode}
        error={form.error}
        required
        autoFocus
      />
      <button type="submit" disabled={form.busy} className="a-btn a-btn-primary w-full">
        {form.busy ? "Verificando" : "Verificar"}
      </button>
      <button type="button" className="a-btn a-btn-quiet a-btn-small w-full" onClick={() => setUseRecovery(!useRecovery)}>
        {useRecovery ? "Usar el código de la app" : "No tengo el teléfono: usar un código de respaldo"}
      </button>
    </form>
  );
}

function EnrollStep({
  setup,
  onDone,
  onRestart,
}: {
  setup: MfaSetup;
  onDone: (result: MfaEnrolled) => void;
  onRestart: (message: string) => void;
}) {
  const form = useCodeForm("/auth/mfa/enroll", onDone, onRestart);

  return (
    <form onSubmit={form.submit} noValidate className="mt-6 space-y-4">
      <h2 className="a-piece">Active la verificación en dos pasos</h2>
      <p>
        Desde ahora, además de la contraseña, el panel pide un código de una app de autenticación en su teléfono (Google
        Authenticator, Microsoft Authenticator, 1Password u otra).
      </p>
      <ol className="list-decimal space-y-3 pl-5">
        <li>
          En la app, elija agregar una cuenta y escanee este código:
          {/* eslint-disable-next-line @next/next/no-img-element -- SVG generado aquí, no hay nada que optimizar. */}
          <img
            src={qrDataUrl(setup.otpauth_uri)}
            alt="Código QR para agregar Eleven Boutique a la app de autenticación"
            width={224}
            height={224}
            className="mt-2 block bg-white"
          />
          <details className="mt-2">
            <summary className="cursor-pointer underline">¿No puede escanearlo? Escriba la clave</summary>
            <p className="mt-2">
              Elija <strong>introducir una clave de configuración</strong>, tipo «basado en tiempo»:
            </p>
            <code className="a-panel mt-2 block select-all break-all font-mono text-17 tracking-wider">{groupSecret(setup.secret)}</code>
            <a href={setup.otpauth_uri} className="mt-2 inline-block underline">
              ¿Está en el teléfono? Abrir directo en la app
            </a>
          </details>
        </li>
        <li>Escriba abajo el código de 6 dígitos que muestra la app.</li>
      </ol>
      <TextField
        label="Código de verificación"
        inputMode="numeric"
        autoComplete="one-time-code"
        maxLength={7}
        value={form.code}
        onChange={form.setCode}
        error={form.error}
        required
      />
      <button type="submit" disabled={form.busy} className="a-btn a-btn-primary w-full">
        {form.busy ? "Activando" : "Activar y entrar"}
      </button>
    </form>
  );
}

export function RecoveryCodes({ email, codes, onDone }: { email: string; codes: string[]; onDone: () => void }) {
  const [saved, setSaved] = useState(false);
  const download = () => {
    const url = URL.createObjectURL(new Blob([recoveryCodesText(email, codes)], { type: "text/plain;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "eleven-codigos-de-respaldo.txt";
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <section className="mt-6 space-y-4" aria-labelledby="codigos-titulo">
      <h2 id="codigos-titulo" className="a-piece">
        Guarde sus códigos de respaldo
      </h2>
      <p>
        Si pierde el teléfono, cada uno de estos códigos le deja entrar una vez en lugar del código de la app. Guárdelos fuera
        del teléfono (en su gestor de contraseñas o impresos). No se volverán a mostrar.
      </p>
      <ul className="a-panel grid grid-cols-2 gap-x-4 gap-y-1 font-mono">
        {codes.map((code) => (
          <li key={code}>{code}</li>
        ))}
      </ul>
      <button type="button" className="a-btn a-btn-quiet w-full" onClick={download}>
        Descargar como archivo
      </button>
      <label className="flex items-center gap-2">
        <input type="checkbox" checked={saved} onChange={(event) => setSaved(event.target.checked)} />
        Ya los guardé
      </label>
      <button type="button" disabled={!saved} className="a-btn a-btn-primary w-full" onClick={onDone}>
        Entrar al panel
      </button>
    </section>
  );
}
