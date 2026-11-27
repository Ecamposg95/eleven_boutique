import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { Footer } from "./Footer";

describe("Footer", () => {
  it("lleva el copyright del año y el crédito a Atlas Tech", () => {
    const html = renderToStaticMarkup(<Footer />);
    expect(html).toContain(`© ${new Date().getFullYear()} Eleven Boutique`);
    expect(html).toMatch(/Diseñado por.*<a[^>]*href="https:\/\/atlasone\.com\.mx"[^>]*>Atlas Tech<\/a>/);
  });
});
