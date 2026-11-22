import Link from "next/link";
import type { BrandSummary } from "@/lib/types";
import { brandHref } from "@/lib/url";

/** Cuántas casas caben en la portada; el resto está a un clic en «Ver las N marcas». */
export const BRAND_GRID_MAX = 12;

/** Las casas con más piezas primero; a igual número, en orden alfabético. */
export function pickGridBrands(brands: BrandSummary[], max = BRAND_GRID_MAX): BrandSummary[] {
  return [...brands]
    .sort((a, b) => b.product_count - a.product_count || a.name.localeCompare(b.name, "es"))
    .slice(0, max);
}

/**
 * «Nuestras marcas» en la portada: una cuadrícula de nombres en tipografía (sin logotipos de
 * terceros), separados por filetes, en lugar del párrafo continuo que se leía amontonado.
 */
export function BrandGrid({ brands }: { brands: BrandSummary[] }) {
  return (
    <nav aria-label="Marcas" className="mt-10">
      <ul className="grid grid-cols-2 border-t border-bronze/30 md:grid-cols-3 lg:grid-cols-4">
        {brands.map((brand) => (
          <li key={brand.slug} className="border-b border-bronze/30">
            <Link
              href={brandHref(brand.slug)}
              prefetch={false}
              className="group flex min-h-24 flex-col justify-center gap-1 py-5 pr-4 md:min-h-28"
            >
              <span className="text-22 font-semibold tracking-[-0.035em] transition-colors group-hover:text-accent md:text-30">
                {brand.name}
              </span>
              {brand.product_count > 0 ? (
                <span className="label muted">
                  {brand.product_count} {brand.product_count === 1 ? "pieza" : "piezas"}
                </span>
              ) : null}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
