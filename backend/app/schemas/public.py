"""Public response shapes from docs/api-contract.md. Fields are an explicit allow-list."""

from datetime import datetime
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ErrorBody(Schema):
    code: str
    message: str


class ErrorResponse(Schema):
    error: ErrorBody


class Health(Schema):
    status: Literal["ok"] = "ok"


class Items(Schema, Generic[T]):
    items: list[T]


class Page(Schema, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class Media(Schema):
    url: str
    alt: str
    is_primary: bool
    position: int


class BrandSummary(Schema):
    slug: str
    name: str
    logo_url: str | None
    is_featured: bool
    aliases: list[str]
    product_count: int


class BrandDetail(BrandSummary):
    description: str | None
    editorial_image_url: str | None


class Category(Schema):
    slug: str
    name: str
    parent_slug: str | None
    product_count: int  # Visible products; a parent's count includes its children.
    cover_url: str | None


class BrandFacet(Schema):
    slug: str
    name: str
    product_count: int


class CardBrand(Schema):
    slug: str | None
    name: str | None


class CardCategory(Schema):
    slug: str
    name: str


class ProductCard(Schema):
    slug: str
    name: str
    brand: CardBrand
    category: CardCategory
    primary_image: Media | None
    secondary_image: Media | None
    available: bool  # false = agotada: se muestra, pero al final de cada listado


class VariantAvailability(Schema):
    color: str | None
    size: str | None
    available: bool


class ProductDetail(ProductCard):
    variants: list[VariantAvailability]  # vacío si la pieza no tiene variantes
    gallery: list[Media]
    consult_url: str | None
    seo_title: str | None
    seo_description: str | None
    published_at: datetime | None
    # Datos de la pieza (de Atlas ONE en sus piezas); null si no hay.
    description: str | None
    model: str | None
    material: str | None
    gender: str | None
    department: CardCategory | None  # padre de `category`; null si `category` ya es departamento


class CollectionSummary(Schema):
    slug: str
    title: str
    summary: str | None
    cover_url: str | None
    product_count: int


class CollectionDetail(CollectionSummary):
    products: list[ProductCard]


class LookbookSummary(Schema):
    slug: str
    title: str
    summary: str | None
    cover_url: str | None


class TextBlock(Schema):
    type: Literal["text"] = "text"
    position: int
    heading: str | None
    body: str


class ImageBlock(Schema):
    type: Literal["image"] = "image"
    position: int
    url: str
    alt: str
    layout: Literal["full", "left", "right"]


LookbookBlock = Annotated[TextBlock | ImageBlock, Field(discriminator="type")]


class LookbookDetail(LookbookSummary):
    blocks: list[LookbookBlock]
    products: list[ProductCard]


class SearchResults(Schema):
    brands: list[BrandSummary]
    products: list[ProductCard]


class HeroSlide(Schema):
    image_url: str  # Landscape screens (computer).
    mobile_image_url: str | None  # Portrait screens (phone); null uses image_url.


class Hero(Schema):
    image_url: str | None
    mobile_image_url: str | None
    headline: str | None
    subhead: str | None
    gallery: list[str]  # Extra photos that rotate after image_url, in order.
    slides: list[HeroSlide]  # Every portada photo in order, main first, with its phone version.


class BodyText(Schema):
    body: str | None


class DetailBand(Schema):
    image_url: str | None
    mobile_image_url: str | None
    caption: str | None


class Attention(Schema):
    headline: str
    subhead: str | None
    image_url: str | None
    mobile_image_url: str | None
    whatsapp_url: str | None  # wa.me with the general message; null without a general number
    boutique_whatsapp_url: str | None  # only when the premium line differs from the general one


class PublicSettings(Schema):
    demo_mode: bool
    whatsapp_enabled: bool
    site_name: str
    hero: Hero
    intro: str | None
    boutique: BodyText
    contact: BodyText
    instagram_url: str | None
    detail: DetailBand
    attention: Attention


class EventIn(BaseModel):
    type: Literal["whatsapp_click"]
    product_slug: str


class SelectionIn(BaseModel):
    """Slugs saved in "Mi selección", in the visitor's order. Unknown or hidden ones are skipped."""

    product_slugs: Annotated[
        list[Annotated[str, Field(min_length=1, max_length=200)]],
        Field(min_length=1, max_length=24),
    ]


class SelectionLine(Schema):
    url: str  # wa.me listo, un mensaje con todas las piezas de esa línea
    product_slugs: list[str]
    boutique: bool  # true si va a la línea Boutique de casas premium, distinta de la general


class SelectionConsult(Schema):
    lines: list[SelectionLine]  # vacío si no hay número configurado
    missing_slugs: list[str]  # ya no están publicadas; el sitio las quita de la selección
