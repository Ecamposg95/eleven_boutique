import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { BrandSummary } from "@/lib/types";
import { BRAND_GRID_MAX, BrandGrid, pickGridBrands } from "./BrandGrid";

const brand = (name: string, product_count = 0): BrandSummary => ({
  slug: name.toLowerCase().replace(/\s+/g, "-"),
  name,
  logo_url: null,
  is_featured: false,
  aliases: [],
  product_count,
});

describe("pickGridBrands", () => {
  it("pone primero las casas con más piezas y desempata en orden alfabético", () => {
    const picked = pickGridBrands([brand("Prada"), brand("Zegna", 3), brand("Amiri"), brand("Dior", 3)]);
    expect(picked.map((b) => b.name)).toEqual(["Dior", "Zegna", "Amiri", "Prada"]);
  });

  it("muestra como máximo doce", () => {
    const many = Array.from({ length: 30 }, (_, i) => brand(`Casa ${String(i).padStart(2, "0")}`));
    expect(pickGridBrands(many)).toHaveLength(BRAND_GRID_MAX);
  });
});

describe("BrandGrid", () => {
  it("enlaza cada casa y solo cuenta piezas cuando hay", () => {
    const html = renderToStaticMarkup(<BrandGrid brands={[brand("Dior", 1), brand("Amiri")]} />);
    expect(html).toContain('href="/tienda/marcas/dior"');
    expect(html).toContain("1 pieza");
    expect(html).not.toContain("0 piezas");
  });
});
