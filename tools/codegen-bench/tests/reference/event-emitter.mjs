export class EventEmitter {
  constructor() {
    this.listeners = new Map();
  }

  on(event, callback) {
    if (!this.listeners.has(event)) this.listeners.set(event, []);
    this.listeners.get(event).push({ callback, original: callback });
  }

  off(event, callback) {
    const list = this.listeners.get(event);
    if (!list) return;
    const index = list.findIndex((entry) => entry.original === callback);
    if (index !== -1) list.splice(index, 1);
    if (list.length === 0) this.listeners.delete(event);
  }

  emit(event, ...args) {
    const list = this.listeners.get(event);
    if (!list) return;
    for (const entry of [...list]) entry.callback.apply(this, args);
  }

  once(event, callback) {
    const wrapper = (...args) => {
      this.off(event, callback);
      callback.apply(this, args);
    };
    if (!this.listeners.has(event)) this.listeners.set(event, []);
    this.listeners.get(event).push({ callback: wrapper, original: callback });
  }
}
