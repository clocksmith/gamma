"""
ST13-C Quad-Skill Joint Specialization Dataset Builder (Deterministic, Zero Overlap with v12).

Supersedes ST13-B by replacing zero-shot-solved JS-like `dsl_calc` (31/32 base) with
unseen custom-ISA postfix stack-VM compilation (`rpn_vm`), graded functionally over [-8..8]^2:
  1. ud_pos           : Document-disjoint sentences from pinned UD English EWT (en_ewt-ud-train.conllu)
  2. massive_disjoint : 16 strictly unused MASSIVE 1.1 intents (ZERO overlap with slot_calls's 32 intents)
  3. rpn_vm           : Unseen 2-variable conditional arithmetic specs -> custom postfix stack-VM bytecode
  4. bind_swap        : Two-subject non-monotone XOR/parity evidence binding (matched swapped pairs)

Splits per skill: 64 fit / 32 dev / 48 blind -> TOTAL: 256 fit / 128 dev / 192 blind.
Separates public worker bundle (fit + unlabeled dev prompts ONLY) from Mars-only sealed keys.
"""
from __future__ import annotations
import hashlib, json, re, tarfile
from pathlib import Path
from collections import defaultdict

OUT = Path("/Users/xyz/deco-scratch/st13-c")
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
    return hashlib.sha256(("ST13C/v1/" + tag).encode("utf-8")).hexdigest()

def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def wrap_prompt(user_text: str) -> str:
    return HEADER + USER + user_text + END + MODEL

# ---------- Sandboxed RPN Stack-VM Evaluator (used here for gold self-check) ----------
INT_LIT_RE = re.compile(r"^#-?\d+$")

def eval_rpn_vm(code: str, a: int, b: int) -> int | None:
    toks = code.strip().split()
    if not toks or len(toks) > 32:
        return None
    st: list[int] = []
    for tok in toks:
        if tok == "@1":
            st.append(a)
        elif tok == "@2":
            st.append(b)
        elif INT_LIT_RE.match(tok):
            st.append(int(tok[1:]))
        elif tok in ("AD", "SB", "ML", "GT", "GE", "LT", "LE", "EQ"):
            if len(st) < 2:
                return None
            y = st.pop()
            x = st.pop()
            if tok == "AD": st.append(x + y)
            elif tok == "SB": st.append(x - y)
            elif tok == "ML": st.append(x * y)
            elif tok == "GT": st.append(1 if x > y else 0)
            elif tok == "GE": st.append(1 if x >= y else 0)
            elif tok == "LT": st.append(1 if x < y else 0)
            elif tok == "LE": st.append(1 if x <= y else 0)
            elif tok == "EQ": st.append(1 if x == y else 0)
        elif tok == "IF":
            if len(st) < 3:
                return None
            f_v = st.pop()
            t_v = st.pop()
            c_v = st.pop()
            st.append(t_v if c_v != 0 else f_v)
        else:
            return None
    return st[0] if len(st) == 1 else None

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
            if not all(v.strip() and v.strip() in utt for _, v in args):
                continue
            seen_utt.add(norm)
            call = "|".join([intent] + [f"{k}={v.strip()}" for k, v in args])
            by_intent[intent].append((rec["id"], utt, call, args))

    eligible = sorted([k for k, v in by_intent.items() if len(v) >= 12],
                      key=lambda k: (-len(by_intent[k]), k))
    assert len(eligible) >= 16
    chosen = sorted(eligible[:16])
    assert not (set(chosen) & SLOT_CALLS_USED_32), "OVERLAP WITH SLOT_CALLS!"

    fit, dev, blind = [], [], []
    for intent in chosen:
        rows = sorted(by_intent[intent], key=lambda x: hkey(f"massive/{intent}/{x[0]}"))
        picked = rows[:9]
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

