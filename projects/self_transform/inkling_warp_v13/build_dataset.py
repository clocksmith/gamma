"""
ST13-B Quad-Skill Joint Specialization Dataset Builder (Deterministic, Zero Overlap with v12).

Builds 4 completely disjoint multi-token generation skills:
  1. ud_pos           : Document-disjoint sentences from pinned UD English EWT (en_ewt-ud-train.conllu)
  2. massive_disjoint : 16 strictly unused MASSIVE 1.1 intents (ZERO overlap with slot_calls's 32 intents)
  3. dsl_calc         : Unseen 2-variable conditional arithmetic specs -> strict micro-DSL (functional grid graded)
  4. bind_swap        : Two-subject non-monotone XOR/parity evidence binding (with swapped evidence pairs!)

Splits per skill: 64 fit / 32 dev / 48 blind -> TOTAL: 256 fit / 128 dev / 192 blind.
Separates public worker bundle (fit + unlabeled dev prompts ONLY) from Mars-only sealed keys
(dev answers + 192 blind prompts & answers, NEVER uploaded to Jupiter during development!).
"""
from __future__ import annotations
import hashlib, json, re, tarfile
from pathlib import Path
from collections import defaultdict

OUT = Path("/Users/xyz/deco-scratch/st13-b")
EWT_PATH = Path("/Users/xyz/deco-scratch/iw12-service-stage/voice_sources/en_ewt-ud-train.conllu")
MASSIVE_PATH = Path("/Users/xyz/deco-scratch/iw12-service-stage/argument_data/massive.tar.gz")

SLOT_CALLS_USED_32 = set("""calendar_set play_music weather_query calendar_query qa_factoid news_query email_sendemail
qa_definition datetime_query transport_query play_radio email_query calendar_remove cooking_recipe
play_audiobook alarm_set recommendation_locations takeaway_order email_querycontact qa_currency
recommendation_events play_podcasts qa_stock transport_ticket takeaway_query play_game
iot_hue_lightchange transport_taxi datetime_convert lists_createoradd lists_remove transport_traffic""".split())
assert len(SLOT_CALLS_USED_32) == 32

SYSTEM = (
    "Follow the requested output format exactly. "
    "Output only the final single-line answer with no explanation."
)
HEADER = (
    "<|message_system|><|content_text|>" + SYSTEM + "<|end_message|>"
    "<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>"
)
USER = "<|message_user|><|content_text|>"
END = "<|end_message|>"
MODEL = "<|message_model|><|content_text|>"

def hkey(tag: str) -> str:
    return hashlib.sha256(("ST13B/v1/" + tag).encode("utf-8")).hexdigest()

def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def wrap_prompt(user_text: str) -> str:
    return HEADER + USER + user_text + END + MODEL

# ---------- Skill 1: UD English EWT POS Tagging (Document-Disjoint) ----------
def build_ud_pos():
    text = EWT_PATH.read_text(encoding="utf-8")
    docs = defaultdict(list)
    cur_doc = None
    toks, tags = [], []
    bad = False
    for line in text.splitlines():
        if line.startswith("# newdoc id = "):
            cur_doc = line.split("=", 1)[1].strip()
        elif not line.strip():
            if not bad and cur_doc and 5 <= len(toks) <= 9 and all(p != "_" for p in tags):
                sent = " ".join(toks)
                if len(sent) <= 80 and all(32 <= ord(c) < 127 for c in sent):
                    docs[cur_doc].append((sent, " ".join(tags)))
            toks, tags, bad = [], [], False
        elif not line.startswith("#"):
            cols = line.split("\t")
            if "-" in cols[0] or "." in cols[0]:
                bad = True
            else:
                toks.append(cols[1])
                tags.append(cols[3])

    # Sort documents deterministically by hash; pick 1 sentence per document -> 100% document-disjoint!
    doc_ids = sorted(docs.keys(), key=lambda d: hkey("ud/doc/" + d))
    assert len(doc_ids) >= 144, f"need 144 docs, got {len(doc_ids)}"
    seen_sents = set()
    items = []
    for d in doc_ids:
        cands = sorted(docs[d], key=lambda x: hkey("ud/sent/" + x[0]))
        for sent, pos in cands:
            norm = sent.lower()
            if norm in seen_sents:
                continue
            seen_sents.add(norm)
            items.append(dict(
                skill="ud_pos",
                case=f"ud_{len(items):03d}",
                doc_id=d,
                text=f"[POS] Tag each token with its Universal POS tag (space-separated):\n{sent}",
                answer=pos,
                meta=dict(sentence=sent, tokens=sent.split()),
            ))
            break
        if len(items) == 144:
            break
    assert len(items) == 144
    return items[:64], items[64:96], items[96:144]

