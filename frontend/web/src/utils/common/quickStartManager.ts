/**
 * 快捷入口收藏管理器。
 *
 * 收藏由工作栏标签上的星标写入 localStorage，首页快捷入口订阅变化后即时刷新。
 */
export interface QuickLink {
  title: string;
  icon: string;
  href: string;
  id?: string;
}

type Listener = (links: QuickLink[]) => void;

const STORAGE_KEY = "quick-start-links";
const MAX_LINKS = 16;

class QuickStartManager {
  private listeners: Listener[] = [];

  getQuickLinks(): QuickLink[] {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return [];
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed)
        ? parsed.filter((item): item is QuickLink => Boolean(item?.title && item?.href))
        : [];
    } catch {
      return [];
    }
  }

  addQuickLink(link: QuickLink): boolean {
    const links = this.getQuickLinks();
    const index = links.findIndex((item) => item.href === link.href);
    if (index >= 0) {
      links[index] = { ...links[index], ...link };
    } else {
      if (links.length >= MAX_LINKS) return false;
      links.push(link);
    }
    this.save(links);
    return true;
  }

  removeQuickLink(id: string): void {
    this.save(this.getQuickLinks().filter((item) => item.id !== id));
  }

  removeQuickLinkByHref(href: string): void {
    this.save(this.getQuickLinks().filter((item) => item.href !== href));
  }

  isLinkExists(href: string): boolean {
    return this.getQuickLinks().some((item) => item.href === href);
  }

  createQuickLinkFromRoute(
    route: { path: string; fullPath?: string; title?: string; icon?: string },
    title?: string
  ): QuickLink {
    const href = route.fullPath || route.path;
    return {
      title: title || route.title || route.path,
      icon: route.icon || "ri:apps-2-line",
      href,
      id: `route-${route.path.replace(/\//g, "-")}-${Date.now()}`,
    };
  }

  addListener(listener: Listener): void {
    this.listeners.push(listener);
  }

  removeListener(listener: Listener): void {
    this.listeners = this.listeners.filter((item) => item !== listener);
  }

  private save(links: QuickLink[]): void {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(links));
    this.listeners.forEach((listener) => listener(links));
  }
}

export const quickStartManager = new QuickStartManager();
