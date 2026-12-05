// Bug: the parser recurses on the right-hand side, so operators of the same
// precedence group right-to-left ("10 / 2 / 5" becomes 10 / (2 / 5)).
export function evaluate(expression) {
  const source = expression.replace(/\s+/g, '');
  let position = 0;

  function parseExpression() {
    const left = parseTerm();
    if (source[position] === '+' || source[position] === '-') {
      const operator = source[position++];
      const right = parseExpression();
      return operator === '+' ? left + right : left - right;
    }
    return left;
  }

  function parseTerm() {
    const left = parseFactor();
    if (source[position] === '*' || source[position] === '/') {
      const operator = source[position++];
      const right = parseTerm();
      return operator === '*' ? left * right : left / right;
    }
    return left;
  }

  function parseFactor() {
    if (source[position] === '-') {
      position++;
      return -parseFactor();
    }
    if (source[position] === '(') {
      position++;
      const value = parseExpression();
      position++;
      return value;
    }
    const start = position;
    while (position < source.length && /[0-9.]/.test(source[position])) position++;
    return parseFloat(source.slice(start, position));
  }

  return parseExpression();
}
