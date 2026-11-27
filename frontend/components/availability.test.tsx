import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { ProductCard as Card, ProductDetail } from "@/lib/types";
import { ProductCard } from "./ProductCard";
import { ProductView } from "./ProductView";

const card = (available: boolean): Card => ({
  slug: "x", name: "Pieza", brand: { slug: "b", name: "Marca" },
  category: { slug: "c", name: "Cat" }, primary_image: null, secondary_image: null, available,
});
const detail = (available: boolean, variants: ProductDetail["variants"]): ProductDetail => ({
  ...card(available), gallery: [], consult_url: "https://wa.me/1", seo_title: null,
  seo_description: null, published_at: null, variants,
  description: null, model: null, material: null, gender: null, department: null,
});
const LABEL = "Agotada · consulta disponibilidad";

describe("ProductCard", () => {
  it("agotada muestra la etiqueta", () => {
    expect(renderToStaticMarkup(<ProductCard product={card(false)} sizes="10vw" />)).toContain(LABEL);
  });
  it("disponible no la muestra", () => {
    expect(renderToStaticMarkup(<ProductCard product={card(true)} sizes="10vw" />)).not.toContain("Agotada");
  });
});

describe("ProductView", () => {
  const variants = [
    { color: "Negro", size: "M", available: true },
    { color: "Negro", size: "Ch", available: false },
    { color: "Negro", size: "XL", available: true },
  ];
  it("lista tallas ordenadas y tacha las agotadas con aria-label", () => {
    const html = renderToStaticMarkup(<ProductView product={detail(true, variants)} demoMode={false} />);
    expect(html.indexOf(">Ch<")).toBeLessThan(html.indexOf(">M<"));
    expect(html.indexOf(">M<")).toBeLessThan(html.indexOf(">XL<"));
    const li = (size: string) => html.match(new RegExp(`<li[^>]*>${size}(?:<span[^>]*>[^<]*</span>)?</li>`))![0];
    expect(li("Ch")).toContain("line-through");
    expect(li("Ch")).toContain('<span class="sr-only">, agotada</span>');
    expect(li("M")).not.toContain("line-through");
    expect(li("M")).not.toContain("agotada");
    expect(html).not.toContain(LABEL);
  });
  it("pieza agotada muestra la etiqueta en la ficha", () => {
    expect(renderToStaticMarkup(<ProductView product={detail(false, [])} demoMode={false} />)).toContain(LABEL);
  });
  it("sin variantes no hay lista de tallas", () => {
    expect(renderToStaticMarkup(<ProductView product={detail(true, [])} demoMode={false} />)).not.toContain("Tallas");
  });
  it("lista colores y tacha el agotado en todas sus tallas", () => {
    const html = renderToStaticMarkup(
      <ProductView
        product={detail(true, [
          { color: "Negro", size: "M", available: false },
          { color: "Blanco", size: "M", available: false },
          { color: "Blanco", size: "G", available: true },
        ])}
        demoMode={false}
      />,
    );
    expect(html).toContain("Colores");
    expect(html.indexOf(">Blanco<")).toBeLessThan(html.indexOf(">Negro<"));
    expect(html).toMatch(/line-through[^>]*>Negro<span class="sr-only">, agotada<\/span>/);
  });
  it("muestra descripción y detalles con liga al departamento y subcategoría", () => {
    const html = renderToStaticMarkup(
      <ProductView
        product={{
          ...detail(true, []),
          description: "Sudadera de felpa.\nCorte amplio.",
          model: "SD-01",
          material: "Algodón",
          gender: "Unisex",
          category: { slug: "sudaderas", name: "Sudaderas" },
          department: { slug: "ropa", name: "Ropa" },
        }}
        demoMode={false}
      />,
    );
    expect(html).toContain("Sudadera de felpa.\nCorte amplio.");
    for (const text of ["Modelo", "SD-01", "Material", "Algodón", "Género", "Unisex"]) expect(html).toContain(text);
    expect(html).toContain('href="/tienda/ropa/sudaderas"');
    expect(html).toContain("Ropa · Sudaderas");
  });
  it("consulta por WhatsApp en la columna (escritorio) y en la barra fija (teléfono)", () => {
    const html = renderToStaticMarkup(<ProductView product={detail(true, [])} demoMode={false} />);
    expect(html.match(/Consultar por WhatsApp/g)).toHaveLength(2);
    expect(html).toContain("max-lg:hidden");
    expect(html).toMatch(/sticky bottom-0[^"]*lg:hidden/);
  });
  it("sin número de WhatsApp no hay barra fija", () => {
    const html = renderToStaticMarkup(
      <ProductView product={{ ...detail(true, []), consult_url: null }} demoMode={false} />,
    );
    expect(html).not.toContain("Consultar por WhatsApp");
    expect(html).not.toContain("sticky bottom-0");
  });
  it("sin datos solo muestra el departamento", () => {
    const html = renderToStaticMarkup(<ProductView product={detail(true, [])} demoMode={false} />);
    expect(html).not.toContain("Descripción");
    expect(html).not.toContain("Modelo");
    expect(html).not.toContain("Colores");
    expect(html).toContain('href="/tienda/c"');
  });
});
