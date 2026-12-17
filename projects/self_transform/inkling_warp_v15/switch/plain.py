"""Deterministic local parsers for file search requests and Hemlock functions."""

import ast
import re


def _clean(s):
    s = s.lower().replace("’", "'").replace("can't", "can not")
    s = re.sub(r"\b(can|do|does|did|should|must|would|could|is|was|are)n'?t\b", r"\1 not", s)
    s = re.sub(r"\b([ab])'s\b", r"\1 is", s)
    return " ".join(re.sub("[\x60'\"“”‘]", "", s).split())


_DEPTH = (r"recurs\w*|sub *(?:dir\w*|folders?|trees?|levels?)|descend\w*|"
          r"travers\w*|nest\w*|child(?:ren)?|trees?|hierarch\w*|below|beneath|"
          r"deeper|downwards?|deep(?:ly)?|all (?:depths?|levels?)|any depth|"
          r"every (?:level|depth|folder|directory)|walk\w*|down into|"
          r"(?:all files|everything|everywhere|anything|folders?) under|"
          r"(?:any|all) (?:folders|directories) (?:inside|within|it contains)|"
          r"all (?:directories|folders)|underneath|everywhere|throughout|"
          r"top to bottom|(?:folders|directories) (?:under|inside|within)")
_CASE = r"case|caps|capitals?|capitali[sz]\w*|casing|upper *case|lower *case|sensitiv\w*"


def _contexts(s, feature, stop):
    split = r"\b(?:" + stop + r")\b|[,.;!]"
    for m in re.finditer(r"\b(?:" + feature + r")\b", s):
        left = re.split(split, s[max(0, m.start()-64):m.start()])[-1]
        right = re.split(split, s[m.end():m.end()+64])[0]
        yield left.strip(), m[0], right.strip()


def _recursive(s):
    for left, _, right in _contexts(s, _DEPTH, _CASE + r"|and|but"):
        if re.search(r"\b(?:leave out|stay out of|disallow\w*|false|stop before|"
                     r"except for|steer clear of|leaving out)\b", left):
            continue
        if re.search(r"\b(?:no|not|non|never|avoid\w*|without|exclude\w*|excluding|"
                     r"skip\w*|ignor\w*|omit\w*|prevent\w*|disable\w*|except|off|"
                     r"only (?:the )?(?:top|current|direct|immediate))\b", left):
            continue
        if re.match(r"(?:(?:search|is|are|should be|must be|set to) )*"
                    r"(?:off|false|disabled|excluded|ignored|skipped|not included|no)\b", right):
            continue
        return True
    return False


def _fold(s):
    if re.search(r"\b(?:(?:no|without|disable|not|avoid) (?:use |any |using )?"
                 r"case *(?:fold(?:ing)?|insensitive)|ignor\w* case (?:off|false|disabled))\b", s):
        return False
    if re.search(r"\b(?:distinguish\w*|differentiat\w*|respect) (?:between )?(?:upper|lower)", s):
        return bool(re.search(r"\b(?:not|without) (?:distinguish|differentiat|respect)", s))
    if re.search(r"\b(?:upper(?: *case)? (?:or|and) lower|lower(?: *case)? (?:or|and) upper) *case\b", s):
        return not re.search(r"\b(?:are different|distinctions?|matter|distinct|separate)\b", s)
    if re.search(r"\b(?:caseless|case *fold(?:ed|ing)?|case *blind|case *agnostic|"
                 r"case *independent|insensitiv\w*|mixed case|as equivalent)\b", s):
        return not re.search(r"\b(?:not insensitive|insensitive (?:false|off))\b", s)
    for left, _, right in _contexts(s, _CASE, _DEPTH + r"|and|but"):
        if re.search(r"\b(?:any|all|every|either|varying|different|mixed|both|whatever)"
                     r"(?: (?:letter|text|possible|forms? of|kinds? of|mixture of))?$", left):
            return True
        if re.search(r"\bnot (?:to )?(?:ignore|disregard|fold)$", left):
            continue
        if re.search(r"\b(?:ignor\w*|disregard\w*|forget|fold(?:s|ing|ed)?|without|no|not|"
                     r"regardless|whatever|however|irrespective|changes? of|"
                     r"independent|insensitive|agnostic|loose\w*)\b", left):
            return True
        if re.match(r"(?:(?:matching|sensitivity|is|are|should|must|does|do|can|may|"
                    r"be|to|turned|switched|set|the) )*(?:not|off|false|irrelevant|ignored|"
                    r"unimportant|optional|immaterial|disabled|vary|differs?|variations?"
                    r"|variants?|or lower|and lower|or upper|and upper|doesnt)\b", right):
            return True
    return False


