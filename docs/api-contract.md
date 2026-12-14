# Contrato de API pública — primer corte local

Base: `http://localhost:8000/api/v1`. El frontend accede por rewrite de Next (`/api/v1/*`) en cliente y por `API_URL` en servidor.

## Reglas

- Solo registros publicados. Excepción: con `DEMO_MODE=true`, también marcas `kind=brand` no publicadas y registros `is_demo=true`. Con `DEMO_MODE=false` los datos demo nunca salen.
- Jamás hay campos de precio, costo, descuento, notas internas, proveedor ni inventario.
- `kind=classification` ("Sin marca") nunca aparece como marca pública.
- Error uniforme: `{"error": {"code": "not_found", "message": "..."}}`.
- Paginado: `{"items": [...], "total": 0, "page": 1, "page_size": 24}`. Parámetros `page` (máx. 500), `page_size` (máx. 60).
- Límites por IP (`app/api/ratelimit.py`): 300 solicitudes/min a la API; `POST /admin/auth/login` 10/min y 30/hora; `POST /events` y `POST /selection/consult` 30/min. Al pasarse: `429` con `{"error": {"code": "too_many_requests", ...}}` y `Retry-After`. El tráfico interno (render del sitio, healthcheck) no cuenta para el límite general. `RATE_LIMITS_ENABLED=false` los apaga.
- `/docs`, `/redoc` y `/openapi.json` solo existen con `APP_ENV=development`.

## Formas

```ts
type Media = { url: string; alt: string; is_primary: boolean; position: number };

type BrandSummary = {
  slug: string; name: string; logo_url: string | null;
  is_featured: boolean; aliases: string[]; product_count: number;
};
type BrandDetail = BrandSummary & { description: string | null; editorial_image_url: string | null };

type Category = { slug: string; name: string; parent_slug: string | null; product_count: number; cover_url: string | null }; // piezas visibles; la principal suma las de sus hijas

type ProductCard = {
  slug: string; name: string;
  brand: { slug: string | null; name: string | null };   // null si es "Sin marca"
  category: { slug: string; name: string };
  primary_image: Media | null; secondary_image: Media | null;
  available: boolean;           // false = agotada: se muestra, al final de su grupo (con foto / sin foto)
};
type ProductDetail = ProductCard & {
  variants: { color: string | null; size: string | null; available: boolean }[]; // por talla y color; [] si no tiene variantes
  gallery: Media[];
  consult_url: string | null;   // wa.me listo; null si no hay número configurado
  seo_title: string | null; seo_description: string | null; published_at: string | null;
  description: string | null;   // descripción de la pieza (en las de Atlas ONE, la de Atlas); se publica tal cual
  model: string | null; material: string | null; gender: string | null;   // null si vienen vacíos
  department: { slug: string; name: string } | null;   // padre de `category`; null si `category` ya es departamento
};

type CollectionSummary = { slug: string; title: string; summary: string | null; cover_url: string | null; product_count: number };
type CollectionDetail = CollectionSummary & { products: ProductCard[] };

type LookbookSummary = { slug: string; title: string; summary: string | null; cover_url: string | null };
type LookbookBlock =
  | { type: "text"; position: number; heading: string | null; body: string }
  | { type: "image"; position: number; url: string; alt: string; layout: "full" | "left" | "right" };
type LookbookDetail = LookbookSummary & { blocks: LookbookBlock[]; products: ProductCard[] };

type PublicSettings = {
  demo_mode: boolean;
  whatsapp_enabled: boolean;      // nunca se expone el número por separado
  site_name: string;
  hero: { image_url: string | null; mobile_image_url: string | null; headline: string | null; subhead: string | null; gallery: string[]; slides: { image_url: string; mobile_image_url: string | null }[] };
  intro: string | null;
  boutique: { body: string | null };
  contact: { body: string | null };
  instagram_url: string | null;
  detail: { image_url: string | null; mobile_image_url: string | null; caption: string | null };
  attention: {
    headline: string;                       // por defecto «Atención personalizada.»
    subhead: string | null;
    image_url: string | null; mobile_image_url: string | null;
    whatsapp_url: string | null;            // wa.me con el mensaje general; null sin número general
    boutique_whatsapp_url: string | null;   // solo si la línea premium existe y difiere de la general
  };
};
type BrandFacet = { slug: string; name: string; product_count: number };
```

## Endpoints

