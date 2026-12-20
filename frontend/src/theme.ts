import type { Source } from "./api";

export const FAMILY: Record<Source, { color: string; label: string; short: string }> = {
  CTR: { color: "#b8963e", label: "Cash", short: "CTR" },
  EFT: { color: "#4a90c4", label: "Electronic", short: "EFT" },
  IFT: { color: "#d9748a", label: "International", short: "IFT" },
};
export const SOURCES: Source[] = ["CTR", "EFT", "IFT"];

/** Sequential gold ramp for magnitude on the navy surface (light = more). */
export const GOLD_RAMP = ["#1a2233", "#3a3424", "#5e4c25", "#8a6b2a", "#b8963e", "#e8c97a"];