def search(text):
    """Classify depth and case handling. Missing terms take priority."""
    s = _clean(text)
    if not re.search(r"\b(?:plum|lake|cedar|elm|sun|dusk)\b", s):
        return "E"
    s = re.sub(r"[-_:=/ ]+", " ", s)
    return "ABCD"[2 * _recursive(s) + _fold(s)]


def _name(s):
    name = r"([a-z][a-z0-9_]*)\b"
    reserved = set("a b an the if when for should named called that it to of which "
                   "hemlock function fn method program code with in using taking "
                   "return returns two new integer simple native as on and int will would can must over where accepting".split())
    for prefix, suffix in (
        ("", r"\s*\(\s*(?:int )?a\s*,\s*(?:int )?b\s*\)"),
        (r"(?:named|called|call (?:it|this|the function)|name (?:it|the function)|"
         r"function name(?: is)?)[: ]+", ""),
        (r"(?:fn|function|routine|method)[:, ]+", ""),
        ("", r" (?:takes?|accepts?|receives?|with (?:args|arguments|parameters))\b"),
        (r"(?:write|define|implement|build|make|generate|create|hemlock|for|provide|code|give me)[: ]+", ""),
    ):
        for m in re.finditer(r"(?=\b" + prefix + name + suffix + ")", s):
            if m[1] not in reserved:
                return m[1]


_OPS = {
    "<=": r"<=|=<|≤|(?:less|smaller|lower) than or equals?(?: to)?|at most|"
          r"(?:no|not) (?:larger|bigger|greater|higher|more) than|not (?:exceed|above)",
    ">=": r">=|=>|≥|(?:greater|larger|bigger|higher|more) than or equals?(?: to)?|at least|"
          r"(?:no|not) (?:less|smaller|lower) than|not below",
    "!=": r"!=|<>|≠|(?:not |un)equals?(?: to)?|different (?:from|than)|"
          r"differs? from|not (?:match|the same as)",
    "==": r"==?|equals?(?: to)?|matches|(?:the )?same as|identical to",
    "<": r"<|(?:less|smaller|lower) than|below|under|strictly less than",
    ">": r">|(?:greater|larger|bigger|higher|more) than|above|over|exceeds|strictly greater than",
}


def _comparison(s):
    result = None
    for op, pattern in _OPS.items():
        relation = r"\b([ab])\b\s*(?:(?:is|does|being|must be) )?(?:" + pattern + r")\s*\b([ab])\b"
        for m in re.finditer(relation, s):
            if result or m[1] == m[2]:
                return None
            result = m, m[1], op, m[2]
    if result:
        return result
    m = re.search(r"\b(?:a and b|b and a|they|the (?:two|arguments|inputs|numbers)) "
                  r"(?:are )?(equal|the same|match|tie|unequal|different|differ|not equal)\b", s)
    if m:
        return m, "a", "!=" if m[1] in ("different", "differ", "unequal", "not equal") else "==", "b"


_NUM = dict(zip(("zero one two three four five six seven eight nine ten eleven twelve "
                 "thirteen fourteen fifteen sixteen seventeen eighteen nineteen").split(),
                map(str, range(20))))
_SYMBOLS = {"plus": "+", "minus": "-", "times": "*", "multiplied by": "*",
            "added to": "+", "negative": "-", "x": "*", "multiplied with": "*"}


def _math(s):
    s = re.sub(r"\b(?:" + "|".join(_NUM) + r")\b", lambda m: _NUM[m[0]], s)
    v = r"(\b(?:[ab]|\d+)\b)"
    s = re.sub(r"\b(?:double|twice|2 times) (?:of )?" + v, r"2 * \1", s)
    s = re.sub(r"\b(?:triple|thrice) " + v, r"3 * \1", s)
    s = re.sub(v + r" squared\b", r"\1 * \1", s)
    for word, op in (("sum", "+"), ("difference", "-"), ("product", "*")):
        s = re.sub(r"\b(?:the )?" + word + r" (?:of|between) " + v + " and " + v,
                   r"(\1 " + op + r" \2)", s)
    s = re.sub(r"\bsubtract " + v + " from " + v, r"(\2 - \1)", s)
    s = re.sub(r"\badd " + v + " to " + v, r"(\2 + \1)", s)
    s = re.sub(r"\bmultiply " + v + " by " + v, r"(\1 * \2)", s)
    s = re.sub(r"\b(?:" + "|".join(_SYMBOLS) + r")\b", lambda m: _SYMBOLS[m[0]], s)
    return re.sub(r"\b(\d+)([ab])\b", r"\1 * \2", s)


