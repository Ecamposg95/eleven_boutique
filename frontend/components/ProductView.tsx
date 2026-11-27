import Link from "next/link";
import { jsonLd, SITE_URL } from "@/lib/seo";
import type { Media, ProductDetail } from "@/lib/types";
import { brandHref, departmentHref, productHref } from "@/lib/url";
import { ConsultButton } from "./ConsultButton";
import { colorsOf, sizesOf } from "@/lib/sizes";
import { ProductGallery } from "./ProductGallery";
import { SaveButton } from "./SaveButton";
import { SoldOutLabel } from "./SoldOutLabel";

function orderedGallery(product: ProductDetail): Media[] {
  const images = product.gallery.length
    ? product.gallery
    : ([product.primary_image, product.secondary_image].filter(Boolean) as Media[]);
  return [...images].sort((a, b) => Number(b.is_primary) - Number(a.is_primary) || a.position - b.position);
}

/** Datos estructurados sin `offers`: este sitio no publica precios. */
function productSchema(product: ProductDetail, images: Media[]) {
  const absolute = (url: string) => (url.startsWith("/") ? `${SITE_URL}${url}` : url);
  return {
    "@context": "https://schema.org",
    "@type": "Product",
    name: product.name,
    url: `${SITE_URL}${productHref(product)}`,
    category: product.category.name,
    image: images.map((image) => absolute(image.url)),
    ...(product.seo_description || product.description
      ? { description: product.seo_description ?? product.description }
      : {}),
    ...(product.material ? { material: product.material } : {}),
    ...(product.brand.name ? { brand: { "@type": "Brand", name: product.brand.name } } : {}),
  };
}

/** Tallas o colores; los agotados van tachados y se anuncian a lectores de pantalla. */
function Options({ title, items }: { title: string; items: { label: string; available: boolean }[] }) {
  if (!items.length) return null;
  return (
    <div className="mt-6">
      <p className="label muted">{title}</p>
      <ul className="mt-2 flex flex-wrap gap-2">
        {items.map(({ label, available }) => (
          <li
            key={label}
            className={`min-w-11 border border-bronze px-3 py-2 text-center text-15 ${
              available ? "" : "muted line-through"
            }`}
          >
            {label}
            {available ? null : <span className="sr-only">, agotada</span>}
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Modelo, material, género y departamento; solo las filas con dato. */
function Details({ product }: { product: ProductDetail }) {
  const department = product.department ?? product.category;
  const sub = product.department ? product.category : null;
  const rows: { term: string; value: React.ReactNode }[] = [
    ...(product.model ? [{ term: "Modelo", value: product.model }] : []),
    ...(product.material ? [{ term: "Material", value: product.material }] : []),
    ...(product.gender ? [{ term: "Género", value: product.gender }] : []),
    {
      term: "Departamento",
      value: (
        <Link href={departmentHref(department.slug, sub?.slug)} className="link inline-flex min-h-6 items-center">
          {sub ? `${department.name} · ${sub.name}` : department.name}
        </Link>
      ),
    },
  ];
  return (
    <dl className="mt-10 border-t border-bronze/30 text-15">
      {rows.map(({ term, value }) => (
        <div key={term} className="flex gap-4 border-b border-bronze/30 py-2">
          <dt className="label muted w-28 shrink-0 self-center">{term}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function ProductView({ product, demoMode }: { product: ProductDetail; demoMode: boolean }) {
  const images = orderedGallery(product);
  const sizes = sizesOf(product.variants);
  const colors = colorsOf(product.variants);
  return (
    <article className="page grid gap-8 pb-24 pt-8 lg:grid-cols-12 lg:gap-x-6 lg:pt-12">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: jsonLd(productSchema(product, images)) }}
      />
      <div className="self-start lg:sticky lg:top-[calc(var(--chrome-h)+3rem)] lg:col-span-4 lg:col-start-9 lg:row-start-1">
        {product.brand.name && product.brand.slug ? (
          <p className="label">
            <Link href={brandHref(product.brand.slug)} className="cta">
              {product.brand.name}
            </Link>
          </p>
        ) : null}
        <h1 className="display mt-2 break-words text-68 hyphens-auto lg:text-44 2xl:text-68">{product.name}</h1>
        {product.available ? null : <SoldOutLabel className="mt-4 text-17" />}
        <Options title="Tallas" items={sizes.map(({ size, available }) => ({ label: size, available }))} />
        <Options title="Colores" items={colors.map(({ color, available }) => ({ label: color, available }))} />
        <div className="mt-8">
          {product.consult_url ? (
            <>
              {/* En teléfono la consulta vive en la barra fija de abajo. */}
              <ConsultButton href={product.consult_url} productSlug={product.slug} className="max-lg:hidden" />
              <SaveButton
                piece={{
                  slug: product.slug,
                  name: product.name,
                  brand: product.brand.name,
                  href: productHref(product),
                  image: images[0] ? { url: images[0].url, alt: images[0].alt } : null,
                }}
              />
            </>
          ) : demoMode ? (
            <p className="muted text-15">Consulta desactivada: falta configurar WHATSAPP_NUMBER.</p>
          ) : null}
        </div>
        {product.description ? (
          <div className="mt-10">
            <p className="label muted">Descripción</p>
            <p className="measure mt-2 whitespace-pre-line text-15">{product.description}</p>
          </div>
        ) : null}
        <Details product={product} />
      </div>
      <div className="lg:col-span-7 lg:row-start-1">
        <ProductGallery images={images} productName={product.name} />
      </div>
      {product.consult_url ? (
        // Pegada al borde inferior mientras se recorre la ficha; al terminar la pieza se queda en su lugar.
        <div className="sticky bottom-0 z-20 -mx-(--gutter) border-t border-bronze/30 bg-ink/95 px-(--gutter) pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] backdrop-blur lg:hidden">
          <ConsultButton href={product.consult_url} productSlug={product.slug} />
        </div>
      ) : null}
    </article>
  );
}
