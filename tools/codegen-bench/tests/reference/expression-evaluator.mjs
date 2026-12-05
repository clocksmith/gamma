export function evaluate(expression) {
  const source = expression.replace(/\s+/g, '');
  let position = 0;

  function parseExpression() {
    let value = parseTerm();
    while (source[position] === '+' || source[position] === '-') {
      const operator = source[position++];
      const right = parseTerm();
      value = operator === '+' ? value + right : value - right;
    }
    return value;
  }

  function parseTerm() {
    let value = parseFactor();
    while (source[position] === '*' || source[position] === '/') {
      const operator = source[position++];
      const right = parseFactor();
      value = operator === '*' ? value * right : value / right;
    }
    return value;
  }

  function parseFactor() {
    if (source[position] === '-') {
      position++;
      return -parseFactor();
    }
    if (source[position] === '+') {
      position++;
      return parseFactor();
    }
    if (source[position] === '(') {
      position++;
      const value = parseExpression();
      if (source[position] !== ')') throw new Error('Expected closing parenthesis');
      position++;
      return value;
    }
    const start = position;
    while (position < source.length && /[0-9.]/.test(source[position])) position++;
    if (start === position) throw new Error(`Unexpected token at position ${position}`);
    return parseFloat(source.slice(start, position));
  }

  const result = parseExpression();
  if (position !== source.length) throw new Error(`Unexpected token at position ${position}`);
  return result;
}
