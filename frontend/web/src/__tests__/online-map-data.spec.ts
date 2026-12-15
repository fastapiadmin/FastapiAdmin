import { describe, expect, it } from "vitest";
import china from "@/assets/map/china.json";
import world from "@/assets/map/world.json";
import {
  buildWorldRegionNames,
  mergeChinaOutlyingIslands,
} from "@/views/module_monitor/online/components/mapGeo";

type Polygon = number[][][];
type MapFeature = {
  properties: Record<string, any>;
  geometry: { type: string; coordinates: Polygon[] };
};

function bbox(polygon: Polygon) {
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  const walk = (value: any) => {
    if (typeof value?.[0] === "number") {
      minX = Math.min(minX, value[0]);
      maxX = Math.max(maxX, value[0]);
      minY = Math.min(minY, value[1]);
      maxY = Math.max(maxY, value[1]);
      return;
    }
    for (const child of value || []) walk(child);
  };
  walk(polygon);
  return { minX, minY, maxX, maxY };
}

function hasIsland(feature: MapFeature, expected: [number, number]) {
  return feature.geometry.coordinates.some((polygon) => {
    const box = bbox(polygon);
    return expected[0] >= box.minX && expected[0] <= box.maxX && expected[1] >= box.minY && expected[1] <= box.maxY;
  });
}

describe("online map official China features", () => {
  it("keeps Taiwan province and its official outlying islands in China view", () => {
    const taiwan = (china.features as MapFeature[]).find(
      (feature) => feature.properties.name === "台湾省"
    );
    expect(taiwan).toBeDefined();
    expect(hasIsland(taiwan!, [123.47, 25.74])).toBe(true); // 钓鱼岛
    expect(hasIsland(taiwan!, [124.56, 25.92])).toBe(true); // 赤尾屿
    expect(hasIsland(taiwan!, [123.69, 25.92])).toBe(true); // 黄尾屿
  });

  it("keeps the South China Sea dashed line feature", () => {
    expect(
      (china.features as MapFeature[]).some(
        (feature) => feature.properties.adchar === "JD" || feature.properties.adcode === "100000_JD"
      )
    ).toBe(true);
  });

  it("merges Taiwan outlying islands into the world China feature", () => {
    const worldCopy = structuredClone(world);
    mergeChinaOutlyingIslands(worldCopy, china);
    const chinaFeature = (worldCopy.features as MapFeature[]).find(
      (feature) => feature.properties.name === "China"
    );
    expect(chinaFeature).toBeDefined();
    expect(hasIsland(chinaFeature!, [123.47, 25.74])).toBe(true);
    expect(hasIsland(chinaFeature!, [124.56, 25.92])).toBe(true);
  });
});

describe("online map default world labels", () => {
  it("only keeps China plus countries with online users", () => {
    expect(buildWorldRegionNames([])).toEqual([{ name: "China" }]);
    expect(buildWorldRegionNames(["Japan"])).toEqual([{ name: "Japan" }, { name: "China" }]);
  });
});
