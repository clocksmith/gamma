export function deepClone(obj, seen = new WeakMap()) {
  if (obj === null || typeof obj !== 'object') return obj;
  if (seen.has(obj)) return seen.get(obj);

  if (obj instanceof Date) return new Date(obj.getTime());

  if (obj instanceof Map) {
    const copy = new Map();
    seen.set(obj, copy);
    for (const [key, value] of obj) copy.set(deepClone(key, seen), deepClone(value, seen));
    return copy;
  }

  if (obj instanceof Set) {
    const copy = new Set();
    seen.set(obj, copy);
    for (const value of obj) copy.add(deepClone(value, seen));
    return copy;
  }

  if (Array.isArray(obj)) {
    const copy = [];
    seen.set(obj, copy);
    for (let i = 0; i < obj.length; i++) copy[i] = deepClone(obj[i], seen);
    return copy;
  }

  const copy = Object.create(Object.getPrototypeOf(obj));
  seen.set(obj, copy);
  for (const key of Reflect.ownKeys(obj)) copy[key] = deepClone(obj[key], seen);
  return copy;
}
