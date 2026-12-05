// Bug: the loop bound stops one short, so the last element is never tested.
export function customFilter(array, predicate) {
  const result = [];
  for (let i = 0; i < array.length - 1; i++) {
    if (predicate(array[i])) result.push(array[i]);
  }
  return result;
}
