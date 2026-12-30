"""Free zero-model stand-in for Top-5 Own / Not-Ours mistake-boundary lessons.

usage: python3 -B top5.py HISTORY.jsonl DEV.jsonl KNOWN.jsonl

Implements "The test of cards" in PLAN.md with dynamic share-based bars, strict causal availability
(known < request_date in replay; known < eval_start_date for holdout/dev fitting),
lazy DEV loading (DEV.jsonl is never opened when holdout gate (a) fails), exact
per-value length matching across Learned, Unlearned, R1 (label-shuffled), and R2
(random vocabulary), and counts-only JSON output (never printing an ID, value, or text).

Pure Python 3 standard library only (plus sibling count.py).
"""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import count

KNOWN_KEYS = frozenset({'id', 'known'})
MAX_HALF_WORDS = 12
TOP_K = 5
MARGINS = (1, 2, 3)
RANDOM_SEEDS = (0, 1, 2, 3, 4)
R1_SEED_BASE = 1000
R2_SEED_BASE = 2000


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def ceil_pct(total, pct):
    """Exact integer ceil(total * pct / 100)."""
    return (total * pct + 99) // 100


def load_known(path):
    """Load KNOWN.jsonl ({id, known}) with YYYY-MM-DD dates and unique IDs."""
    lines = [line for line in Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]
    check(len(lines) > 0, 'known file is empty')
    known = {}
    for idx, line in enumerate(lines):
        obj = json.loads(line)
        check(isinstance(obj, dict), f'known row {idx} is not a JSON object')
        missing = KNOWN_KEYS - set(obj)
        extra = set(obj) - KNOWN_KEYS
        check(not missing, f'known row {idx} missing fields: {sorted(missing)}')
        check(not extra, f'known row {idx} has unexpected fields: {sorted(extra)}')
        rid = obj['id']
        check(isinstance(rid, str) and bool(rid.strip()), f'known row {idx} has empty id')
        check(rid not in known, f'repeated id in known: {rid}')
        known[rid] = count._parse_date(obj['known'], rid)
    return known


def validate_history_known(history_rows, known_map):
    check(len(history_rows) > 0, 'history is empty')
    seen = set()
    for r in history_rows:
        rid = r['id']
        check(rid not in seen, f'repeated id in history: {rid}')
        seen.add(rid)
        check(rid in known_map, f'missing known date for history id: {rid}')


