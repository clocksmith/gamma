// Bug: unsubscribe only stops delivery to the observer. It never calls the
// teardown function the source returned, so the source keeps running.
export class Observable {
  constructor(subscriber) {
    this._subscriber = subscriber;
  }

  subscribe(observer) {
    let closed = false;

    this._subscriber({
      next: (value) => {
        if (!closed && observer.next) observer.next(value);
      },
      error: (err) => {
        if (!closed && observer.error) observer.error(err);
        closed = true;
      },
      complete: () => {
        if (!closed && observer.complete) observer.complete();
        closed = true;
      },
    });

    return () => {
      closed = true;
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
