function cloneValue(value: any, seen: WeakMap<object, any>): any {
  if (value === null || typeof value !== 'object') return value;
  if (seen.has(value)) return seen.get(value);

  if (value instanceof Date) return new Date(value.getTime());

  if (value instanceof Map) {
    const copy = new Map<any, any>();
    seen.set(value, copy);
    for (const [k, v] of value) copy.set(cloneValue(k, seen), cloneValue(v, seen));
    return copy;
  }

  if (value instanceof Set) {
    const copy = new Set<any>();
    seen.set(value, copy);
    for (const v of value) copy.add(cloneValue(v, seen));
    return copy;
  }

  if (Array.isArray(value)) {
    const copy: any[] = [];
    seen.set(value, copy);
    for (let i = 0; i < value.length; i++) copy[i] = cloneValue(value[i], seen);
    return copy;
  }

  const copy: Record<PropertyKey, any> = Object.create(Object.getPrototypeOf(value));
  seen.set(value, copy);
  for (const key of Reflect.ownKeys(value)) copy[key] = cloneValue(value[key], seen);
  return copy;
}

export function deepClone<T>(obj: T): T {
  return cloneValue(obj, new WeakMap<object, any>()) as T;
}
