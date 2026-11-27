import Link from "next/link";
import { InstagramLink } from "./InstagramLink";
import { NAV_ITEMS } from "./nav";
import { Wordmark } from "./Wordmark";

const ATLAS_TECH_URL = "https://atlasone.com.mx";

export function Footer({ instagramUrl }: { instagramUrl?: string | null }) {
  return (
    <footer className="inverse">
      <div className="page grid gap-10 py-14 md:grid-cols-12">
        <div className="md:col-span-6">
          <Link href="/" aria-label="Eleven, inicio" className="inline-flex min-h-11 items-center">
            <Wordmark className="h-20" />
          </Link>
          <p className="muted measure mt-4 text-15">
            Los nombres de las marcas pertenecen a sus respectivos titulares.
          </p>
        </div>
        <nav aria-label="Pie de página" className="md:col-span-6">
          <ul className="label grid grid-cols-2 gap-x-6 gap-y-1 sm:grid-cols-3">
            {NAV_ITEMS.map((item) => (
              <li key={item.href}>
                <Link href={item.href} className="inline-flex min-h-8 items-center hover:underline">
                  {item.label}
                </Link>
              </li>
            ))}
          </ul>
          {instagramUrl ? <InstagramLink href={instagramUrl} className="mt-4" /> : null}
        </nav>
      </div>
      <div className="page flex flex-col gap-1 border-t border-bronze/40 py-6 text-15 sm:flex-row sm:justify-between">
        <p className="muted">© {new Date().getFullYear()} Eleven Boutique. Todos los derechos reservados.</p>
        <p className="muted">
          Diseñado por{" "}
          <a href={ATLAS_TECH_URL} target="_blank" rel="noopener" className="link inline-flex min-h-6 items-center text-ivory">
            Atlas Tech
          </a>
        </p>
      </div>
    </footer>
  );
}
