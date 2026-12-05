type Listener = (...args: any[]) => void;

interface Entry {
  callback: Listener;
  original: Function;
}

export class EventEmitter {
  private listeners: Map<string, Entry[]> = new Map();

  on(event: string, callback: Function): void {
    this.add(event, { callback: callback as Listener, original: callback });
  }

  off(event: string, callback: Function): void {
    const list = this.listeners.get(event);
    if (!list) return;
    const index = list.findIndex((entry) => entry.original === callback);
    if (index !== -1) list.splice(index, 1);
    if (list.length === 0) this.listeners.delete(event);
  }

  emit(event: string, ...args: any[]): void {
    const list = this.listeners.get(event);
    if (!list) return;
    for (const entry of [...list]) entry.callback.apply(this, args);
  }

  once(event: string, callback: Function): void {
    const wrapper: Listener = (...args: any[]) => {
      this.off(event, callback);
      callback.apply(this, args);
    };
    this.add(event, { callback: wrapper, original: callback });
  }

  private add(event: string, entry: Entry): void {
    const list = this.listeners.get(event);
    if (list) list.push(entry);
    else this.listeners.set(event, [entry]);
  }
}
