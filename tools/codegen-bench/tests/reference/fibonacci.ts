export function fibonacci(n: number): number {
  if (n < 2) return n;
  let previous: number = 0;
  let current: number = 1;
  for (let i = 2; i <= n; i++) {
    [previous, current] = [current, previous + current];
  }
  return current;
}
