"use client";

import Link from "next/link";
import { useSyncExternalStore } from "react";
import { getSelection, getServerSelection, subscribeSelection } from "@/lib/selection";

function BagIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 14 16" className="h-4 w-3.5" fill="none" stroke="currentColor" strokeWidth="1.1">
      <path d="M1.5 4.5h11l-.8 10.5H2.3L1.5 4.5Z" />
      <path d="M4.5 6.5V3.5a2.5 2.5 0 0 1 5 0v3" />
    </svg>
  );
}

/**
 * Acceso a «Mi selección». En el encabezado (`icon`) siempre está a la vista, con una bolsa y el
 * número de piezas guardadas en bronce; en el menú lateral solo aparece cuando hay piezas.
 */
export function SelectionLink({
  onNavigate,
  className,
  asListItem,
  icon,
}: {
  onNavigate?: () => void;
  className: string;
  asListItem?: boolean;
  icon?: boolean;
}) {
  const count = useSyncExternalStore(subscribeSelection, getSelection, getServerSelection).length;
  if (icon) {
    return (
      <Link
        href="/seleccion"
        onClick={onNavigate}
        className={`${className} gap-1.5`}
        aria-label={count > 0 ? `Mi selección, ${count} piezas` : "Mi selección"}
      >
        <BagIcon />
        {count > 0 ? (
          <span aria-hidden="true" className="text-accent">
            {count}
          </span>
        ) : null}
      </Link>
    );
  }
  if (count === 0) return null;
  const link = (
    <Link href="/seleccion" onClick={onNavigate} className={className} aria-label={`Mi selección, ${count} piezas`}>
      <span aria-hidden="true">
        <span className="hidden sm:inline">Selección </span>({count})
      </span>
    </Link>
  );
  return asListItem ? <li>{link}</li> : link;
}
