import type { DifficultyLevel, ImageFamilyId } from "@/types/ekayantra";

type Hints = Record<DifficultyLevel, string>;

// Each line states what that family's generator actually changes between levels.
const HINTS: Partial<Record<ImageFamilyId, Hints>> = {
  "network-diagrams": { easy: "6 devices.", medium: "9 devices.", hard: "12 devices." },
  "financial-charts": { easy: "5–6 chart periods.", medium: "7–8 chart periods.", hard: "9–10 chart periods." },
  "object-scenes": { easy: "3–6 objects or grid cells.", medium: "4–9 objects or grid cells.", hard: "5–12 objects or grid cells." },
  "bar-pie-charts": { easy: "4 bars or 3 pie slices.", medium: "5 bars or 4 pie slices.", hard: "6 bars or 5 pie slices." },
  "table-grids": { easy: "Smaller tables (3–4 rows).", medium: "Mid-sized tables (4–5 rows).", hard: "Larger tables (5–6 rows)." },
  "flowcharts": { easy: "Fewer decision outcomes and parallel steps.", medium: "The full branching layout.", hard: "The full branching layout, the same size as medium." },
  "geometry-grids": { easy: "4×4 to 5×5 grids.", medium: "5×5 to 6×6 grids.", hard: "6×6 to 7×7 grids." },
  "lab-reports": { easy: "Out-of-range readings sit 0.12 outside the interval.", medium: "Out-of-range readings sit 0.05 outside the interval.", hard: "Out-of-range readings sit 0.01 outside the interval." },
  "access-plans": { easy: "The too-narrow door is 78 cm.", medium: "The too-narrow door is 85 cm.", hard: "The too-narrow door is 89 cm." },
  "river-gauges": { easy: "Readings other than exact ties sit 0.6–0.8 m from the threshold.", medium: "Readings other than exact ties sit 0.2–0.4 m from the threshold.", hard: "Readings other than exact ties sit 0.1 m from the threshold." },
  "house-blueprints": { easy: "Room widths differ by at least 400 mm.", medium: "Room widths can differ by as little as 200 mm.", hard: "Room widths can differ by as little as 100 mm." },
  "cad-drawings": { easy: "Hole diameters differ by at least 4 mm.", medium: "Hole diameters can differ by as little as 2 mm.", hard: "Hole diameters can differ by as little as 1 mm." },
  "inventory-reports": { easy: "Competing shortages differ by at least 4 units.", medium: "Competing shortages can differ by 2 units.", hard: "Competing shortages can differ by a single unit." },
};

const UNCHANGED = "This family has no difficulty control yet: each level draws different images of the same complexity.";

export function difficultyHint(family: ImageFamilyId, level: DifficultyLevel): string {
  return HINTS[family]?.[level] ?? UNCHANGED;
}
