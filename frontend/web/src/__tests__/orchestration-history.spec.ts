import { describe, expect, it } from "vitest";
import {
  createHistory,
  pushHistory,
  redoHistory,
  undoHistory,
} from "@/views/module_task/workflow/orchestration/history";

function entry(value: string) {
  return { key: value, snapshot: { value } };
}

describe("workflow edit history", () => {
  it("starts at the seeded snapshot with nothing to undo or redo", () => {
    const history = createHistory(entry("A"));

    expect(history.index).toBe(0);
    expect(history.entries.map((item) => item.key)).toEqual(["A"]);
    expect(undoHistory(history)).toBeNull();
    expect(redoHistory(history)).toBeNull();
    expect(history.index).toBe(0);
  });

  it("undoes and redoes without dropping the redo branch", () => {
    const history = createHistory(entry("A"));
    pushHistory(history, entry("B"));
    pushHistory(history, entry("C"));

    expect(undoHistory(history)).toEqual({ value: "B" });
    expect(history.index).toBe(1);
    expect(redoHistory(history)).toEqual({ value: "C" });
    expect(history.index).toBe(2);
  });

  it("drops the redo branch after a new edit", () => {
    const history = createHistory(entry("A"));
    pushHistory(history, entry("B"));
    pushHistory(history, entry("C"));
    undoHistory(history);

    expect(pushHistory(history, entry("D"))).toBe(true);
    expect(history.entries.map((item) => item.key)).toEqual(["A", "B", "D"]);
    expect(history.index).toBe(2);
    expect(redoHistory(history)).toBeNull();
  });

  it("ignores a duplicate key without changing the cursor", () => {
    const history = createHistory(entry("A"));
    pushHistory(history, entry("B"));

    expect(pushHistory(history, entry("B"))).toBe(false);
    expect(history.entries).toHaveLength(2);
    expect(history.index).toBe(1);
  });

  it("keeps the newest 30 snapshots when the limit is exceeded", () => {
    const history = createHistory(entry("0"));
    for (let index = 1; index <= 30; index += 1) {
      expect(pushHistory(history, entry(String(index)))).toBe(true);
    }

    expect(history.entries).toHaveLength(30);
    expect(history.index).toBe(29);
    expect(history.entries[0]?.key).toBe("1");
    expect(undoHistory(history)?.value).toBe("29");
    for (let step = 0; step < 28; step += 1) undoHistory(history);
    expect(undoHistory(history)).toBeNull();
    expect(history.index).toBe(0);
    expect(redoHistory(history)?.value).toBe("2");
  });
});