# ---------- Skill 3: Custom Postfix Stack-VM Compiler (rpn_vm) ----------
def build_rpn_vm():
    var_pairs = [("a", "b"), ("x", "y"), ("p", "q"), ("m", "n")]
    cond_ops = [
        ("GT", ">",  "is greater than"),
        ("LT", "<",  "is less than"),
        ("GE", ">=", "is at least"),
        ("LE", "<=", "is at most"),
        ("EQ", "==", "equals"),
    ]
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
            h = hashlib.sha256(f"ST13C/rpn/{split_name}/{k}".encode()).digest()
            k += 1
            v1, v2 = var_pairs[h[0] % len(var_pairs)]
            op_vm, op_py, op_word = cond_ops[h[1] % len(cond_ops)]
            th = cfg["thresh"][h[2] % len(cfg["thresh"])]

            ctype = h[3] % 3
            if ctype == 0:
                cond_rpn = f"@1 #{th} {op_vm}"
                cond_py = f"({v1} {op_py} {th})"
                cond_eng = f"{v1} {op_word} {th}"
            elif ctype == 1:
                cond_rpn = f"@1 @2 AD #{th} {op_vm}"
                cond_py = f"(({v1} + {v2}) {op_py} {th})"
                cond_eng = f"the sum of {v1} and {v2} {op_word} {th}"
            else:
                cond_rpn = f"@1 @2 {op_vm}"
                cond_py = f"({v1} {op_py} {v2})"
                cond_eng = f"{v1} {op_word} {v2}"

            m1 = cfg["mul"][h[4] % len(cfg["mul"])]
            o1 = cfg["off"][h[5] % len(cfg["off"])]
            m2 = cfg["mul"][h[6] % len(cfg["mul"])]
            o2 = cfg["off"][h[7] % len(cfg["off"])]

            t_kind = h[8] % 3
            if t_kind == 0:
                t_rpn = f"#{m1} @1 ML @2 AD"
                t_py = f"({m1}*{v1} + {v2})"
                t_eng = f"{m1} times {v1} plus {v2}"
            elif t_kind == 1:
                t_rpn = f"#{m1} @1 ML #{o1} SB"
                t_py = f"({m1}*{v1} - {o1})"
                t_eng = f"{m1} times {v1} minus {o1}"
            else:
                t_rpn = f"@1 #{m1} @2 ML AD #{o1} AD"
                t_py = f"({v1} + {m1}*{v2} + {o1})"
                t_eng = f"{v1} plus {m1} times {v2} plus {o1}"

            f_kind = h[9] % 3
            if f_kind == 0:
                f_rpn = f"@2 #{o2} AD"
                f_py = f"({v2} + {o2})"
                f_eng = f"{v2} plus {o2}"
            elif f_kind == 1:
                f_rpn = f"#{m2} @2 ML @1 SB"
                f_py = f"({m2}*{v2} - {v1})"
                f_eng = f"{m2} times {v2} minus {v1}"
            else:
                f_rpn = f"@1 @2 SB #{o2} AD"
                f_py = f"({v1} - {v2} + {o2})"
                f_eng = f"{v1} minus {v2} plus {o2}"

            ans = f"{cond_rpn} {t_rpn} {f_rpn} IF"
            if ans in seen_spec:
                continue
            seen_spec.add(ans)

            # Self-verify exact functional equality on all 289 grid pairs [-8..8]^2!
            fn_py = eval(f"lambda {v1}, {v2}: ({t_py}) if ({cond_py}) else ({f_py})", {"__builtins__": {}})
            for a_v in range(-8, 9):
                for b_v in range(-8, 9):
                    got = eval_rpn_vm(ans, a_v, b_v)
                    exp = fn_py(a_v, b_v)
                    assert got == exp, f"RPN self-check failed on {ans} at ({a_v},{b_v}): {got} != {exp}"

            prompt_txt = (
                f"[VM] Compile (v1={v1}, v2={v2}) returning {t_eng} when {cond_eng}, otherwise {f_eng}."
            )
            items.append(dict(
                skill="rpn_vm",
                case=f"vm_{split_name}_{len(items):03d}",
                text=prompt_txt,
                answer=ans,
                meta=dict(v1=v1, v2=v2, cond_py=cond_py, t_py=t_py, f_py=f_py),
            ))
        return items

    return (
        make_pool("fit", pools["fit"]),
        make_pool("dev", pools["dev"]),
        make_pool("blind", pools["blind"]),
    )

