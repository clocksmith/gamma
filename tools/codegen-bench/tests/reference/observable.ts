export interface Observer<T> {
  next: (value: T) => void;
  error?: (err: Error) => void;
  complete?: () => void;
}

export type Unsubscribe = () => void;

type SafeObserver<T> = Required<Observer<T>>;

export class Observable<T> {
  private subscriber: (observer: SafeObserver<T>) => Unsubscribe | void;

  constructor(subscriber: (observer: SafeObserver<T>) => Unsubscribe | void) {
    this.subscriber = subscriber;
  }

  subscribe(observer: Observer<T>): Unsubscribe {
    let closed = false;
    let teardown: Unsubscribe | void = undefined;

    const cleanup = (): void => {
      if (typeof teardown === 'function') {
        const fn = teardown;
        teardown = undefined;
        fn();
      }
    };

    const safeObserver: SafeObserver<T> = {
      next: (value: T) => {
        if (!closed) observer.next(value);
      },
      error: (err: Error) => {
        if (closed) return;
        closed = true;
        if (observer.error) observer.error(err);
        cleanup();
      },
      complete: () => {
        if (closed) return;
        closed = true;
        if (observer.complete) observer.complete();
        cleanup();
      },
    };

    try {
      teardown = this.subscriber(safeObserver);
    } catch (err) {
      safeObserver.error(err as Error);
    }
    // The source may have completed synchronously, before its teardown existed.
    if (closed) cleanup();

    return () => {
      closed = true;
      cleanup();
    };
  }

  map<U>(fn: (value: T) => U): Observable<U> {
    return new Observable<U>((observer) =>
      this.subscribe({
        next: (value) => observer.next(fn(value)),
        error: (err) => observer.error(err),
        complete: () => observer.complete(),
      })
    );
  }

  filter(predicate: (value: T) => boolean): Observable<T> {
    return new Observable<T>((observer) =>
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