# ---------- Skill 2: MASSIVE 1.1 Strictly Disjoint 16 Unused Intents ----------
ARG_RE = re.compile(r"\[([a-z_]+) : ([^\[\]]+)\]")

def build_massive_disjoint():
    by_intent = defaultdict(list)
    seen_utt = set()
    with tarfile.open(MASSIVE_PATH, "r:gz") as tf:
        en_m = [m for m in tf.getmembers() if m.name.endswith("en-US.jsonl")][0]
        raw_bytes = tf.extractfile(en_m).read()
        for line in raw_bytes.decode("utf-8").splitlines():
            rec = json.loads(line)
            if rec.get("partition") != "train":
                continue
            intent = rec["intent"]
            if intent in SLOT_CALLS_USED_32:
                continue
            utt = rec["utt"].strip()
            norm = " ".join(utt.lower().split())
            if norm in seen_utt or len(utt) > 90 or not all(32 <= ord(c) < 127 for c in utt):
                continue
            args = ARG_RE.findall(rec["annot_utt"])
            if not (1 <= len(args) <= 4):
                continue
            # Ensure every value is a literal substring of utt
            if not all(v.strip() and v.strip() in utt for _, v in args):
                continue
            seen_utt.add(norm)
            call = "|".join([intent] + [f"{k}={v.strip()}" for k, v in args])
            by_intent[intent].append((rec["id"], utt, call, args))

    # Pick top 16 strictly disjoint intents by deterministic availability (>=12 rows)
    eligible = sorted([k for k, v in by_intent.items() if len(v) >= 12],
                      key=lambda k: (-len(by_intent[k]), k))
    assert len(eligible) >= 16
    chosen = sorted(eligible[:16])
    assert not (set(chosen) & SLOT_CALLS_USED_32), "OVERLAP WITH SLOT_CALLS!"

    fit, dev, blind = [], [], []
    for intent in chosen:
        rows = sorted(by_intent[intent], key=lambda x: hkey(f"massive/{intent}/{x[0]}"))
        picked = rows[:9]  # 4 fit + 2 dev + 3 blind = 9 per intent -> 64 / 32 / 48 total!
        assert len(picked) == 9
        for idx, (rid, utt, call, args) in enumerate(picked):
            split_tag = "fit" if idx < 4 else ("dev" if idx < 6 else "blind")
            item = dict(
                skill="massive_disjoint",
                case=f"ms_{intent}_{rid}",
                text=f"[CALL] Parse into intent|slot=value (exact values in mention order):\n{utt}",
                answer=call,
                meta=dict(intent=intent, massive_id=rid, slots=[[k, v.strip()] for k, v in args]),
            )
            if split_tag == "fit": fit.append(item)
            elif split_tag == "dev": dev.append(item)
            else: blind.append(item)
    assert (len(fit), len(dev), len(blind)) == (64, 32, 48)
    return fit, dev, blind

