/**
 * 站内消息提示音。
 *
 * 使用 Web Audio 合成两段短音，避免额外音频资源。浏览器要求在用户手势中
 * 解锁 AudioContext，因此顶栏在 pointerdown / keydown 时调用 unlockMessageSound。
 */

const SOUND_ENABLED_KEY = "fa-message-sound-enabled";
const PLAY_INTERVAL_MS = 1000;

let audioContext: AudioContext | null = null;
let fallbackEnabled = true;
let lastPlayedAt = 0;

function getAudioContextConstructor(): typeof AudioContext | undefined {
  if (typeof window === "undefined") return undefined;
  if (typeof AudioContext !== "undefined") return AudioContext;
  const audioWindow = window as Window & { webkitAudioContext?: typeof AudioContext };
  return audioWindow.webkitAudioContext;
}

function getAudioContext(): AudioContext | null {
  if (audioContext) return audioContext;
  const AudioContextConstructor = getAudioContextConstructor();
  if (!AudioContextConstructor) return null;
  try {
    audioContext = new AudioContextConstructor();
  } catch {
    audioContext = null;
  }
  return audioContext;
}

export function isMessageSoundEnabled(): boolean {
  if (typeof window === "undefined") return true;
  try {
    const stored = window.localStorage.getItem(SOUND_ENABLED_KEY);
    return stored === null ? fallbackEnabled : stored !== "false";
  } catch {
    return fallbackEnabled;
  }
}

export function setMessageSoundEnabled(enabled: boolean): void {
  fallbackEnabled = enabled;
  try {
    window.localStorage.setItem(SOUND_ENABLED_KEY, String(enabled));
  } catch {
    // 私密浏览等禁止本地存储的场景下，本次会话仍使用内存中的开关状态。
  }
}

/** 在首次用户手势中唤醒 AudioContext，供后续 SSE 提醒直接播放。 */
export function unlockMessageSound(): void {
  if (!isMessageSoundEnabled()) return;
  const context = getAudioContext();
  if (context?.state === "suspended") {
    void context.resume().catch(() => {});
  }
}

function playTone(
  context: AudioContext,
  frequency: number,
  startAt: number,
  duration: number
): void {
  const oscillator = context.createOscillator();
  const gain = context.createGain();
  oscillator.type = "sine";
  oscillator.frequency.setValueAtTime(frequency, startAt);
  gain.gain.setValueAtTime(0.0001, startAt);
  gain.gain.exponentialRampToValueAtTime(0.09, startAt + 0.02);
  gain.gain.exponentialRampToValueAtTime(0.0001, startAt + duration);
  oscillator.connect(gain);
  gain.connect(context.destination);
  oscillator.start(startAt);
  oscillator.stop(startAt + duration + 0.02);
}

function playChime(context: AudioContext): void {
  const startAt = context.currentTime + 0.02;
  playTone(context, 880, startAt, 0.14);
  playTone(context, 1174.66, startAt + 0.12, 0.2);
}

/**
 * 播放新消息提示音。
 *
 * 一秒内连续到达的多条消息只提醒一次；静音、环境不支持或被浏览器自动播放策略
 * 拦截时保持静默，不能影响未读角标与消息刷新。
 */
export function playMessageSound(): void {
  if (!isMessageSoundEnabled()) return;
  const now = Date.now();
  if (lastPlayedAt !== 0 && now - lastPlayedAt < PLAY_INTERVAL_MS) return;
  const context = getAudioContext();
  if (!context) return;

  lastPlayedAt = now;
  try {
    if (context.state === "suspended") {
      void context
        .resume()
        .then(() => playChime(context))
        .catch(() => {});
      return;
    }
    playChime(context);
  } catch {
    // 提示音是增强提醒，音频错误不能打断消息接收流程。
  }
}
