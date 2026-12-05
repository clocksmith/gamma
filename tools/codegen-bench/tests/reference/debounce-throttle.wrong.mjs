// Bug: debounce never cancels the pending timer, so every call still fires
// after the delay instead of only the last one.
export function debounce(fn, delay) {
  let timer = null;
  return function (...args) {
    timer = setTimeout(() => {
      timer = null;
      fn.apply(this, args);
    }, delay);
  };
}

export function throttle(fn, limit) {
  let lastCall = -Infinity;
  return function (...args) {
    const now = Date.now();
    if (now - lastCall >= limit) {
      lastCall = now;
      return fn.apply(this, args);
    }
  };
}
