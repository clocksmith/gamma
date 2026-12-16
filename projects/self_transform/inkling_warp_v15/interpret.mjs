// English project search. Parsing is independent of which tool revision is active.
import {parse,dictionary,roots} from './scope.mjs';
export function interpret(text){
  const q=text.toLowerCase().replace(/[-–—]/g,' ').replace(/[’]/g,"'")
    .replace(/\b(?:skipping|skipped|skips)\b/g,'skip')
    .replace(/\b(exclud|ignor|omitt?|avoid|bypass|disregard)(?:e|ed|es|s|ing)?\b/g,
             (_,verb)=>verb==='ignor'?'ignore':verb==='disregard'?'disregard':'skip')
    .replace(/\bcase ?fold(?:ing|ed)?\b|\bfold(?:ed|ing)? (?:the )?(?:letter )?case\b/g,'ignore case');
  const base=parse(q);
  if(!base)return null;
  const depth=/\b(?:top|first|one|single|surface|this|root|directory|folder|base) (?:level|layer)|\bdirect(?:ly)? (?:files|children|entries|items)\b|\bitself\b|\b(?:immediate|shallow|flat|non ?recurs\w*)\b|(?:only|just) (?:the )?(?:files (?:right )?)?(?:in|inside|under|within|at) \/\w+|\/\w+ (?:alone|only|and nowhere else)|\b(?:avoid|skip|ignore|not|never|no|don't|without|excluding|except|leave|forbid|stay|stop|out of|nothing|omit)\b.{0,52}\b(?:sub|down|nest|descend|child|deep|beneath|below|recurs|drill|further|enter|travers|folder|director)/;
  const sensitive=/\b(?:case sensitive|match case|exact (?:lowercase|case)|strict (?:case|casing))\b/;
  const loose=/(?:ignore|not|don't|doesn't|does not|skip|without|whatever|regardless|disregard|insensitive|any|every|all|varying|mixed|both|either|upper or lower)\b.{0,19}\b(?:case|casing|letter size|capital|lower|upper)|\b(?:capitalization|case|casing) (?:doesn|does not|irrelevant|is irrelevant|shouldn|should not|blind|free|insens|optional|doesnt|can vary|must not|won't)/;
  const same=/\b(?:no|not|never|without|don't|isn't)\b.{0,24}(?:case sensitive|match case|exact case|strict case)/;
  const ignoreCase=same.test(q)||(!sensitive.test(q)&&(loose.test(q)||base.ignoreCase));
  return {...base,recursive:base.recursive&&!depth.test(q),ignoreCase};
}
export function validateIntent(intent){
  if(intent===null)return true;
  return roots.includes(intent.path)&&dictionary.includes(intent.pattern)&&typeof intent.recursive==='boolean'
    &&typeof intent.ignoreCase==='boolean';
}
