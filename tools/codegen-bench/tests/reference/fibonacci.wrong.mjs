// Bug: the loop stops one step early (i < n), so every n >= 2 returns the
// previous Fibonacci number.
export function fibonacci(n) {
  if (n < 2) return n;
  let previous = 0;
  let current = 1;
  for (let i = 2; i < n; i++) {
    [previous, current] = [current, previous + current];
  }
  return current;
}