| Método | Ruta | Respuesta | Notas |
|---|---|---|---|
| GET | `/health` | `{status:"ok"}` | |
| GET | `/brands` | `{items: BrandSummary[]}` | Sin paginar, orden alfabético por `name`. `?featured=true`, `?q=` (nombre y alias) |
| GET | `/brands/{slug}` | `BrandDetail` | También resuelve slugs de alias (`bape` → la marca) |
| GET | `/categories` | `{items: Category[]}` | |
| GET | `/brand-facets` | `{items: BrandFacet[]}` | `?category=` (slug; incluye sus hijas). Solo marcas visibles con piezas visibles, orden por `name`; sin «Sin marca» |
| GET | `/products` | paginado `ProductCard` | `?brand=`, `?category=`, `?featured=true`, `?sort=recent\|name\|display` (default `display`) |
| GET | `/products/{slug}` | `ProductDetail` | |
| GET | `/novedades` | paginado `ProductCard` | Por `commercial_added_at` desc; excluye productos sin esa fecha |
| GET | `/collections` | `{items: CollectionSummary[]}` | |
| GET | `/collections/{slug}` | `CollectionDetail` | `products`: con foto primero, luego el orden de la colección |
| GET | `/lookbooks` | `{items: LookbookSummary[]}` | |
| GET | `/lookbooks/{slug}` | `LookbookDetail` | `products`: con foto primero, luego el orden del lookbook |
| GET | `/search` | `{brands: BrandSummary[], products: ProductCard[]}` | `?q=`; sin distinguir mayúsculas ni acentos. Marca, alias, producto, categoría |
| GET | `/site-settings/public` | `PublicSettings` | |
| POST | `/selection/consult` | `{lines: [{url, product_slugs, boutique}], missing_slugs}` | `{product_slugs}` (1 a 24, en el orden del visitante). Ver «Mi selección» abajo |
| POST | `/events` | `204` | `{type:"whatsapp_click", product_slug}`. Lista blanca de tipos. No guarda IP, teléfono ni user-agent |

## WhatsApp

`consult_url = https://wa.me/{digits}?text={urlencoded}` con esta plantilla exacta:

> Hola, me interesa conocer más sobre esta pieza de Eleven Boutique: {marca} — {nombre}. Referencia: {sku}. Enlace: {url}. ¿Podrían brindarme atención personalizada?

- `{url}` = `PUBLIC_SITE_URL` + `/tienda/marcas/{brand}/{slug}`.
- Número: `site_settings.whatsapp_number`, sembrado desde `WHATSAPP_NUMBER` si existe. Se normaliza a dígitos con validación E.164 (8 a 15 dígitos); si es inválido o falta, `consult_url = null`.
- Línea Boutique: las piezas de marcas con `is_premium` usan `site_settings.whatsapp_premium_number` (sembrado desde `WHATSAPP_PREMIUM_NUMBER`); si falta o es inválido, usan el número general. `whatsapp_enabled` es `true` si hay al menos una línea válida.
- Pieza agotada (`available=false`): la plantilla es «Hola, ¿tienen disponible esta pieza de Eleven Boutique: {marca} — {nombre}? Referencia: {sku}. Enlace: {url}.». La selección múltiple no cambia.
- Producto sin marca: la frase usa solo `{nombre}`, sin "{marca} — ". Su URL es `/tienda/piezas/{slug}`.

## Mi selección

`POST /selection/consult` arma un mensaje de WhatsApp con varias piezas guardadas en el navegador (sin carrito ni cuenta). Las piezas se agrupan por línea: las de casas premium van a la línea Boutique (`boutique: true`) solo si es distinta de la general. Con una sola pieza en una línea se usa la plantilla de producto; con varias:

> Hola, me interesa conocer más sobre estas piezas de Eleven Boutique:
>
> 1. {marca} — {nombre}. Referencia: {sku}. Enlace: {url}
> 2. …
>
> ¿Podrían brindarme atención personalizada?

- Slugs repetidos se ignoran; los inexistentes u ocultos vuelven en `missing_slugs` y el sitio los retira de la selección.
- Sin número válido, `lines = []`. El número nunca se expone por separado.

## Imágenes demo

El seed demo crea 12 productos (`DEMO-001`…`DEMO-012`, slug `pieza-demostracion-01`…`12`), cada uno con `/demo/pieza-NN-a.jpg` y `/demo/pieza-NN-b.jpg`. Los archivos viven en `frontend/public/demo/`, con licencia CC0 y créditos en `docs/demo-image-credits.md`. Además, `/demo/editorial-1.jpg` a `/demo/editorial-3.jpg` sirven para portada, colecciones y lookbook.


Piezas con `hidden_on_web` (marcadas en el admin web) no aparecen en ningún listado, búsqueda, colección ni detalle (404). Ninguna respuesta pública trae `external_inventory_id` ni `atlas_missing`.