# ---------- Skill 3: Constrained Conditional Arithmetic Micro-DSL ----------
def build_dsl_calc():
    # Generate 144 distinct 2-variable conditional arithmetic specs -> strict micro-DSL:
    #   fn(a,b)=>{<cond>?<expr_t>:<expr_f>}
    # Graded by EXACT functional equivalence on [-8..8]^2 (289 grid pairs) + syntax check!
    var_pairs = [("a", "b"), ("x", "y"), ("p", "q"), ("m", "n")]
    cond_ops = [
        (">", "is greater than"),
        ("<", "is less than"),
        (">=", "is at least"),
        ("<=", "is at most"),
        ("==", "equals"),
    ]
    # Disjoint constant pools for fit vs dev vs blind so NO expression ever repeats across splits!
    pools = {
        "fit":   dict(thresh=[-5, -2, 0, 1, 3, 4, 6, 8], mul=[2, 3, 4], off=[1, 2, 4, 5, 7, 9], count=64),
        "dev":   dict(thresh=[-4, -1, 2, 5, 7],          mul=[2, 3, 5], off=[3, 6, 8, 11],      count=32),
        "blind": dict(thresh=[-6, -3, 9, 10, 11],        mul=[3, 4, 5], off=[10, 12, 13, 14],   count=48),
    }

    def make_pool(split_name, cfg):
        items = []
        seen_spec = set()
        k = 0
        while len(items) < cfg["count"]:
            h = hashlib.sha256(f"ST13B/dsl/{split_name}/{k}".encode()).digest()
            k += 1
            v1, v2 = var_pairs[h[0] % len(var_pairs)]
            op, op_word = cond_ops[h[1] % len(cond_ops)]
            th = cfg["thresh"][h[2] % len(cfg["thresh"])]
            # Condition type: var vs const, or var1 + var2 vs const, or var1 vs var2
            ctype = h[3] % 3
            if ctype == 0:
                cond_code = f"{v1}{op}{th}"
                cond_eng = f"{v1} {op_word} {th}"
            elif ctype == 1:
                cond_code = f"{v1}+{v2}{op}{th}"
                cond_eng = f"the sum of {v1} and {v2} {op_word} {th}"
            else:
                cond_code = f"{v1}{op}{v2}"
                cond_eng = f"{v1} {op_word} {v2}"

            m1 = cfg["mul"][h[4] % len(cfg["mul"])]
            o1 = cfg["off"][h[5] % len(cfg["off"])]
            m2 = cfg["mul"][h[6] % len(cfg["mul"])]
            o2 = cfg["off"][h[7] % len(cfg["off"])]

            # True branch
            t_kind = h[8] % 3
            if t_kind == 0:
                t_code, t_eng = f"{m1}*{v1}+{v2}", f"{m1} times {v1} plus {v2}"
            elif t_kind == 1:
                t_code, t_eng = f"{m1}*{v1}-{o1}", f"{m1} times {v1} minus {o1}"
            else:
                t_code, t_eng = f"{v1}+{m1}*{v2}+{o1}", f"{v1} plus {m1} times {v2} plus {o1}"

            # False branch
            f_kind = h[9] % 3
            if f_kind == 0:
                f_code, f_eng = f"{v2}+{o2}", f"{v2} plus {o2}"
            elif f_kind == 1:
                f_code, f_eng = f"{m2}*{v2}-{v1}", f"{m2} times {v2} minus {v1}"
            else:
                f_code, f_eng = f"{v1}-{v2}+{o2}", f"{v1} minus {v2} plus {o2}"

            ans = f"fn({v1},{v2})=>{{{cond_code}?{t_code}:{f_code}}}"
            if ans in seen_spec:
                continue
            seen_spec.add(ans)
            prompt_txt = (
                f"[DSL] Write fn({v1},{v2})=>{{cond?t:f}} returning {t_eng} when {cond_eng}, otherwise {f_eng}."
            )
            items.append(dict(
                skill="dsl_calc",
                case=f"dsl_{split_name}_{len(items):03d}",
                text=prompt_txt,
                answer=ans,
                meta=dict(v1=v1, v2=v2, cond=cond_code, t_expr=t_code, f_expr=f_code),
            ))
        return items

    return (
        make_pool("fit", pools["fit"]),
        make_pool("dev", pools["dev"]),
        make_pool("blind", pools["blind"]),
    )

