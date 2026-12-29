/* Master 30-SKU catalog, vendor registry, and client-side data generator. */
window.RFxData = (function () {
  "use strict";

  const FX_USD_INR = 84.0;

  const MASTER_SKUS = [
    { code: "PKG-001", name: "3-Ply Corrugated Box (10x8x6 in)", uom: "Piece", base_rate: 18.50, category: "Cartons", annual_volume: 450 },
    { code: "PKG-002", name: "5-Ply Heavy Duty Master Box (18x14x12 in)", uom: "Piece", base_rate: 45.00, category: "Cartons", annual_volume: 300 },
    { code: "PKG-003", name: "7-Ply Industrial Shipping Box (24x20x18 in)", uom: "Piece", base_rate: 92.00, category: "Cartons", annual_volume: 120 },
    { code: "PKG-004", name: "Kraft Paper Tape (48mm x 50m)", uom: "Metre", base_rate: 1.30, category: "Tapes", annual_volume: 500 },
    { code: "PKG-005", name: "BOPP Clear Packing Tape 48M (48mm x 100m)", uom: "Roll", base_rate: 38.00, category: "Tapes", annual_volume: 350 },
    { code: "PKG-006", name: "Cross-Weave Filament Tape (24mm x 50m)", uom: "Metre", base_rate: 2.40, category: "Tapes", annual_volume: 400 },
    { code: "PKG-007", name: "LLDPE Hand Stretch Wrap Film (23Mic x 500mm)", uom: "Kg", base_rate: 160.00, category: "Films", annual_volume: 250 },
    { code: "PKG-008", name: "Machine Grade Stretch Film (500mm x 1500m)", uom: "Roll", base_rate: 1450.00, category: "Films", annual_volume: 75 },
    { code: "PKG-009", name: "Air Bubble Wrap Roll (1m x 100m, 10mm bubble)", uom: "Metre", base_rate: 6.80, category: "Cushioning", annual_volume: 500 },
    { code: "PKG-010", name: "Anti-Static Bubble Roll Pink (1m x 50m)", uom: "Metre", base_rate: 17.00, category: "Cushioning", annual_volume: 300 },
    { code: "PKG-011", name: "EPE Foam Sheet Roll 2mm (1m x 100m)", uom: "Metre", base_rate: 5.40, category: "Cushioning", annual_volume: 450 },
    { code: "PKG-012", name: "Kraft Honeycomb Paper Wrap (500mm x 250m)", uom: "Roll", base_rate: 1100.00, category: "Cushioning", annual_volume: 80 },
    { code: "PKG-013", name: "Standard Euro Wooden Pallet (1200x800mm HT)", uom: "Piece", base_rate: 850.00, category: "Pallets", annual_volume: 150 },
    { code: "PKG-014", name: "HDPE Plastic Heavy Duty Pallet (1200x1000mm)", uom: "Piece", base_rate: 2400.00, category: "Pallets", annual_volume: 60 },
    { code: "PKG-015", name: "PET Strapping Roll 15mm x 0.8mm x 1000m", uom: "Metre", base_rate: 1.85, category: "Strapping", annual_volume: 500 },
    { code: "PKG-016", name: "PP Strapping Roll 12mm x 2000m (Yellow)", uom: "Roll", base_rate: 950.00, category: "Strapping", annual_volume: 100 },
    { code: "PKG-017", name: "Heavy Duty Steel Strapping 19mm x 25kg", uom: "Kg", base_rate: 124.00, category: "Strapping", annual_volume: 350 },
    { code: "PKG-018", name: "Corrugated Edge Protectors (50x50x3x1000mm)", uom: "Piece", base_rate: 14.00, category: "Protectors", annual_volume: 450 },
    { code: "PKG-019", name: "Heavy Duty Plastic Corner Guards (Pack 100)", uom: "Pack", base_rate: 220.00, category: "Protectors", annual_volume: 120 },
    { code: "PKG-020", name: "Silica Gel Desiccant Pouches 5g (Pack 500)", uom: "Pack", base_rate: 340.00, category: "Desiccants", annual_volume: 150 },
    { code: "PKG-021", name: "Clay Desiccant Bags 100g (Pack 50)", uom: "Pack", base_rate: 420.00, category: "Desiccants", annual_volume: 90 },
    { code: "PKG-022", name: "Direct Thermal Shipping Labels 4x6 in (Roll 1000)", uom: "Roll", base_rate: 280.00, category: "Labels", annual_volume: 400 },
    { code: "PKG-023", name: "Thermal Transfer Gloss Poly Labels 50x25mm", uom: "Roll", base_rate: 360.00, category: "Labels", annual_volume: 200 },
    { code: "PKG-024", name: "Wax-Resin Thermal Ribbon 110mm x 300m", uom: "Piece", base_rate: 310.00, category: "Labels", annual_volume: 180 },
    { code: "PKG-025", name: "Tamper-Evident Security Void Tape 50mm", uom: "Metre", base_rate: 4.80, category: "Security", annual_volume: 300 },
    { code: "PKG-026", name: "Numbered Plastic Security Pull Seals (Pack 100)", uom: "Pack", base_rate: 180.00, category: "Security", annual_volume: 250 },
    { code: "PKG-027", name: "Biodegradable Air Pillows 200x100mm (Roll 500m)", uom: "Roll", base_rate: 1650.00, category: "Cushioning", annual_volume: 70 },
    { code: "PKG-028", name: "Padded Kraft Bubble Mailer #4 (Pack 100)", uom: "Pack", base_rate: 680.00, category: "Mailers", annual_volume: 140 },
    { code: "PKG-029", name: "Poly Courier Flyer Bags 12x16 with Pod (Pack 100)", uom: "Pack", base_rate: 310.00, category: "Mailers", annual_volume: 320 },
    { code: "PKG-030", name: "Industrial Heavy Duty Cable Ties 300mm (Pack 100)", uom: "Pack", base_rate: 145.00, category: "Strapping", annual_volume: 220 }
  ];

  const VENDORS = {
    v1: { name: "Alpha Pack Solutions Pvt Ltd", short: "Alpha", format: "Excel .xlsx" },
    v2: { name: "Beta Box & Container Ltd", short: "Beta", format: "Vector PDF" },
    v3: { name: "Gamma Packaging Works", short: "Gamma", format: "Word .docx" },
    v4: { name: "Delta Print & Pack", short: "Delta", format: "2-Part Photos" },
    v5: { name: "Epsilon Global Packaging Pte", short: "Epsilon", format: "USD Email" }
  };

  const ARTIFACTS = [
    { title: "Master RFI Baseline", file: "rfi_baseline_specification.xlsx", tag: "XLSX", chip: "chip-teal", desc: "30 SKUs, 50–500 qty, master UOMs" },
    { title: "Vendor 1: Alpha Pack", file: "vendor1_alpha_pack_custom_excel.xlsx", tag: "XLSX", chip: "chip-teal", desc: "Altered headers, 18% GST note, MOQ variance" },
    { title: "Vendor 2: Beta Box", file: "vendor2_beta_box_clean_table.pdf", tag: "PDF", chip: "chip-coral", desc: "Vector table + 5% volume discount footnote" },
    { title: "Vendor 3: Gamma Pack", file: "vendor3_gamma_packaging_prose.docx", tag: "DOCX", chip: "chip-lavender", desc: "Prose SLA, 100% warranty, 3% freight, extra item" },
    { title: "Vendor 4: Delta Print", file: "vendor4_delta_angled_ratecard.png", tag: "PNG x2", chip: "chip-rose", desc: "2-part angled smartphone rate cards" },
    { title: "Vendor 5: Epsilon Global", file: "vendor5_epsilon_global_raw_email.txt", tag: "EMAIL", chip: "chip-orange", desc: "USD quotes, $350 freight, 3 OOS lines" }
  ];

  const OOS_INDICES = new Set([6, 13, 26]);

  function generateNormalizedData() {
    return MASTER_SKUS.map((sku, idx) => {
      const v1 = Math.round(sku.base_rate * (0.92 + Math.random() * 0.18) * 100) / 100;
      const v2 = Math.round(sku.base_rate * (0.88 + Math.random() * 0.16) * 100) / 100;
      const v3 = Math.round(sku.base_rate * (0.94 + Math.random() * 0.17) * 100) / 100;
      const v4 = Math.round(sku.base_rate * (0.90 + Math.random() * 0.19) * 100) / 100;

      let v5 = null;
      let v5_usd = null;
      if (!OOS_INDICES.has(idx)) {
        v5_usd = Math.round(((sku.base_rate / FX_USD_INR) * (0.91 + Math.random() * 0.18)) * 100) / 100;
        v5 = Math.round(v5_usd * FX_USD_INR * 100) / 100;
      }

      const candidates = [
        { v: "v1", rate: v1 },
        { v: "v2", rate: v2 },
        { v: "v3", rate: v3 },
        { v: "v4", rate: v4 }
      ];
      if (v5 !== null) candidates.push({ v: "v5", rate: v5 });
      candidates.sort((a, b) => a.rate - b.rate);
      const l1 = candidates[0];

      return {
        sku: sku.code,
        name: sku.name,
        category: sku.category,
        uom: sku.uom,
        vol: sku.annual_volume,
        baseline: sku.base_rate,
        v1,
        v2,
        v3,
        v4,
        v5,
        v5_usd,
        l1_vendor: l1.v,
        l1_rate: l1.rate
      };
    });
  }

  return {
    FX_USD_INR,
    MASTER_SKUS,
    VENDORS,
    ARTIFACTS,
    generateNormalizedData
  };
})();