_TOKEN = r"(?:\b(?:[ab]|\d+)\b|[()+*-])"
_ACTION = (r"\b(?:return(?:s|ing)?|yields?|outputs?|produces?|gives?|choose|use|compute|"
           r"result|value|then|else|otherwise)\b\W*(?:(?:the|of|is|be|expression) +)*$")


def _expressions(s):
    """Find contiguous arithmetic spans. Validate the syntax without evaluating."""
    s = _math(s)
    for m in re.finditer(_TOKEN + r"(?:\s*" + _TOKEN + r")*", s):
        expr = m[0]
        if len(expr) > 180 or not re.search("[ab0-9]", expr):
            continue
        left, right = s[:m.start()], s[m.end():]
        if expr.startswith("(") and re.search(r"\w$", left) and not re.search(_ACTION, left):
            continue
        if expr == "a" and re.match(r" (?!if\b|when\w*\b|unless\b|otherwise\b|"
                                    r"else\b|and\b|or\b|for\b|in\b|but\b|only\b|on\b)[a-z]", right):
            continue
        try:
            parsed = ast.parse(expr, mode="eval")
        except (SyntaxError, ValueError):
            continue
        if all(isinstance(n, (ast.Expression, ast.Constant, ast.Name, ast.Load, ast.BinOp,
                              ast.UnaryOp, ast.Add, ast.Sub, ast.Mult, ast.USub, ast.UAdd))
               for n in ast.walk(parsed)):
            explicit = bool(re.search(_ACTION, left))
            yield ast.unparse(parsed), explicit, left, right


def code(text):
    """Emit a single Hemlock function, or abstain on an incomplete request."""
    if not isinstance(text, str) or len(text) > 8192:
        return ""
    s = _clean(text).replace("×", "*").replace("−", "-")
    name = _name(s)
    if re.search(r"(?:\b[ab]\b|\d|\))\s*(?:[/%^]|\*\*)\s*(?:\b[ab]\b|\d|\()|"
                 r"\d\.\d|\b(?:divided by|modulo|raised to)\b", s):
        return ""
    for role, arg in (("first", "a"), ("second", "b")):
        s = re.sub(r"\b(?:the )?" + role + r" (?:parameter|argument|input|number|integer)\b", arg, s)
    s = re.sub(r"\b(?:the )?value of ([ab])\b", r"\1", s)
    s = re.sub(r"\bcompare ([ab]) (?:and|to|with) ([ab]) (?:using|with) ([<>=!]+)",
               r"\1 \3 \2", s)
    comparison = _comparison(s)
    if not name or not comparison:
        return ""
    match, a, op, b = comparison
    left, right = s[:match.start()], s[match.end():]
    before = list(_expressions(left))
    after = list(_expressions(right))
    first = before[-1] if before else None
    postfix = (r"[\s,;:(]*(?:only )?(?:if|when|whenever|unless|provided|for|"
               r"in (?:the )?case|for the case)(?: that| where| of)?[\s(]*")
    if not after:
        if (len(before) < 2 or not re.search(r"\b(?:based on|depending on|whether)\b", first[3])
                or not (before[-2][1] or "between" in before[-2][2])):
            return ""
        x, y = before[-2][0], first[0]
    elif (first and re.fullmatch(postfix, first[3]) and
          (first[1] or (len(after) == 1 and not re.search(r"\ba\s*(?:,|then|and)\s*$", first[2])))):
        x, y = first[0], after[0][0]
    elif len(after) >= 2:
        explicit = [i for i, e in enumerate(after) if e[1]]
        if len(explicit) == 2:
            i, j = explicit
            if j != i + 1:
                return ""
            x, y = after[i][0], after[j][0]
        elif len(explicit) > 2:
            return ""
        else:
            x, y = after[0][0], after[1][0]
    else:
        return ""
    if re.search(r"\bunless\s*\(?\s*$", left):
        x, y = y, x
    return f"fn {name}(a, b) {{ if ({a} {op} {b}) {{ return {x}; }} return {y}; }}"
