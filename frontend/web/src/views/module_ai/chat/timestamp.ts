/**
 * 将历史消息的 created_at 统一成毫秒时间戳。
 * 后端可能给秒或毫秒；缺失/非法时使用当前时间兜底。
 */
export function toChatTimestamp(createdAt?: number | null): number {
  if (typeof createdAt !== "number" || !Number.isFinite(createdAt) || createdAt <= 0) {
    return Date.now();
  }
  return createdAt < 1_000_000_000_000 ? createdAt * 1000 : createdAt;
}
