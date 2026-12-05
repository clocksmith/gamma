export class Observable {
  constructor(subscriber) {
    this._subscriber = subscriber;
  }

  subscribe(observer) {
    const target = typeof observer === 'function' ? { next: observer } : (observer || {});
    let closed = false;
    let teardown;

    const cleanup = () => {
      if (typeof teardown === 'function') {
        const fn = teardown;
        teardown = undefined;
        fn();
      }
    };

    const safeObserver = {
      next: (value) => {
        if (!closed && typeof target.next === 'function') target.next(value);
      },
      error: (err) => {
        if (closed) return;
        closed = true;
        if (typeof target.error === 'function') target.error(err);
        cleanup();
      },
      complete: () => {
        if (closed) return;
        closed = true;
        if (typeof target.complete === 'function') target.complete();
        cleanup();
      },
    };

    try {
      teardown = this._subscriber(safeObserver);
    } catch (err) {
      safeObserver.error(err);
    }
    // The source may have completed synchronously, before its teardown existed.
    if (closed) cleanup();

    return () => {
      closed = true;
      cleanup();
    };
  }

  map(fn) {
    return new Observable((observer) =>
      this.subscribe({
        next: (value) => observer.next(fn(value)),
        error: (err) => observer.error(err),
        complete: () => observer.complete(),
      })
    );
  }

  filter(predicate) {
    return new Observable((observer) =>
      this.subscribe({
        next: (value) => {
          if (predicate(value)) observer.next(value);
        },
        error: (err) => observer.error(err),
        complete: () => observer.complete(),
      })
    );
  }
}
