import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

class FakeAudioParam {
  setValueAtTime = vi.fn();
  exponentialRampToValueAtTime = vi.fn();
}

class FakeOscillator {
  type = "";
  frequency = new FakeAudioParam();
  connect = vi.fn();
  start = vi.fn();
  stop = vi.fn();
}

class FakeGainNode {
  gain = new FakeAudioParam();
  connect = vi.fn();
}

class FakeAudioContext {
  static instances: FakeAudioContext[] = [];
  static suspendedOnStart = false;

  state: "running" | "suspended" = FakeAudioContext.suspendedOnStart ? "suspended" : "running";
  currentTime = 10;
  destination = {};
  oscillators: FakeOscillator[] = [];
  gains: FakeGainNode[] = [];
  resume = vi.fn(async () => {
    this.state = "running";
  });

  constructor() {
    FakeAudioContext.instances.push(this);
  }

  createOscillator(): FakeOscillator {
    const oscillator = new FakeOscillator();
    this.oscillators.push(oscillator);
    return oscillator;
  }

  createGain(): FakeGainNode {
    const gain = new FakeGainNode();
    this.gains.push(gain);
    return gain;
  }
}

async function loadMessageSound() {
  vi.resetModules();
  return await import("@utils/message-sound");
}

describe("message sound", () => {
  beforeEach(() => {
    FakeAudioContext.instances = [];
    FakeAudioContext.suspendedOnStart = false;
    window.localStorage.clear();
    vi.clearAllMocks();
    vi.stubGlobal("AudioContext", FakeAudioContext);
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("plays a two-tone chime by default and coalesces bursts within one second", async () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-01-01T00:00:00.000Z"));
    const { isMessageSoundEnabled, playMessageSound } = await loadMessageSound();

    expect(isMessageSoundEnabled()).toBe(true);
    playMessageSound();

    const context = FakeAudioContext.instances[0]!;
    expect(context.oscillators).toHaveLength(2);
    expect(context.gains).toHaveLength(2);
    expect(context.oscillators[0]!.frequency.setValueAtTime).toHaveBeenCalledWith(880, 10.02);
    expect(context.oscillators[1]!.frequency.setValueAtTime.mock.calls[0]![0]).toBe(1174.66);
    expect(context.oscillators[1]!.frequency.setValueAtTime.mock.calls[0]![1]).toBeCloseTo(10.14);
    expect(context.oscillators[0]!.connect).toHaveBeenCalledWith(context.gains[0]);
    expect(context.gains[0]!.connect).toHaveBeenCalledWith(context.destination);

    playMessageSound();
    expect(FakeAudioContext.instances).toHaveLength(1);
    expect(context.oscillators).toHaveLength(2);

    vi.setSystemTime(new Date("2026-01-01T00:00:01.001Z"));
    playMessageSound();
    expect(context.oscillators).toHaveLength(4);
  });

  it("persists the mute switch and never creates an audio context while muted", async () => {
    const { isMessageSoundEnabled, playMessageSound, setMessageSoundEnabled, unlockMessageSound } =
      await loadMessageSound();

    setMessageSoundEnabled(false);
    expect(window.localStorage.getItem("fa-message-sound-enabled")).toBe("false");
    expect(isMessageSoundEnabled()).toBe(false);

    playMessageSound();
    unlockMessageSound();
    expect(FakeAudioContext.instances).toHaveLength(0);

    setMessageSoundEnabled(true);
    expect(window.localStorage.getItem("fa-message-sound-enabled")).toBe("true");
    expect(isMessageSoundEnabled()).toBe(true);
  });

  it("resumes a suspended audio context on a user gesture and plays when it is running", async () => {
    FakeAudioContext.suspendedOnStart = true;
    const { unlockMessageSound } = await loadMessageSound();

    unlockMessageSound();
    const context = FakeAudioContext.instances[0]!;
    expect(context.resume).toHaveBeenCalledTimes(1);
    expect(context.oscillators).toHaveLength(0);
  });

  it("finishes playback after a suspended context resumes", async () => {
    FakeAudioContext.suspendedOnStart = true;
    const { playMessageSound } = await loadMessageSound();

    playMessageSound();
    const context = FakeAudioContext.instances[0]!;
    expect(context.resume).toHaveBeenCalledTimes(1);
    await vi.waitFor(() => expect(context.oscillators).toHaveLength(2));
  });

  it("stays silent when the browser has no Web Audio support or local storage is unavailable", async () => {
    vi.stubGlobal("AudioContext", undefined);
    vi.stubGlobal("webkitAudioContext", undefined);
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("storage disabled");
    });

    const { isMessageSoundEnabled, playMessageSound } = await loadMessageSound();
    expect(isMessageSoundEnabled()).toBe(true);
    expect(() => playMessageSound()).not.toThrow();
    expect(FakeAudioContext.instances).toHaveLength(0);
  });
});
