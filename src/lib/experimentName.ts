import { IMAGE_FAMILIES, QUESTION_TYPE_META } from "@/data/fixtures";

// Saved study experiments are named with internal ids ("… · lab-reports · lab-range · hard").
export function experimentName(name: string): string {
  const parts = name.split(" · ").map(part => {
    const family = IMAGE_FAMILIES.find(item => item.id === part);
    if (family) return family.label;
    return Object.hasOwn(QUESTION_TYPE_META, part) ? QUESTION_TYPE_META[part as keyof typeof QUESTION_TYPE_META].label : part;
  });
  return parts.join(" · ");
}