# ---------- Skill 4: Two-Subject Non-Monotone Evidence Binding + Swapped Pairs ----------
def build_bind_swap():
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
    opp_pairs = [(s1, s2) for s1 in all_states for s2 in all_states if rule_out("X", *s1)[-4:] != rule_out("X", *s2)[-4:]]

    def make_split(split_name, pool, n_items):
        items = []
        assert n_items % 2 == 0
        for p in range(n_items // 2):
            h = hashlib.sha256(f"ST13C/bind/{split_name}/{p}".encode()).digest()
            nA = pool[(2 * p) % len(pool)]
            nB = pool[(2 * p + 1) % len(pool)]
            s1, s2 = opp_pairs[int.from_bytes(h[:4], "little") % len(opp_pairs)]
            st1, st2 = h[4] & 1, h[5] & 1
            order_swap = h[6] & 1
            q_first = h[7] & 1
            target_name = nA if q_first == 0 else nB

            clauses_0 = [desc(nA, *s1, st1), desc(nB, *s2, st2)]
            if order_swap:
                clauses_0.reverse()
            txt_0 = (
                f"[AUDIT] {clauses_0[0]} {clauses_0[1]} "
                f"Report entity=<name>|bits=<VDF>|verdict=<PASS|REVIEW|HOLD> for {target_name}."
            )
            ans_0 = rule_out(nA, *s1) if target_name == nA else rule_out(nB, *s2)

            clauses_1 = [desc(nA, *s2, st1), desc(nB, *s1, st2)]
            if order_swap:
                clauses_1.reverse()
            txt_1 = (
                f"[AUDIT] {clauses_1[0]} {clauses_1[1]} "
                f"Report entity=<name>|bits=<VDF>|verdict=<PASS|REVIEW|HOLD> for {target_name}."
            )
            ans_1 = rule_out(nA, *s2) if target_name == nA else rule_out(nB, *s1)

            items.append(dict(
                skill="bind_swap",
                case=f"bs_{split_name}_{p:02d}_s0",
                text=txt_0,
                answer=ans_0,
                meta=dict(pair_id=f"{split_name}_{p:02d}", swapped=False, target=target_name),
            ))
            items.append(dict(
                skill="bind_swap",
                case=f"bs_{split_name}_{p:02d}_s1",
                text=txt_1,
                answer=ans_1,
                meta=dict(pair_id=f"{split_name}_{p:02d}", swapped=True, target=target_name),
            ))
        return items

    return (
        make_split("fit", names_fit, 64),
        make_split("dev", names_dev, 32),
        make_split("blind", names_blind, 48),
    )

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ud_f, ud_d, ud_b = build_ud_pos()
    ms_f, ms_d, ms_b = build_massive_disjoint()
    vm_f, vm_d, vm_b = build_rpn_vm()
    bs_f, bs_d, bs_b = build_bind_swap()

    fit_all = ud_f + ms_f + vm_f + bs_f
    dev_all = ud_d + ms_d + vm_d + bs_d
    blind_all = ud_b + ms_b + vm_b + bs_b
    assert (len(fit_all), len(dev_all), len(blind_all)) == (256, 128, 192)

    all_cases = [x["case"] for x in fit_all + dev_all + blind_all]
    assert len(all_cases) == len(set(all_cases))
    all_texts = [x["text"] for x in fit_all + dev_all + blind_all]
    assert len(all_texts) == len(set(all_texts)), "duplicate prompt text across splits!"

    four_shots = [ud_f[0], ms_f[0], vm_f[0], bs_f[0]]

    worker_bundle = dict(
        protocol="ST13-C",
        system=SYSTEM,
        four_shots=[dict(skill=x["skill"], case=x["case"], text=x["text"], answer=x["answer"]) for x in four_shots],
        fit=[dict(skill=x["skill"], case=x["case"], prompt=wrap_prompt(x["text"]), answer=x["answer"]) for x in fit_all],
        dev=[dict(skill=x["skill"], case=x["case"], text=x["text"], prompt=wrap_prompt(x["text"])) for x in dev_all],
    )
    dev_keys = {
        x["case"]: dict(skill=x["skill"], answer=x["answer"], meta=x["meta"])
        for x in dev_all
    }
    blind_sealed = dict(
        protocol="ST13-C-BLIND-SEALED",
        items=[dict(skill=x["skill"], case=x["case"], text=x["text"], prompt=wrap_prompt(x["text"])) for x in blind_all],
        keys={x["case"]: dict(skill=x["skill"], answer=x["answer"], meta=x["meta"]) for x in blind_all},
    )

    p_worker = OUT / "st13c-worker-inputs.json"
    p_devk = OUT / "st13c-dev-keys.json"
    p_blind = OUT / "st13c-blind-SEALED.json"
    p_worker.write_text(json.dumps(worker_bundle, indent=2))
    p_devk.write_text(json.dumps(dev_keys, indent=2))
    p_blind.write_text(json.dumps(blind_sealed, indent=2))

    manifest = dict(
        protocol="ST13-C",
        sources=dict(
            ud_ewt_sha256=sha256_bytes(EWT_PATH.read_bytes()),
            massive_sha256=sha256_bytes(MASSIVE_PATH.read_bytes()),
        ),
        counts=dict(fit=len(fit_all), dev=len(dev_all), blind=len(blind_all)),
        skills=["ud_pos", "massive_disjoint", "rpn_vm", "bind_swap"],
        massive_16_intents=sorted({x["meta"]["intent"] for x in ms_f}),
        artifacts=dict(
            worker_inputs_sha256=sha256_bytes(p_worker.read_bytes()),
            dev_keys_sha256=sha256_bytes(p_devk.read_bytes()),
            blind_sealed_sha256=sha256_bytes(p_blind.read_bytes()),
        ),
    )
    (OUT / "MANIFEST.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest, indent=2))

if __name__ == "__main__":
    main()
