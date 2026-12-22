export const ORCHESTRATION_HISTORY_LIMIT = 30;

export interface HistoryEntry<T> {
  /** 当前编辑状态的签名，用于免去相同状态的重复入栈。 */
  key: string;
  /** 调用方应持有深拷贝，历史模块不解释也不复制快照内容。 */
  snapshot: T;
}

export interface HistoryState<T> {
  entries: HistoryEntry<T>[];
  index: number;
}

function safeLimit(limit: number) {
  return Number.isFinite(limit) ? Math.max(1, Math.floor(limit)) : ORCHESTRATION_HISTORY_LIMIT;
}

export function createHistory<T>(
  entry: HistoryEntry<T>,
  limit = ORCHESTRATION_HISTORY_LIMIT
): HistoryState<T> {
  return { entries: [entry].slice(-safeLimit(limit)), index: 0 };
}

/** 记录一个新状态；与当前状态相同或内容无效时不入栈。 */
export function pushHistory<T>(
  state: HistoryState<T>,
  entry: HistoryEntry<T>,
  limit = ORCHESTRATION_HISTORY_LIMIT
): boolean {
  if (!entry || state.entries[state.index]?.key === entry.key) return false;

  // 在当前游标之后写新状态时，原有 redo 分支不再可达。
  state.entries.splice(state.index + 1);
  state.entries.push(entry);
  const maxEntries = safeLimit(limit);
  if (state.entries.length > maxEntries) {
    state.entries.splice(0, state.entries.length - maxEntries);
  }
  state.index = state.entries.length - 1;
  return true;
}

export function undoHistory<T>(state: HistoryState<T>): T | null {
  if (state.index <= 0) return null;
  state.index -= 1;
  return state.entries[state.index]?.snapshot ?? null;
}

export function redoHistory<T>(state: HistoryState<T>): T | null {
  if (state.index >= state.entries.length - 1) return null;
  state.index += 1;
  return state.entries[state.index]?.snapshot ?? null;
}
