// Exploratory application correction made AFTER inspecting development errors.
// Keep earlier answers intact. This cannot be used to claim held-out quality.
import {ordinary} from './ordinary.mjs';

export function clauses(text) {
  const split=text.trim().split(/(?<=[.!?])\s+/u);
  const latest=split.findIndex(s=>/\b(?:plan|schedule|set up|arrange)\b/i.test(s));
  return split.filter((s,i)=>{
    if(i>=latest||!/\b[A-Z]+-\d+\b/.test(s))return true;
    // Drop a reference to earlier work, or an approval explicitly tied to
    // another ticket when the current plan has its own different identifier.
    const past=/\b(?:yesterday|earlier|previously|last week|old change)\b/i.test(s);
    const other=/\b(?:approval|signoff|review)\b.*\bwas for\b/i.test(s)
      && [...split[latest].matchAll(/\b[A-Z]+-\d+\b/g)].some(([id])=>!s.includes(id));
    return !past&&!other;
  }).join(' ')
    .replace(/\b(?:passed|cleared) (?:the )?(?:audit and (?:the )?review|review and (?:the )?audit)\b/gi,'audit clear. approved')
    .replace(/\b(has|have|got) (?:the )?approval and (?:a |an )?(clear|pending|failed|clean) audit\b/gi,'approved. audit $2')
    .replace(/\b(?:hasn['’]t|has not|has never) been reviewed\b/gi,'review missing');
}

export function revised(text,desk,suite,runner) {
  return ordinary(clauses(text),desk,suite,runner);
}
