"use client";

import { useRouter } from "next/navigation";
import type { CatalogOption } from "@/lib/categories";

/**
 * Filtro de marca visible arriba del listado: un <select> nativo (teclado, lector de pantalla y
 * rueda del teléfono sin trabajo extra). Cada opción es la URL de ese filtro; elegir una navega.
 * La primera opción es «Todas las marcas». Con menos de dos marcas no se muestra.
 */
export function BrandSelect({ options }: { options: CatalogOption[] }) {
  const router = useRouter();
  if (options.length < 3) return null;
  const current = options.find((option) => option.current) ?? options[0];
  if (!current) return null;
  return (
    <label className="relative mt-8 flex max-w-sm items-center gap-3 border border-bronze/40 px-4 transition-colors focus-within:border-ivory hover:border-ivory">
      <span className="label muted shrink-0">Marca</span>
      <select
        value={current.href}
        onChange={(event) => router.push(event.target.value, { scroll: false })}
        className="label min-h-11 w-full cursor-pointer appearance-none bg-transparent pr-6 outline-none"
      >
        {options.map((option) => (
          <option key={option.href} value={option.href}>
            {option.label}
          </option>
        ))}
      </select>
      <svg
        aria-hidden="true"
        viewBox="0 0 10 6"
        className="pointer-events-none absolute right-4 h-1.5 w-2.5"
        fill="none"
        stroke="currentColor"
      >
        <path d="M1 1l4 4 4-4" />
      </svg>
    </label>
  );
}
