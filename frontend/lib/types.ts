// Espejo exacto de docs/api-contract.md.

export type Media = {
  url: string;
  alt: string;
  is_primary: boolean;
  position: number;
};

export type BrandSummary = {
  slug: string;
  name: string;
  logo_url: string | null;
  is_featured: boolean;
  aliases: string[];
  product_count: number;
};
export type BrandDetail = BrandSummary & {
  description: string | null;
  editorial_image_url: string | null;
};

/** `product_count`: piezas visibles; la principal suma las de sus hijas. */
export type Category = {
  slug: string;
  name: string;
  parent_slug: string | null;
  product_count: number;
  cover_url?: string | null; // solo departamentos
};

export type ProductCard = {
  slug: string;
  name: string;
  brand: { slug: string | null; name: string | null }; // null si es "Sin marca"
  category: { slug: string; name: string };
  primary_image: Media | null;
  secondary_image: Media | null;
  available: boolean; // false = agotada (se muestra con etiqueta)
};
export type ProductVariant = { color: string | null; size: string | null; available: boolean };
export type ProductDetail = ProductCard & {
  variants: ProductVariant[]; // vacío sin variantes; el backend ordena alfabéticamente
  gallery: Media[];
  consult_url: string | null; // wa.me listo; null si no hay número configurado
  seo_title: string | null;
  seo_description: string | null;
  published_at: string | null;
  description: string | null; // texto plano; puede traer saltos de línea
  model: string | null;
  material: string | null;
  gender: string | null;
  department: { slug: string; name: string } | null; // padre de `category`; null si ya es departamento
};

export type CollectionSummary = {
  slug: string;
  title: string;
  summary: string | null;
  cover_url: string | null;
  product_count: number;
};
export type CollectionDetail = CollectionSummary & { products: ProductCard[] };

export type LookbookSummary = {
  slug: string;
  title: string;
  summary: string | null;
  cover_url: string | null;
};
export type LookbookBlock =
  | { type: "text"; position: number; heading: string | null; body: string }
  | {
      type: "image";
      position: number;
      url: string;
      alt: string;
      layout: "full" | "left" | "right";
    };
export type LookbookDetail = LookbookSummary & {
  blocks: LookbookBlock[];
  products: ProductCard[];
};

/** Foto de portada: `image_url` para pantallas horizontales, `mobile_image_url` para verticales. */
export type HeroSlideData = { image_url: string; mobile_image_url: string | null };

/** Franja de detalle de portada: foto a todo lo ancho con pie opcional. */
export type DetailSettings = {
  image_url: string | null;
  mobile_image_url: string | null;
  caption: string | null;
};

/** Bloque de atención: titular, foto de fondo y enlaces de WhatsApp ya armados por la API. */
export type AttentionSettings = {
  headline: string;
  subhead: string | null;
  image_url: string | null;
  mobile_image_url: string | null;
  whatsapp_url: string | null; // wa.me con mensaje de atención general; null sin número
  boutique_whatsapp_url: string | null; // Línea Boutique (casas premium)
};

export type PublicSettings = {
  demo_mode: boolean;
  whatsapp_enabled: boolean; // nunca se expone el número por separado
  site_name: string;
  hero: {
    image_url: string | null;
    mobile_image_url?: string | null; // Dirección de arte para teléfono; si falta, se recorta image_url.
    headline: string | null;
    subhead: string | null;
    gallery?: string[]; // Fotos extra que se turnan después de image_url. Opcional: APIs anteriores no lo envían.
    slides?: HeroSlideData[]; // Todas las fotos en orden, con su versión de teléfono. Opcional por lo mismo.
  };
  intro: string | null;
  boutique: { body: string | null };
  contact: { body: string | null };
  instagram_url?: string | null; // Opcionales: una API anterior no los envía.
  detail?: DetailSettings;
  attention?: AttentionSettings;
};

export type Paginated<T> = {
  items: T[];
  total: number;
  page: number;
  page_size: number;
};
export type ItemList<T> = { items: T[] };
export type SearchResults = { brands: BrandSummary[]; products: ProductCard[] };
export type ApiErrorBody = { error: { code: string; message: string } };
export type ConsultEvent = { type: "whatsapp_click"; product_slug: string };

export type ProductSort = "recent" | "name" | "display";

/** POST /selection/consult: un mensaje de WhatsApp por línea («Mi selección»). */
export type SelectionLine = { url: string; product_slugs: string[]; boutique: boolean };
export type SelectionConsult = { lines: SelectionLine[]; missing_slugs: string[] };