# ---------- Skill 4: Two-Subject Non-Monotone Evidence Binding + Swapped Pairs ----------
def build_bind_swap():
    # Two named entities (A, B) with opposite 3-bit audit flags (verified V, dual D, frozen F).
    # Non-monotone parity rule (Farkas linearly inseparable!):
    #   parity = (V ^ D ^ F)  -> 0 = EVEN, 1 = ODD
    #   verdict:
    #     if V==1 and D==1 and F==0 -> PASS
    #     elif parity == 1          -> REVIEW
    #     else                      -> HOLD
    # Dev (32) and Blind (48) are built as EXACT MATCHED SWAPPED PAIRS (16 pairs / 24 pairs)
    # where the SAME two entities appear with opposite evidence spans so a model that ignores
    # entity binding (k_proj attention routing!) cannot score above 50%!
    names_fit = [
        "Alder", "Birch", "Cedar", "Dune", "Elm", "Fern", "Grove", "Heath",
        "Ivy", "Juniper", "Kelp", "Larch", "Moss", "Nettle", "Oak", "Pine",
        "Reed", "Sage", "Thorn", "Willow", "Yew", "Ash", "Bramble", "Clover",
        "Flax", "Gorse", "Hazel", "Linden", "Maple", "Olive", "Poplar", "Rowan",
    ]
    names_dev = [
        "Amber", "Beryl", "Cobalt", "Flint", "Garnet", "Jasper", "Quartz", "Slate",
        "Topaz", "Onyx", "Agate", "Basalt", "Chalk", "Coral", "Ivory", "Jade",
    ]
    names_blind = [
        "Vega", "Rigel", "Altair", "Deneb", "Spica", "Pollux", "Castor", "Capella",
        "Procyon", "Antares", "Aldebaran", "Canopus", "Sirius", "Arcturus", "Mira", "Regulus",
        "Bellatrix", "Fomalhaut", "Mizar", "Alcor", "Polaris", "Achernar", "Hadar", "Mimosa",
    ]

    def rule_out(name, v, d, f):
        par = v ^ d ^ f
        if v == 1 and d == 1 and f == 0:
            verd = "PASS"
        elif par == 1:
            verd = "REVIEW"
        else:
            verd = "HOLD"
        return f"entity={name}|bits={v}{d}{f}|verdict={verd}"

    def desc(name, v, d, f, style):
        v_s = "verified" if v else "unverified"
        d_s = "dual-signed" if d else "single-signed"
        f_s = "frozen" if f else "active"
        if style == 0:
            return f"Account {name} is {v_s}, {d_s}, and currently {f_s}."
        return f"Record for {name}: status {f_s}, signature {d_s}, identity {v_s}."

    all_states = [(v, d, f) for v in (0, 1) for d in (0, 1) for f in (0, 1)]
    # Opposite-verdict state pairs
    opp_pairs = [(s1, s2) for s1 in all_states for s2 in all_states if rule_out("X", *s1)[-4:] != rule_out("X", *s2)[-4:]]

    def make_split(split_name, pool, n_items):
        items = []
        assert n_items % 2 == 0
        for p in range(n_items // 2):
            h = hashlib.sha256(f"ST13B/bind/{split_name}/{p}".encode()).digest()
            nA = pool[(2 * p) % len(pool)]
            nB = pool[(2 * p + 1) % len(pool)]
            if nA == nB:
                nB = pool[(2 * p + 2) % len(pool)]
            sA, sB = opp_pairs[int.from_bytes(h[:2], "little") % len(opp_pairs)]
            st1, st2 = h[2] % 2, h[3] % 2
            # Pair member 0: A listed first, query A (or B); Pair member 1: swap evidence (A gets sB, B gets sA) and query SAME target!
            target_idx = h[4] % 2
            q_name = nA if target_idx == 0 else nB
            for sw in (0, 1):
                curA, curB = (sA, sB) if sw == 0 else (sB, sA)
                q_state = curA if target_idx == 0 else curB
                # Vary sentence order deterministically
                order_flip = (h[5] + sw) % 2
                sentA = desc(nA, *curA, st1)
                sentB = desc(nB, *curB, st2)
                report = f"{sentA} {sentB}" if order_flip == 0 else f"{sentB} {sentA}"
                prompt_txt = (
                    f"[AUDIT] {report} Report entity=<NAME>|bits=<vdf>|verdict=<PASS|HOLD|REVIEW> for {q_name}."
                )
                items.append(dict(
                    skill="bind_swap",
                    case=f"bs_{split_name}_{p:02d}_s{sw}",
                    text=prompt_txt,
                    answer=rule_out(q_name, *q_state),
                    meta=dict(pair_id=p, swap=sw, target=q_name, bits=list(q_state), other_bits=list(curB if target_idx == 0 else curA)),
                ))
        return items

    return (
        make_split("fit", names_fit, 64),
        make_split("dev", names_dev, 32),
        make_split("blind", names_blind, 48),
    )

def main():
    s1 = build_ud_pos()
    s2 = build_massive_disjoint()
    s3 = build_dsl_calc()
    s4 = build_bind_swap()

    fit = s1[0] + s2[0] + s3[0] + s4[0]
    dev = s1[1] + s2[1] + s3[1] + s4[1]
    blind = s1[2] + s2[2] + s3[2] + s4[2]

    # Deterministic shuffle within each split
    fit = sorted(fit, key=lambda r: hkey("mix/fit/" + r["case"]))
    dev = sorted(dev, key=lambda r: hkey("mix/dev/" + r["case"]))
    blind = sorted(blind, key=lambda r: hkey("mix/blind/" + r["case"]))

    assert len(fit) == 256 and len(dev) == 128 and len(blind) == 192
    # Verify zero duplicate prompts across all 576 examples
    all_texts = [r["text"] for r in fit + dev + blind]
    assert len(set(all_texts)) == 576, "duplicate prompt across splits!"

    # Build 4-shot context (1 representative fitting example per skill -> 4 shots total!)
    four_shots = []
    for sk in ("ud_pos", "massive_disjoint", "dsl_calc", "bind_swap"):
        ex = next(r for r in fit if r["skill"] == sk)
        four_shots.append(dict(skill=sk, case=ex["case"], text=ex["text"], answer=ex["answer"]))

    # 1. Public worker input file (sent to Jupiter: fit WITH answers, dev prompts ONLY without answers, ZERO blind data!)
    worker_bundle = dict(
        version="ST13-B-v1",
        system=SYSTEM,
        four_shots=four_shots,
        fit=[dict(case=r["case"], skill=r["skill"], text=r["text"], answer=r["answer"], prompt=wrap_prompt(r["text"])) for r in fit],
        dev=[dict(case=r["case"], skill=r["skill"], text=r["text"], prompt=wrap_prompt(r["text"])) for r in dev],
    )
    worker_bytes = json.dumps(worker_bundle, indent=2, sort_keys=True).encode("utf-8")
    (OUT / "st13b-worker-inputs.json").write_bytes(worker_bytes)

    # 2. Mars-only Dev Grader Keys (never sent to worker!)
    dev_keys = {r["case"]: dict(skill=r["skill"], answer=r["answer"], meta=r["meta"]) for r in dev}
    dev_key_bytes = json.dumps(dev_keys, indent=2, sort_keys=True).encode("utf-8")
    (OUT / "st13b-dev-keys.json").write_bytes(dev_key_bytes)

    # 3. Mars-only SEALED Blind Bundle (192 prompts + keys, NEVER opened until all dev arms freeze!)
    blind_bundle = dict(
        version="ST13-B-v1-BLIND",
        prompts=[dict(case=r["case"], skill=r["skill"], text=r["text"], prompt=wrap_prompt(r["text"])) for r in blind],
        keys={r["case"]: dict(skill=r["skill"], answer=r["answer"], meta=r["meta"]) for r in blind},
    )
    blind_bytes = json.dumps(blind_bundle, indent=2, sort_keys=True).encode("utf-8")
    (OUT / "st13b-blind-SEALED.json").write_bytes(blind_bytes)

    # 4. Commitment manifest (SHA-256 of everything before any model forward!)
    manifest = dict(
        version="ST13-B-v1",
        counts=dict(fit=len(fit), dev=len(dev), blind=len(blind)),
        skills=["ud_pos", "massive_disjoint", "dsl_calc", "bind_swap"],
        massive_disjoint_intents=sorted({r["meta"]["intent"] for r in s2[0]}),
        sha256=dict(
            ewt_source=sha256_bytes(EWT_PATH.read_bytes()),
            massive_source=sha256_bytes(MASSIVE_PATH.read_bytes()),
            worker_inputs=sha256_bytes(worker_bytes),
            dev_keys=sha256_bytes(dev_key_bytes),
            blind_sealed=sha256_bytes(blind_bytes),
        ),
    )
    (OUT / "MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
    print(json.dumps(manifest, indent=2))

if __name__ == "__main__":
    main()
