/**
 * 在线用户地图的地理要素处理。
 *
 * 中国视图底图 china.json 的台湾省要素已包含钓鱼岛、赤尾屿、黄尾屿等离岛，
 * 并带有南海断续线（adchar=JD）。全球底图 world.json 的 China 要素不完整，
 * 注册前需要从中国视图补齐台湾省离岛，避免离岛被周边国家颜色覆盖。
 *
 * 参考：中国政府网《公开地图内容表示规范》
 * https://www.gov.cn/gongbao/content/2023/content_5752310.htm
 */
export function mergeChinaOutlyingIslands(world: any, china: any) {
  const chinaFeature = world?.features?.find(
    (feature: any) => feature?.properties?.name === "China"
  );
  const taiwanFeature = china?.features?.find(
    (feature: any) => feature?.properties?.name === "台湾省"
  );
  const worldPolygons = chinaFeature?.geometry?.coordinates;
  const taiwanPolygons = taiwanFeature?.geometry?.coordinates;
  if (!Array.isArray(worldPolygons) || !Array.isArray(taiwanPolygons)) return;

  const mainIsland = taiwanPolygons.reduce((largest: any[] | null, polygon: any[]) => {
    const points = polygon?.[0] || [];
    return !largest || points.length > (largest[0]?.length || 0) ? polygon : largest;
  }, null);

  for (const polygon of taiwanPolygons) {
    if (polygon !== mainIsland) worldPolygons.push(polygon);
  }
}

/**
 * 全球视图默认只标注中国和实际有在线用户的国家。
 * 不在默认状态铺开“主要国家”标签，避免台湾省周边被无关国名压住；
 * “全部国名”开关仍由组件单独控制。
 */
export function buildWorldRegionNames(countryNames: Iterable<string>) {
  const names = new Set(countryNames);
  names.add("China");
  return [...names].filter(Boolean).map((name) => ({ name }));
}