def split_history_holdout(history_rows):
    """Split history into train (~3/4 groups) and newest-quarter holdout by date (deduped by group)."""
    by_group = defaultdict(list)
    for r in history_rows:
        by_group[r['group']].append(r)
    n_groups = len(by_group)
    check(n_groups >= 2, 'history needs at least 2 groups for holdout split')

    ordered_groups = sorted(
        by_group,
        key=lambda g: (
            max(r['date'] for r in by_group[g]),
            min(r['date'] for r in by_group[g]),
            g,
        ),
    )
    n_holdout = max(1, n_groups // 4)
    holdout_group_set = set(ordered_groups[-n_holdout:])

    train_rows = [r for r in history_rows if r['group'] not in holdout_group_set]
    holdout_raw = [r for r in history_rows if r['group'] in holdout_group_set]
    holdout_rows = count.dedup_by_group(holdout_raw)
    return train_rows, holdout_rows


def _prepare_docs(rows):
    """Tokenize rows into integer word IDs and reusable count/set representations."""
    word_to_id = {}
    id_to_word = []
    tf_pairs = []
    word_sets = []
    df_all = Counter()

    for r in rows:
        tf = Counter(count.tokenize(r['text']))
        pairs = []
        wids = []
        for w, cnt in tf.items():
            wid = word_to_id.get(w)
            if wid is None:
                wid = len(id_to_word)
                word_to_id[w] = wid
                id_to_word.append(w)
            pairs.append((wid, cnt))
            wids.append(wid)
            df_all[wid] += 1
        tf_pairs.append(tuple(pairs))
        word_sets.append(frozenset(wids))

    return dict(
        word_to_id=word_to_id,
        id_to_word=id_to_word,
        tf_pairs=tf_pairs,
        word_sets=word_sets,
        df_all=df_all,
    )


def _build_static_centroids(doc_data, labels):
    """Build exact count.py TF-IDF L2-normalized class centroids on all docs in doc_data."""
    n = len(labels)
    tf_pairs = doc_data['tf_pairs']
    df_all = doc_data['df_all']
    vsize = len(doc_data['id_to_word'])

    idf = [0.0] * vsize
    for wid, cnt in df_all.items():
        idf[wid] = math.log((n + 1.0) / (cnt + 1.0)) + 1.0

    label_counts = Counter(labels)
    classes = sorted(label_counts, key=lambda c: (-label_counts[c], c))
    class_to_idx = {c: i for i, c in enumerate(classes)}
    n_classes = len(classes)

    centroid_sums = [defaultdict(float) for _ in range(n_classes)]
    for i, lbl in enumerate(labels):
        pairs = tf_pairs[i]
        if not pairs:
            continue
        vec = [(w, cnt * idf[w]) for w, cnt in pairs]
        norm_sq = math.fsum(v * v for _, v in vec)
        if norm_sq <= 0.0:
            continue
        inv = 1.0 / math.sqrt(norm_sq)
        cs = centroid_sums[class_to_idx[lbl]]
        for w, v in vec:
            cs[w] += v * inv

    unit_centroids = []
    postings = defaultdict(list)
    for c_idx, cs in enumerate(centroid_sums):
        if not cs:
            unit_centroids.append({})
            continue
        norm_sq = math.fsum(v * v for v in cs.values())
        if norm_sq <= 0.0:
            unit_centroids.append({})
            continue
        inv = 1.0 / math.sqrt(norm_sq)
        uvec = {w: v * inv for w, v in cs.items()}
        unit_centroids.append(uvec)
        for w, v in uvec.items():
            postings[w].append((c_idx, v))

    return dict(
        idf=idf,
        word_to_id=doc_data['word_to_id'],
        classes=classes,
        class_to_idx=class_to_idx,
        label_counts=label_counts,
        unit_centroids=unit_centroids,
        postings=postings,
    )


def _top_k_static(model, text, k=TOP_K):
    """Exact count.py nearest-average top-k ranking (ties by -label_count, label asc)."""
    tf = Counter(count.tokenize(text))
    word_to_id = model['word_to_id']
    idf = model['idf']
    vec = []
    for w, cnt in tf.items():
        wid = word_to_id.get(w)
        if wid is not None:
            vec.append((wid, cnt * idf[wid]))

    scores = defaultdict(float)
    if vec:
        norm_sq = math.fsum(v * v for _, v in vec)
        if norm_sq > 0.0:
            inv = 1.0 / math.sqrt(norm_sq)
            postings = model['postings']
            for wid, v in vec:
                qv = v * inv
                plist = postings.get(wid)
                if plist is not None:
                    for c_idx, cv in plist:
                        scores[c_idx] += qv * cv

    classes = model['classes']
    n_classes = len(classes)
    k = min(k, n_classes)
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    top_indices = [c_idx for c_idx, sc in ranked if sc > 0.0][:k]
    if len(top_indices) < k:
        taken = set(top_indices)
        for c_idx in range(n_classes):
            if c_idx not in taken:
                top_indices.append(c_idx)
                if len(top_indices) == k:
                    break
    return [classes[c_idx] for c_idx in top_indices]


def _causal_replay_batch(ordered_rows, doc_data, known_map, label_lists):
    """Run exact causal nearest-average top-5 replay for multiple labelings simultaneously.

    For every request r, predictions use ONLY cases u with known[u.id] < r.date (and u.id != r.id),
    skipping r until >= 5 distinct labels exist in the active set and r's label has appeared.
    Sharing per-date TF-IDF unit vectors across real + R1 labelings keeps exactness with high speed.
    """
    n = len(ordered_rows)
    n_labelings = len(label_lists)
    tf_pairs = doc_data['tf_pairs']
    vsize = len(doc_data['id_to_word'])

    # Per-labeling outputs: M_pos[v], M_neg[v], BG_NEG[v] as lists of row indices, plus usurper_counts[v][w].
    m_pos_list = [defaultdict(list) for _ in range(n_labelings)]
    m_neg_list = [defaultdict(list) for _ in range(n_labelings)]
    bg_neg_list = [defaultdict(list) for _ in range(n_labelings)]
    usurper_counts_list = [defaultdict(Counter) for _ in range(n_labelings)]

    # Group query row indices by request date ascending.
    date_batches = []
    for idx, r in enumerate(ordered_rows):
        d = r['date']
        if not date_batches or date_batches[-1][0] != d:
            date_batches.append((d, [idx]))
        else:
            date_batches[-1][1].append(idx)

    # Sort document indices by known date ascending for monotonic pointer advance.
    known_order = sorted(range(n), key=lambda i: (known_map[ordered_rows[i]['id']], ordered_rows[i]['id']))
    known_dates = [known_map[ordered_rows[i]['id']] for i in known_order]

    active_docs = []
    df_active = [0] * vsize
    k_ptr = 0
    built_at_ptr = -1
    idf_active = [0.0] * vsize
    doc_units = []

    # Per-labeling incremental class counts of active docs.
    active_counts = [Counter() for _ in range(n_labelings)]

    for req_date, q_indices in date_batches:
        while k_ptr < n and known_dates[k_ptr] < req_date:
            u = known_order[k_ptr]
            active_docs.append(u)
            for wid, _ in tf_pairs[u]:
                df_active[wid] += 1
            for li in range(n_labelings):
                active_counts[li][label_lists[li][u]] += 1
            k_ptr += 1

        if k_ptr < TOP_K:
            continue

        # Identify which labelings actually have >= 5 classes and at least one eligible query at this date.
        needed_labelings = []
        for li in range(n_labelings):
            ac = active_counts[li]
            if len(ac) < TOP_K:
                continue
            lbls = label_lists[li]
            elig_qs = [qi for qi in q_indices if lbls[qi] in ac]
            if elig_qs:
                needed_labelings.append((li, elig_qs))
        if not needed_labelings:
            continue

        # Recompute active TF-IDF unit vectors once when k_ptr advanced.
        if built_at_ptr != k_ptr:
            m = k_ptr
            log_m1 = math.log(m + 1.0)
            for wid in range(vsize):
                cnt = df_active[wid]
                if cnt > 0:
                    idf_active[wid] = log_m1 - math.log(cnt + 1.0) + 1.0
                else:
                    idf_active[wid] = 0.0
            doc_units = []
            for u in active_docs:
                pairs = tf_pairs[u]
                if not pairs:
                    doc_units.append(())
                    continue
                vec = [(w, c * idf_active[w]) for w, c in pairs]
                nsq = math.fsum(v * v for _, v in vec)
                if nsq <= 0.0:
                    doc_units.append(())
                    continue
                inv = 1.0 / math.sqrt(nsq)
                doc_units.append(tuple((w, v * inv) for w, v in vec))
            built_at_ptr = k_ptr

        # Precompute query unit TF-IDF vectors once for all queries appearing in any needed labeling.
        all_needed_qs = sorted({qi for _, eqs in needed_labelings for qi in eqs})
        q_units = {}
        for qi in all_needed_qs:
            vec = [(w, c * idf_active[w]) for w, c in tf_pairs[qi] if df_active[w] > 0]
            if not vec:
                q_units[qi] = ()
                continue
            nsq = math.fsum(v * v for _, v in vec)
            if nsq <= 0.0:
                q_units[qi] = ()
                continue
            inv = 1.0 / math.sqrt(nsq)
            q_units[qi] = tuple((w, v * inv) for w, v in vec)

        active_pos_by_doc = None

        for li, elig_qs in needed_labelings:
            lbls = label_lists[li]
            ac = active_counts[li]
            classes = sorted(ac, key=lambda c: (-ac[c], c))
            n_classes = len(classes)
            c_to_i = {c: i for i, c in enumerate(classes)}

            csums = [defaultdict(float) for _ in range(n_classes)]
            for pos, u in enumerate(active_docs):
                uvec = doc_units[pos]
                if not uvec:
                    continue
                cs = csums[c_to_i[lbls[u]]]
                for w, v in uvec:
                    cs[w] += v

            inv_norms = [0.0] * n_classes
            for ci, cs in enumerate(csums):
                if cs:
                    nsq = math.fsum(v * v for v in cs.values())
                    if nsq > 0.0:
                        inv_norms[ci] = 1.0 / math.sqrt(nsq)

            m_pos = m_pos_list[li]
            m_neg = m_neg_list[li]
            bg_neg = bg_neg_list[li]
            usurpers = usurper_counts_list[li]

            for qi in elig_qs:
                # Defensive guard: if a synthetic row ever had known[qi] < date[qi], exclude qi itself.
                q_in_active = known_map[ordered_rows[qi]['id']] < req_date
                qvec = q_units[qi]
                if q_in_active:
                    if active_pos_by_doc is None:
                        active_pos_by_doc = {u: pos for pos, u in enumerate(active_docs)}
                    # Exclude qi cleanly by subtracting qi from its class centroid (if it leaves >= 5 classes & gold seen).
                    gold_lbl = lbls[qi]
                    if ac[gold_lbl] <= 1:
                        continue
                    q_pos = active_pos_by_doc[qi]
                    q_uvec = doc_units[q_pos]
                    gold_ci = c_to_i[gold_lbl]
                    adj_cs = dict(csums[gold_ci])
                    for w, v in q_uvec:
                        adj_cs[w] = adj_cs.get(w, 0.0) - v
                    adj_nsq = math.fsum(v * v for v in adj_cs.values())
                    adj_inv = (1.0 / math.sqrt(adj_nsq)) if adj_nsq > 0.0 else 0.0
                    # Recompute class tie-order if gold count decreased by 1.
                    adj_ac = dict(ac)
                    adj_ac[gold_lbl] -= 1
                    adj_classes = sorted(adj_ac, key=lambda c: (-adj_ac[c], c))
                    scored = []
                    for rank_tie, clbl in enumerate(adj_classes):
                        ci = c_to_i[clbl]
                        cs = adj_cs if ci == gold_ci else csums[ci]
                        inorm = adj_inv if ci == gold_ci else inv_norms[ci]
                        if inorm == 0.0 or not qvec:
                            sc = 0.0
                        else:
                            dot = 0.0
                            for w, qv in qvec:
                                cv = cs.get(w)
                                if cv is not None:
                                    dot += qv * cv
                            sc = dot * inorm
                        scored.append((-sc, rank_tie, clbl))
                    scored.sort()
                    top5 = [clbl for _, _, clbl in scored[:TOP_K]]
                else:
                    if not qvec:
                        top5 = classes[:TOP_K]
                    else:
                        scored = []
                        for ci in range(n_classes):
                            inorm = inv_norms[ci]
                            if inorm == 0.0:
                                sc = 0.0
                            else:
                                cs = csums[ci]
                                dot = 0.0
                                for w, qv in qvec:
                                    cv = cs.get(w)
                                    if cv is not None:
                                        dot += qv * cv
                                sc = dot * inorm
                            scored.append((-sc, ci))
                        scored.sort()
                        top5 = [classes[ci] for _, ci in scored[:TOP_K]]

                gold = lbls[qi]
                for v in top5:
                    if v != gold:
                        bg_neg[v].append(qi)
                if gold in top5:
                    gpos = top5.index(gold)
                    if gpos > 0:
                        m_pos[gold].append(qi)
                        for w_lbl in top5[:gpos]:
                            m_neg[w_lbl].append(qi)
                            usurpers[gold][w_lbl] += 1

    return m_pos_list, m_neg_list, bg_neg_list, usurper_counts_list


def _doc_df(indices, word_sets):
    df = Counter()
    for idx in indices:
        for wid in word_sets[idx]:
            df[wid] += 1
    return df


def _rank_log_odds(pos_indices, neg_indices, word_sets, id_to_word, *, strict_only=True):
    """Rank words by Laplace log-odds with deterministic tie-break: lo desc, df_pos desc, word asc."""
    n_pos = len(pos_indices)
    n_neg = len(neg_indices)
    df_pos = _doc_df(pos_indices, word_sets)
    df_neg = _doc_df(neg_indices, word_sets)
    log_pos_denom = math.log(n_pos + 2.0)
    log_neg_denom = math.log(n_neg + 2.0)

    def lo(wid):
        return (math.log(df_pos.get(wid, 0) + 1.0) - log_pos_denom) - (math.log(df_neg.get(wid, 0) + 1.0) - log_neg_denom)

    if strict_only:
        cands = []
        for wid, cnt in df_pos.items():
            if cnt < 2:
                continue
            val = lo(wid)
            if val > 0.0:
                cands.append((-val, -cnt, id_to_word[wid], wid))
        cands.sort()
        return [wid for _, _, _, wid in cands]

    # Relaxed tiered ordering for exact length matching in controls:
    # tier 0: df_pos >= 2 and lo > 0
    # tier 1: df_pos >= 2 and lo <= 0
    # tier 2: df_pos == 1
    cands = []
    for wid, cnt in df_pos.items():
        val = lo(wid)
        if cnt >= 2 and val > 0.0:
            tier = 0
        elif cnt >= 2:
            tier = 1
        else:
            tier = 2
        cands.append((tier, -val, -cnt, id_to_word[wid], wid))
    cands.sort()
    return [wid for _, _, _, _, wid in cands]


def _rank_own_log_odds(
    pos_indices,
    bg_neg_indices,
    usurper_counter,
    class_dfs,
    class_sizes,
    word_sets,
    id_to_word,
    *,
    strict_only=True,
):
    """Rank OWN words by min(lo vs usurper mixture, lo vs BG_NEG) so rival lure words cannot leak in."""
    n_pos = len(pos_indices)
    n_bg = len(bg_neg_indices)
    df_pos = _doc_df(pos_indices, word_sets)
    df_bg = _doc_df(bg_neg_indices, word_sets)
    log_pos_denom = math.log(n_pos + 2.0)
    log_bg_denom = math.log(n_bg + 2.0)
    total_usurps = sum(usurper_counter.values())
    usurper_items = [(w_lbl, cnt / total_usurps) for w_lbl, cnt in usurper_counter.items()] if total_usurps > 0 else []

    def score(wid):
        log_p_pos = math.log(df_pos.get(wid, 0) + 1.0) - log_pos_denom
        lo_bg = log_p_pos - (math.log(df_bg.get(wid, 0) + 1.0) - log_bg_denom)
        if not usurper_items:
            return lo_bg
        p_usurp = 0.0
        for w_lbl, wt in usurper_items:
            p_usurp += wt * ((class_dfs[w_lbl].get(wid, 0) + 1.0) / (class_sizes[w_lbl] + 2.0))
        lo_usurp = log_p_pos - math.log(p_usurp)
        return lo_usurp if lo_usurp < lo_bg else lo_bg

    if strict_only:
        cands = []
        for wid, cnt in df_pos.items():
            if cnt < 2:
                continue
            val = score(wid)
            if val > 0.0:
                cands.append((-val, -cnt, id_to_word[wid], wid))
        cands.sort()
        return [wid for _, _, _, wid in cands]

    cands = []
    for wid, cnt in df_pos.items():
        val = score(wid)
        if cnt >= 2 and val > 0.0:
            tier = 0
        elif cnt >= 2:
            tier = 1
        else:
            tier = 2
        cands.append((tier, -val, -cnt, id_to_word[wid], wid))
    cands.sort()
    return [wid for _, _, _, _, wid in cands]


def _fill_exact_pair(pos_ranked, neg_ranked, k_pos, k_neg, fallback_vocab):
    """Build exact-length disjoint (own, not_ours) integer word sets matching (k_pos, k_neg)."""
    overlap = set(pos_ranked[:k_pos]) & set(neg_ranked[:k_neg])
    own = []
    used = set()
    for wid in pos_ranked:
        if len(own) == k_pos:
            break
        if wid not in overlap and wid not in used:
            own.append(wid)
            used.add(wid)
    for wid in pos_ranked:
        if len(own) == k_pos:
            break
        if wid not in used:
            own.append(wid)
            used.add(wid)
    for wid in fallback_vocab:
        if len(own) == k_pos:
            break
        if wid not in used:
            own.append(wid)
            used.add(wid)

    not_ours = []
    for wid in neg_ranked:
        if len(not_ours) == k_neg:
            break
        if wid not in used:
            not_ours.append(wid)
            used.add(wid)
    for wid in fallback_vocab:
        if len(not_ours) == k_neg:
            break
        if wid not in used:
            not_ours.append(wid)
            used.add(wid)

    return frozenset(own), frozenset(not_ours)


def build_all_cards(eligible_rows, known_map):
    """Fit static centroids and build Learned, Unlearned, R1 (5 seeds), and R2 (5 seeds) cards."""
    ordered = sorted(eligible_rows, key=lambda r: (r['date'], r['id']))
    doc_data = _prepare_docs(ordered)
    id_to_word = doc_data['id_to_word']
    word_sets = doc_data['word_sets']
    real_labels = [r['label'] for r in ordered]

    static_model = _build_static_centroids(doc_data, real_labels)
    all_classes = sorted(static_model['classes'])

    # Alphabetical df>=2 vocabulary (with full vocab fallback if tiny).
    vocab_df2 = sorted(
        (wid for wid, cnt in doc_data['df_all'].items() if cnt >= 2),
        key=lambda wid: id_to_word[wid],
    )
    vocab_all = sorted(doc_data['df_all'], key=lambda wid: id_to_word[wid])
    fallback_vocab = vocab_df2 + [w for w in vocab_all if w not in set(vocab_df2)]

    # Build real + 5 R1 shuffled label lists and run one shared exact causal replay batch.
    label_lists = [real_labels]
    for seed in RANDOM_SEEDS:
        rng = random.Random(R1_SEED_BASE + seed)
        shuf = list(real_labels)
        rng.shuffle(shuf)
        label_lists.append(shuf)

    m_pos_list, m_neg_list, bg_neg_list, usurper_counts_list = _causal_replay_batch(
        ordered, doc_data, known_map, label_lists
    )

    # 1. Learned cards (strict df>=2, lo>0, drop overlaps between candidate sets, cap <= 12 each).
    real_by_class = defaultdict(list)
    for idx, lbl in enumerate(real_labels):
        real_by_class[lbl].append(idx)
    real_class_dfs = {lbl: _doc_df(idxs, word_sets) for lbl, idxs in real_by_class.items()}
    real_class_sizes = {lbl: len(idxs) for lbl, idxs in real_by_class.items()}

    learned_cards = {}
    card_counts = {}
    for v in all_classes:
        own_cands = _rank_own_log_odds(
            m_pos_list[0][v],
            bg_neg_list[0][v],
            usurper_counts_list[0][v],
            real_class_dfs,
            real_class_sizes,
            word_sets,
            id_to_word,
            strict_only=True,
        )
        not_cands = _rank_log_odds(m_neg_list[0][v], real_by_class[v], word_sets, id_to_word, strict_only=True)
        overlap = set(own_cands) & set(not_cands)
        own = frozenset([w for w in own_cands if w not in overlap][:MAX_HALF_WORDS])
        not_ours = frozenset([w for w in not_cands if w not in overlap][:MAX_HALF_WORDS])
        learned_cards[v] = (own, not_ours)
        card_counts[v] = (len(own), len(not_ours))

    # 2. Unlearned control (exact same (k+, k-) per value; raw ALL_POS vs ALL_OTHER & 4 nearest centroid neighbors).
    unit_centroids = static_model['unit_centroids']
    classes_by_freq = static_model['classes']
    c_to_idx = static_model['class_to_idx']
    n_docs = len(ordered)
    all_doc_indices = list(range(n_docs))

    unlearned_cards = {}
    for v in all_classes:
        kp, kn = card_counts[v]
        if kp == 0 and kn == 0:
            unlearned_cards[v] = (frozenset(), frozenset())
            continue
        pos_idx = real_by_class[v]
        pos_set = set(pos_idx)
        other_idx = [i for i in all_doc_indices if i not in pos_set]

        # 4 nearest centroid neighbors of v (zero mistake info).
        vi = c_to_idx[v]
        vc = unit_centroids[vi]
        nbr_scores = []
        for wi, w_lbl in enumerate(classes_by_freq):
            if wi == vi:
                continue
            wc = unit_centroids[wi]
            if vc and wc:
                small, big = (vc, wc) if len(vc) <= len(wc) else (wc, vc)
                cos = math.fsum(val * big[w] for w, val in small.items() if w in big)
            else:
                cos = 0.0
            nbr_scores.append((-cos, wi, w_lbl))
        nbr_scores.sort()
        nbr_labels = [w_lbl for _, _, w_lbl in nbr_scores[:4]]
        nbr_idx = []
        for nl in nbr_labels:
            nbr_idx.extend(real_by_class[nl])

        own_r = _rank_log_odds(pos_idx, other_idx, word_sets, id_to_word, strict_only=False) if kp > 0 else []
        not_r = _rank_log_odds(nbr_idx, pos_idx, word_sets, id_to_word, strict_only=False) if kn > 0 else []
        unlearned_cards[v] = _fill_exact_pair(own_r, not_r, kp, kn, fallback_vocab)

    # 3. R1 controls (5 label-shuffled rebuilds, exact same (k+, k-) per value).
    r1_cards_list = []
    for si in range(len(RANDOM_SEEDS)):
        li = si + 1
        shuf_labels = label_lists[li]
        shuf_by_class = defaultdict(list)
        for idx, lbl in enumerate(shuf_labels):
            shuf_by_class[lbl].append(idx)
        shuf_class_dfs = {lbl: _doc_df(idxs, word_sets) for lbl, idxs in shuf_by_class.items()}
        shuf_class_sizes = {lbl: len(idxs) for lbl, idxs in shuf_by_class.items()}
        cards_s = {}
        for v in all_classes:
            kp, kn = card_counts[v]
            if kp == 0 and kn == 0:
                cards_s[v] = (frozenset(), frozenset())
                continue
            own_r = (
                _rank_own_log_odds(
                    m_pos_list[li][v],
                    bg_neg_list[li][v],
                    usurper_counts_list[li][v],
                    shuf_class_dfs,
                    shuf_class_sizes,
                    word_sets,
                    id_to_word,
                    strict_only=False,
                )
                if kp > 0
                else []
            )
            not_r = _rank_log_odds(m_neg_list[li][v], shuf_by_class[v], word_sets, id_to_word, strict_only=False) if kn > 0 else []
            cards_s[v] = _fill_exact_pair(own_r, not_r, kp, kn, fallback_vocab)
        r1_cards_list.append(cards_s)

    # 4. R2 controls (5 uniform draws without replacement from df>=2 history vocab, exact same (k+, k-)).
    r2_cards_list = []
    for seed in RANDOM_SEEDS:
        rng = random.Random(R2_SEED_BASE + seed)
        cards_s = {}
        for v in all_classes:
            kp, kn = card_counts[v]
            need = kp + kn
            if need == 0:
                cards_s[v] = (frozenset(), frozenset())
                continue
            pool = vocab_df2 if len(vocab_df2) >= need else fallback_vocab
            chosen = rng.sample(pool, min(need, len(pool)))
            cards_s[v] = (frozenset(chosen[:kp]), frozenset(chosen[kp:kp + kn]))
        r2_cards_list.append(cards_s)

    card_sizes = dict(
        values_total=len(all_classes),
        values_with_own=sum(1 for kp, _ in card_counts.values() if kp > 0),
        values_with_not_ours=sum(1 for _, kn in card_counts.values() if kn > 0),
        total_own_words=sum(kp for kp, _ in card_counts.values()),
        total_not_ours_words=sum(kn for _, kn in card_counts.values()),
        max_own_words=max((kp for kp, _ in card_counts.values()), default=0),
        max_not_ours_words=max((kn for _, kn in card_counts.values()), default=0),
    )

    return dict(
        static_model=static_model,
        word_to_id=doc_data['word_to_id'],
        card_counts=card_counts,
        card_sizes=card_sizes,
        learned=learned_cards,
        unlearned=unlearned_cards,
        r1=r1_cards_list,
        r2=r2_cards_list,
    )


def _eval_cards_on_queries(eval_rows, top5_list, cards, word_to_id, margin):
    """Score one card set at margin m on precomputed top-5 candidates; return (right, won, lost)."""
    right = 0
    won = 0
    lost = 0
    for row, top5 in zip(eval_rows, top5_list):
        gold = row['label']
        base_pred = top5[0]
        q_wids = {word_to_id[w] for w in count.tokenize(row['text']) if w in word_to_id}
        deltas = []
        for cand in top5:
            own, not_ours = cards.get(cand, (frozenset(), frozenset()))
            d = len(q_wids & own) - len(q_wids & not_ours)
            deltas.append(d)
        best_pos = 0
        best_delta = deltas[0]
        for pos in range(1, len(top5)):
            if deltas[pos] > best_delta:
                best_delta = deltas[pos]
                best_pos = pos
        if best_delta - deltas[0] >= margin:
            pred = top5[best_pos]
        else:
            pred = base_pred
        base_ok = base_pred == gold
        pred_ok = pred == gold
        if pred_ok:
            right += 1
        if pred_ok and not base_ok:
            won += 1
        elif base_ok and not pred_ok:
            lost += 1
    return dict(right=right, won=won, lost=lost, margin=margin)


def _select_margin_on_holdout(eval_rows, top5_list, cards, word_to_id):
    """Pick m in {1, 2, 3} maximizing holdout right count; ties favor larger m."""
    by_m = {}
    for m in MARGINS:
        by_m[m] = _eval_cards_on_queries(eval_rows, top5_list, cards, word_to_id, m)
    best_m = max(MARGINS, key=lambda m: (by_m[m]['right'], m))
    return best_m, by_m[best_m], by_m[1]


def _median_seed_record(seed_records):
    """Pick median seed by (right, won, -lost, seed_idx) so right == base_right + won - lost holds."""
    ordered = sorted(
        enumerate(seed_records),
        key=lambda item: (item[1]['right'], item[1]['won'], -item[1]['lost'], item[0]),
    )
    return dict(ordered[len(ordered) // 2][1])


def run_top5(history_path, dev_path, known_path):
    """Run holdout gate (a) first; open DEV.jsonl ONLY if gate (a) passes."""
    history_rows = count.load_jsonl(history_path, 'history')
    known_map = load_known(known_path)
    validate_history_known(history_rows, known_map)

    train_rows, holdout_all = split_history_holdout(history_rows)
    holdout_start_date = min(r['date'] for r in holdout_all)
    eligible_train = [r for r in train_rows if known_map[r['id']] < holdout_start_date]
    excluded_train_future = len(train_rows) - len(eligible_train)

    eligible_train_labels = frozenset(r['label'] for r in eligible_train)
    holdout_scored = [r for r in holdout_all if r['label'] in eligible_train_labels]
    holdout_unseen = len(holdout_all) - len(holdout_scored)

    history_meta = dict(
        rows=len(history_rows),
        groups=len({r['group'] for r in history_rows}),
        classes=len({r['label'] for r in history_rows}),
        eligible_train_rows=len(eligible_train),
        excluded_train_future_known_rows=excluded_train_future,
        holdout_groups=len(holdout_all),
        holdout_scored=len(holdout_scored),
        holdout_unseen=holdout_unseen,
    )

    if len(eligible_train_labels) < TOP_K or len(holdout_scored) == 0:
        reason = 'fewer_than_5_classes_in_train' if len(eligible_train_labels) < TOP_K else 'no_scored_holdout_requests'
        return dict(
            decision='STOP',
            reasons=[reason],
            history=history_meta,
            holdout=dict(scored=len(holdout_scored), gate_a_passed=False),
            dev=dict(opened=False),
        )

    hold_fit = build_all_cards(eligible_train, known_map)
    hold_top5 = [_top_k_static(hold_fit['static_model'], r['text']) for r in holdout_scored]
    h_n = len(holdout_scored)
    h_base_right = sum(1 for r, t5 in zip(holdout_scored, hold_top5) if t5[0] == r['label'])
    h_top5_hit = sum(1 for r, t5 in zip(holdout_scored, hold_top5) if r['label'] in t5)

    h_base_rec = dict(right=h_base_right, won=0, lost=0, margin=None)
    m_learned, h_learned, h_learned_m1 = _select_margin_on_holdout(
        holdout_scored, hold_top5, hold_fit['learned'], hold_fit['word_to_id']
    )
    m_unlearned, h_unlearned, h_unlearned_m1 = _select_margin_on_holdout(
        holdout_scored, hold_top5, hold_fit['unlearned'], hold_fit['word_to_id']
    )

    m_r1 = []
    h_r1_seeds = []
    for cards_s in hold_fit['r1']:
        ms, rec, _ = _select_margin_on_holdout(holdout_scored, hold_top5, cards_s, hold_fit['word_to_id'])
        m_r1.append(ms)
        h_r1_seeds.append(rec)

    m_r2 = []
    h_r2_seeds = []
    for cards_s in hold_fit['r2']:
        ms, rec, _ = _select_margin_on_holdout(holdout_scored, hold_top5, cards_s, hold_fit['word_to_id'])
        m_r2.append(ms)
        h_r2_seeds.append(rec)

    holdout_min_lead = max(2, ceil_pct(h_n, 1))
    a_lead_ok = (h_learned['right'] - h_base_right) >= holdout_min_lead
    a_beat_unlearned = h_learned['right'] > h_unlearned['right']
    gate_a_passed = a_lead_ok and a_beat_unlearned

    holdout_out = dict(
        scored=h_n,
        top5_hit=h_top5_hit,
        card_sizes=hold_fit['card_sizes'],
        bars=dict(
            min_lead_over_base=holdout_min_lead,
            lead_over_base=h_learned['right'] - h_base_right,
            lead_over_unlearned=h_learned['right'] - h_unlearned['right'],
            gate_a_passed=gate_a_passed,
        ),
        arms=dict(
            nearest_average=h_base_rec,
            learned=h_learned,
            learned_m1=h_learned_m1,
            unlearned=h_unlearned,
            unlearned_m1=h_unlearned_m1,
            r1_median=_median_seed_record(h_r1_seeds),
            r2_median=_median_seed_record(h_r2_seeds),
            r1_seeds=h_r1_seeds,
            r2_seeds=h_r2_seeds,
        ),
    )

    if not gate_a_passed:
        reasons = []
        if not a_lead_ok:
            reasons.append('holdout_lead_over_base_below_bar')
        if not a_beat_unlearned:
            reasons.append('holdout_did_not_beat_unlearned')
        return dict(
            decision='STOP',
            reasons=reasons,
            history=history_meta,
            holdout=holdout_out,
            dev=dict(opened=False),
        )

    # Gate (a) passed: now open and validate DEV.jsonl.
    dev_raw = count.load_jsonl(dev_path, 'dev')
    count.validate_splits(history_rows, dev_raw)
    dev_groups = count.dedup_by_group(dev_raw)
    dev_start_date = min(r['date'] for r in dev_groups)

    eligible_history = [r for r in history_rows if known_map[r['id']] < dev_start_date]
    excluded_history_future = len(history_rows) - len(eligible_history)
    eligible_hist_labels = frozenset(r['label'] for r in eligible_history)

    dev_scored = [r for r in dev_groups if r['label'] in eligible_hist_labels]
    dev_unseen = len(dev_groups) - len(dev_scored)

    if len(eligible_hist_labels) < TOP_K or len(dev_scored) == 0:
        reason = 'fewer_than_5_classes_in_history' if len(eligible_hist_labels) < TOP_K else 'no_scored_dev_requests'
        return dict(
            decision='STOP',
            reasons=[reason],
            history=history_meta,
            holdout=holdout_out,
            dev=dict(
                opened=True,
                eligible_history_rows=len(eligible_history),
                excluded_history_future_known_rows=excluded_history_future,
                rows_raw=len(dev_raw),
                groups=len(dev_groups),
                scored=len(dev_scored),
                unseen=dev_unseen,
            ),
        )

    dev_fit = build_all_cards(eligible_history, known_map)
    dev_top5 = [_top_k_static(dev_fit['static_model'], r['text']) for r in dev_scored]
    d_n = len(dev_scored)
    d_base_right = sum(1 for r, t5 in zip(dev_scored, dev_top5) if t5[0] == r['label'])
    d_top5_hit = sum(1 for r, t5 in zip(dev_scored, dev_top5) if r['label'] in t5)

    d_base_rec = dict(right=d_base_right, won=0, lost=0, margin=None)
    d_learned = _eval_cards_on_queries(dev_scored, dev_top5, dev_fit['learned'], dev_fit['word_to_id'], m_learned)
    d_learned_m1 = _eval_cards_on_queries(dev_scored, dev_top5, dev_fit['learned'], dev_fit['word_to_id'], 1)
    d_unlearned = _eval_cards_on_queries(dev_scored, dev_top5, dev_fit['unlearned'], dev_fit['word_to_id'], m_unlearned)
    d_unlearned_m1 = _eval_cards_on_queries(dev_scored, dev_top5, dev_fit['unlearned'], dev_fit['word_to_id'], 1)

    d_r1_seeds = [
        _eval_cards_on_queries(dev_scored, dev_top5, cards_s, dev_fit['word_to_id'], ms)
        for cards_s, ms in zip(dev_fit['r1'], m_r1)
    ]
    d_r2_seeds = [
        _eval_cards_on_queries(dev_scored, dev_top5, cards_s, dev_fit['word_to_id'], ms)
        for cards_s, ms in zip(dev_fit['r2'], m_r2)
    ]
    d_r1_med = _median_seed_record(d_r1_seeds)
    d_r2_med = _median_seed_record(d_r2_seeds)

    b_r1_ok = d_r1_med['right'] <= d_base_right
    b_r2_ok = d_r2_med['right'] <= d_base_right
    gate_b_passed = b_r1_ok and b_r2_ok

    dev_min_lead_base = ceil_pct(d_n, 3)
    dev_min_lead_unlearned = ceil_pct(d_n, 2)
    dev_max_lost = d_base_right // 5

    c_lead_base_ok = (d_learned['right'] - d_base_right) >= dev_min_lead_base
    c_lead_unlearned_ok = (d_learned['right'] - d_unlearned['right']) >= dev_min_lead_unlearned
    c_lost_ok = (5 * d_learned['lost']) <= d_base_right
    gate_c_passed = c_lead_base_ok and c_lead_unlearned_ok and c_lost_ok

    reasons = []
    if not b_r1_ok:
        reasons.append('dev_r1_median_exceeded_base')
    if not b_r2_ok:
        reasons.append('dev_r2_median_exceeded_base')
    if not c_lead_base_ok:
        reasons.append('dev_lead_over_base_below_bar')
    if not c_lead_unlearned_ok:
        reasons.append('dev_lead_over_unlearned_below_bar')
    if not c_lost_ok:
        reasons.append('dev_lost_hits_above_20pct')

    decision = 'OPEN' if (gate_b_passed and gate_c_passed) else 'STOP'
    if decision == 'OPEN':
        reasons = ['all_bars_passed']

    return dict(
        decision=decision,
        reasons=reasons,
        history=history_meta,
        holdout=holdout_out,
        dev=dict(
            opened=True,
            eligible_history_rows=len(eligible_history),
            excluded_history_future_known_rows=excluded_history_future,
            rows_raw=len(dev_raw),
            groups=len(dev_groups),
            scored=d_n,
            unseen=dev_unseen,
            top5_hit=d_top5_hit,
            card_sizes=dev_fit['card_sizes'],
            bars=dict(
                min_lead_over_base=dev_min_lead_base,
                lead_over_base=d_learned['right'] - d_base_right,
                min_lead_over_unlearned=dev_min_lead_unlearned,
                lead_over_unlearned=d_learned['right'] - d_unlearned['right'],
                max_lost_base_hits=dev_max_lost,
                lost_base_hits=d_learned['lost'],
                gate_b_passed=gate_b_passed,
                gate_c_passed=gate_c_passed,
            ),
            arms=dict(
                nearest_average=d_base_rec,
                learned=d_learned,
                learned_m1=d_learned_m1,
                unlearned=d_unlearned,
                unlearned_m1=d_unlearned_m1,
                r1_median=d_r1_med,
                r2_median=d_r2_med,
                r1_seeds=d_r1_seeds,
                r2_seeds=d_r2_seeds,
            ),
        ),
    )


def parse_args(argv=None):
    p = argparse.ArgumentParser(description='Zero-model Top-5 Own / Not-Ours lesson stand-in.')
    p.add_argument('history', type=Path, help='HISTORY.jsonl')
    p.add_argument('dev', type=Path, help='DEV.jsonl (only opened if holdout gate (a) passes)')
    p.add_argument('known', type=Path, help='KNOWN.jsonl ({id, known})')
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    result = run_top5(args.history, args.dev, args.known)
    print(json.dumps(result, allow_nan=False, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
