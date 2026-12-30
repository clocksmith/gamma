"""Count candidate question sources against PLAN.md supply and cheap-baseline rules.

usage: python3 -B count.py HISTORY.jsonl DEV.jsonl [--label-prefix N] [--shuffles N]

Reads JSONL rows with {id, date, group, text, label}, validates strict temporal and group
isolation, deduplicates development to one row per group (first by date, then by id), scores
only development requests whose label history has shown (reporting unseen labels separately),
and evaluates six history-only cheap answerers:
  1. commonest         - commonest label in history
  2. bm25_1nn          - nearest history case by BM25 (k1=1.2, b=0.75)
  3. bm25_vote4        - vote of the 4 nearest by BM25 (ties go to the nearest)
  4. naive_bayes       - multinomial Naive Bayes on words (alpha in {0.01, 0.1, 1.0} chosen on
                         internal history practice split, refit on all history)
  5. nearest_centroid  - cosine similarity against each label's mean TF-IDF unit vector
  6. combination       - vote weighted by internal practice accuracy (ties to best in practice)

With --shuffles N (default 20), permutes history labels with a fixed seed, remakes every
choice from scratch on each shuffle's internal practice split, scores on development, and
reports whether the real best-minus-commonest lead exceeds all N shuffles.

Pure Python 3 standard library only, single process.
"""
import argparse
from collections import Counter, defaultdict
import datetime
import json
import math
from pathlib import Path
import random
import re
import sys

ROW_KEYS = frozenset({'id', 'date', 'group', 'text', 'label'})
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
# PLAN.md: lower-case runs of a to z and 0 to 9.
WORD_RE = re.compile(r'[a-z0-9]+')
WILSON_Z = 1.959963984540054
BM25_K1 = 1.2
BM25_B = 0.75
NB_ALPHAS = (0.01, 0.1, 1.0)
DEFAULT_SHUFFLES = 20
SHUFFLE_SEED = 20261230
BASE_ANSWERERS = ('commonest', 'bm25_1nn', 'bm25_vote4', 'naive_bayes', 'nearest_centroid')
ALL_ANSWERERS = BASE_ANSWERERS + ('combination',)


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def tokenize(text):
    return WORD_RE.findall(text.lower())


def _parse_date(text, row_id):
    check(isinstance(text, str) and bool(DATE_RE.match(text)), f'invalid date format for {row_id}: {text!r}')
    try:
        datetime.date.fromisoformat(text)
    except ValueError as err:
        raise ValueError(f'invalid calendar date for {row_id}: {text!r}') from err
    return text


def apply_label_prefix(rows, label_prefix):
    if label_prefix is None:
        return [dict(r) for r in rows]
    check(type(label_prefix) is int and label_prefix >= 1, f'invalid label_prefix: {label_prefix!r}')
    out = []
    for r in rows:
        cut = r['label'][:label_prefix]
        check(bool(cut.strip()), f"empty label after --label-prefix {label_prefix} for {r['id']}")
        out.append(dict(r, label=cut))
    return out


def load_jsonl(path, split_name):
    lines = [line for line in Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]
    check(len(lines) > 0, f'{split_name} file is empty')
    rows = []
    seen_ids = set()
    for idx, line in enumerate(lines):
        obj = json.loads(line)
        check(isinstance(obj, dict), f'{split_name} row {idx} is not a JSON object')
        missing = ROW_KEYS - set(obj)
        extra = set(obj) - ROW_KEYS
        check(not missing, f'{split_name} row {idx} missing fields: {sorted(missing)}')
        check(not extra, f'{split_name} row {idx} has unexpected fields: {sorted(extra)}')
        rid = obj['id']
        group = obj['group']
        text = obj['text']
        label = obj['label']
        check(isinstance(rid, str) and bool(rid.strip()), f'{split_name} row {idx} has empty id')
        check(rid not in seen_ids, f'repeated id in {split_name}: {rid}')
        seen_ids.add(rid)
        date = _parse_date(obj['date'], rid)
        check(isinstance(group, str) and bool(group.strip()), f'{split_name} row {rid} has empty group')
        check(isinstance(text, str) and bool(text.strip()), f'{split_name} row {rid} has empty text')
        check(isinstance(label, str) and bool(label.strip()), f'{split_name} row {rid} has empty label')
        rows.append(dict(id=rid, date=date, group=group, text=text, label=label))
    return rows


def validate_splits(history_rows, dev_rows):
    check(len(history_rows) > 0, 'history is empty')
    check(len(dev_rows) > 0, 'dev is empty')

    hist_ids = set()
    hist_groups = set()
    max_hist_date = ''
    for r in history_rows:
        check(r['id'] not in hist_ids, f"repeated id in history: {r['id']}")
        hist_ids.add(r['id'])
        hist_groups.add(r['group'])
        if r['date'] > max_hist_date:
            max_hist_date = r['date']

    dev_ids = set()
    for r in dev_rows:
        rid = r['id']
        check(rid not in dev_ids, f'repeated id in dev: {rid}')
        check(rid not in hist_ids, f'repeated id across history and dev: {rid}')
        dev_ids.add(rid)
        check(r['group'] not in hist_groups, f"group appears in both history and dev: {r['group']}")
        check(
            r['date'] >= max_hist_date,
            f"dev date {r['date']} (id={rid}) is earlier than newest history date {max_hist_date}",
        )
    return max_hist_date


def dedup_by_group(rows):
    """Keep one row per group: first by date, then by id."""
    best = {}
    for r in rows:
        g = r['group']
        cur = best.get(g)
        if cur is None or (r['date'], r['id']) < (cur['date'], cur['id']):
            best[g] = r
    return sorted(best.values(), key=lambda r: (r['date'], r['id']))


def split_history_practice_indices(ordered_history):
    """Return canonical indices for train (~4/5 groups) and deduped val (newest 1/5 groups)."""
    by_group = defaultdict(list)
    for idx, r in enumerate(ordered_history):
        by_group[r['group']].append(idx)
    n_groups = len(by_group)
    check(n_groups >= 2, 'history needs at least 2 groups for internal practice split')
    ordered_groups = sorted(
        by_group,
        key=lambda g: (
            max(ordered_history[i]['date'] for i in by_group[g]),
            min(ordered_history[i]['date'] for i in by_group[g]),
            g,
        ),
    )
    n_val = max(1, n_groups // 5)
    val_group_set = set(ordered_groups[-n_val:])
    train_indices = [i for i, r in enumerate(ordered_history) if r['group'] not in val_group_set]
    val_raw_indices = [i for i, r in enumerate(ordered_history) if r['group'] in val_group_set]
    val_dedup_by_g = {}
    for i in val_raw_indices:
        r = ordered_history[i]
        g = r['group']
        cur = val_dedup_by_g.get(g)
        if cur is None or (r['date'], r['id']) < (ordered_history[cur]['date'], ordered_history[cur]['id']):
            val_dedup_by_g[g] = i
    val_dedup_indices = sorted(val_dedup_by_g.values(), key=lambda i: (ordered_history[i]['date'], ordered_history[i]['id']))
    return train_indices, val_raw_indices, val_dedup_indices


def wilson_95(right, total):
    check(type(right) is int and type(total) is int and 0 <= right <= total and total > 0, 'wilson inputs')
    p = right / total
    z2 = WILSON_Z * WILSON_Z
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    half = (WILSON_Z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * total)) / total)) / denom
    return dict(
        right=right,
        total=total,
        rate=p,
        wilson_95_low=max(0.0, center - half),
        wilson_95_high=min(1.0, center + half),
    )


def vote_nearest(neighbor_labels):
    """Plurality vote over up to 4 nearest neighbors; ties go to the nearest neighbor."""
    check(len(neighbor_labels) > 0, 'empty neighbor_labels')
    counts = Counter(neighbor_labels)
    first_rank = {}
    for rank, lbl in enumerate(neighbor_labels):
        if lbl not in first_rank:
            first_rank[lbl] = rank
    return max(counts, key=lambda lbl: (counts[lbl], -first_rank[lbl]))


def combine_votes(base_preds, practice_right, practice_order):
    """Vote weighted by integer practice right counts; ties go to the answerer best in practice."""
    weights = defaultdict(int)
    best_rank = {}
    rank_of = {name: i for i, name in enumerate(practice_order)}
    for name in BASE_ANSWERERS:
        lbl = base_preds[name]
        weights[lbl] += practice_right[name]
        r = rank_of[name]
        if lbl not in best_rank or r < best_rank[lbl]:
            best_rank[lbl] = r
    return max(weights, key=lambda lbl: (weights[lbl], -best_rank[lbl]))


class TextIndex:
    """Label-independent text structures (BM25 postings, TF-IDF unit vectors, Jaccard prefix index).

    Precomputing these once makes 20 label shuffles mathematically identical to full refits
    while avoiding repeated text indexing and BM25 retrieval.
    """

    def __init__(self, doc_tokens):
        self.n = len(doc_tokens)
        self.doc_tfs = []
        self.doc_lens = []
        self.word_sets = []
        self.df = Counter()

        for toks in doc_tokens:
            tf = Counter(toks)
            self.doc_tfs.append(tf)
            self.doc_lens.append(len(toks))
            wset = frozenset(tf)
            self.word_sets.append(wset)
            for w in wset:
                self.df[w] += 1

        self.vocab = frozenset(self.df)
        self.vocab_size = len(self.df)
        self.avgdl = sum(self.doc_lens) / self.n if self.n else 0.0

        # BM25 postings (k1=1.2, b=0.75, non-negative IDF).
        self.bm25_postings = {}
        k1 = BM25_K1
        b = BM25_B
        avgdl = self.avgdl if self.avgdl > 0.0 else 1.0
        for doc_idx, tf in enumerate(self.doc_tfs):
            dl = self.doc_lens[doc_idx]
            norm = k1 * (1.0 - b + b * dl / avgdl)
            for w, cnt in tf.items():
                idf = math.log((self.n - self.df[w] + 0.5) / (self.df[w] + 0.5) + 1.0)
                weight = idf * (cnt * (k1 + 1.0)) / (cnt + norm)
                self.bm25_postings.setdefault(w, []).append((doc_idx, weight))

        # Per-document L2-normalized TF-IDF vectors (for fast centroid fitting).
        self.tfidf_idf = {w: math.log((self.n + 1.0) / (cnt + 1.0)) + 1.0 for w, cnt in self.df.items()}
        self.doc_unit_tfidf = []
        for tf in self.doc_tfs:
            if not tf:
                self.doc_unit_tfidf.append({})
                continue
            vec = {w: cnt * self.tfidf_idf[w] for w, cnt in tf.items()}
            norm_sq = math.fsum(v * v for v in vec.values())
            if norm_sq <= 0.0:
                self.doc_unit_tfidf.append({})
                continue
            inv = 1.0 / math.sqrt(norm_sq)
            self.doc_unit_tfidf.append({w: v * inv for w, v in vec.items()})

        # Exact Jaccard >= 0.8 rarest-word prefix index.
        self.word_set_lens = [len(s) for s in self.word_sets]
        self.word_rank = {w: rank for rank, (w, _) in enumerate(sorted(self.df.items(), key=lambda kv: (kv[1], kv[0])))}
        self.jaccard_prefix_postings = defaultdict(list)
        for doc_idx, wset in enumerate(self.word_sets):
            m = len(wset)
            if m == 0:
                continue
            min_inter = (4 * m + 4) // 5
            pref_len = m - min_inter + 1
            ordered_words = sorted(wset, key=self.word_rank.__getitem__)
            for w in ordered_words[:pref_len]:
                self.jaccard_prefix_postings[w].append(doc_idx)

    def top_k_bm25(self, q_counts, k=4):
        k = min(k, self.n)
        scores = defaultdict(float)
        postings = self.bm25_postings
        for w, qtf in q_counts.items():
            plist = postings.get(w)
            if plist is None:
                continue
            if qtf == 1:
                for doc_idx, weight in plist:
                    scores[doc_idx] += weight
            else:
                for doc_idx, weight in plist:
                    scores[doc_idx] += qtf * weight

        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
        top_indices = [doc_idx for doc_idx, _ in ranked[:k]]
        if len(top_indices) < k:
            taken = set(top_indices)
            for doc_idx in range(self.n):
                if doc_idx not in taken:
                    top_indices.append(doc_idx)
                    if len(top_indices) == k:
                        break
        return top_indices

    def query_unit_tfidf(self, q_counts):
        idf = self.tfidf_idf
        vec = {}
        for w, cnt in q_counts.items():
            w_idf = idf.get(w)
            if w_idf is not None:
                vec[w] = cnt * w_idf
        if not vec:
            return {}
        norm_sq = math.fsum(v * v for v in vec.values())
        if norm_sq <= 0.0:
            return {}
        inv = 1.0 / math.sqrt(norm_sq)
        return {w: v * inv for w, v in vec.items()}

    def has_near_copy(self, query_tokens):
        """Exact check: exists history doc with Jaccard(word_set(q), word_set(h)) >= 0.8."""
        qset = frozenset(query_tokens)
        qlen = len(qset)
        if qlen == 0:
            return False
        min_inter = (4 * qlen + 4) // 5
        pref_len = qlen - min_inter + 1
        unknown_rank = len(self.word_rank)
        ranked_q = sorted(qset, key=lambda w: self.word_rank.get(w, unknown_rank))
        candidates = set()
        postings = self.jaccard_prefix_postings
        for w in ranked_q[:pref_len]:
            plist = postings.get(w)
            if plist is not None:
                candidates.update(plist)

        word_sets = self.word_sets
        word_set_lens = self.word_set_lens
        min_hlen_5 = 4 * qlen
        max_hlen_4 = 5 * qlen
        for doc_idx in candidates:
            hlen = word_set_lens[doc_idx]
            if 5 * hlen < min_hlen_5 or 4 * hlen > max_hlen_4:
                continue
            inter = len(qset & word_sets[doc_idx])
            if 9 * inter >= 4 * (qlen + hlen):
                return True
        return False


class LabelModels:
    """Label-dependent models fitted on a TextIndex and label sequence (sparse NB + TF-IDF centroids)."""

    def __init__(self, text_index, labels, nb_alphas=NB_ALPHAS):
        self.text_index = text_index
        self.labels = labels
        self.n = text_index.n
        self.label_counts = Counter(labels)
        self.classes = sorted(self.label_counts, key=lambda c: (-self.label_counts[c], c))
        self.n_classes = len(self.classes)
        self.class_to_idx = {c: i for i, c in enumerate(self.classes)}
        self.commonest = self.classes[0]
        self.label_set = frozenset(self.label_counts)

        # Accumulate word-class counts (for sparse NB) and centroid sums (for TF-IDF nearest average).
        word_class_counts = defaultdict(Counter)
        class_word_totals = [0] * self.n_classes
        centroid_sums = [defaultdict(float) for _ in range(self.n_classes)]

        doc_tfs = text_index.doc_tfs
        doc_lens = text_index.doc_lens
        doc_unit = text_index.doc_unit_tfidf
        class_to_idx = self.class_to_idx

        for doc_idx, lbl in enumerate(labels):
            c_idx = class_to_idx[lbl]
            class_word_totals[c_idx] += doc_lens[doc_idx]
            for w, cnt in doc_tfs[doc_idx].items():
                word_class_counts[w][c_idx] += cnt
            csum = centroid_sums[c_idx]
            for w, v in doc_unit[doc_idx].items():
                csum[w] += v

        # Sparse NB models: base score per class + log(cnt / alpha + 1) only on words the label saw.
        vsize = text_index.vocab_size
        self.nb_log_prior = [math.log(self.label_counts[c] / self.n) for c in self.classes]
        self.nb_models = {}
        for alpha in nb_alphas:
            unk_log = [
                math.log(alpha / (class_word_totals[i] + alpha * vsize))
                if (class_word_totals[i] + alpha * vsize) > 0.0
                else 0.0
                for i in range(self.n_classes)
            ]
            word_deltas = {
                w: [(c_idx, math.log(cnt / alpha + 1.0)) for c_idx, cnt in c_map.items()]
                for w, c_map in word_class_counts.items()
            }
            self.nb_models[alpha] = (unk_log, word_deltas)

        # L2-normalized mean TF-IDF vector per label, stored as sparse postings.
        self.centroid_postings = defaultdict(list)
        for c_idx, csum in enumerate(centroid_sums):
            if not csum:
                continue
            norm_sq = math.fsum(v * v for v in csum.values())
            if norm_sq <= 0.0:
                continue
            inv = 1.0 / math.sqrt(norm_sq)
            for w, v in csum.items():
                self.centroid_postings[w].append((c_idx, v * inv))

    def predict_nb(self, q_counts, alpha):
        unk_log, word_deltas = self.nb_models[alpha]
        in_vocab_total = 0
        matched = []
        for w, qtf in q_counts.items():
            deltas = word_deltas.get(w)
            if deltas is not None:
                in_vocab_total += qtf
                matched.append((qtf, deltas))

        scores = [lp + in_vocab_total * u for lp, u in zip(self.nb_log_prior, unk_log)]
        for qtf, deltas in matched:
            if qtf == 1:
                for c_idx, add_lp in deltas:
                    scores[c_idx] += add_lp
            else:
                for c_idx, add_lp in deltas:
                    scores[c_idx] += qtf * add_lp

        best_idx = 0
        best_score = scores[0]
        for i in range(1, self.n_classes):
            if scores[i] > best_score:
                best_score = scores[i]
                best_idx = i
        return self.classes[best_idx]

    def predict_centroid_from_unit(self, q_unit):
        if not q_unit:
            return self.commonest
        scores = defaultdict(float)
        postings = self.centroid_postings
        for w, qv in q_unit.items():
            plist = postings.get(w)
            if plist is not None:
                for c_idx, cv in plist:
                    scores[c_idx] += qv * cv
        if not scores:
            return self.commonest
        best_idx = min(scores, key=lambda c_idx: (-scores[c_idx], c_idx))
        if scores[best_idx] <= 0.0:
            return self.commonest
        return self.classes[best_idx]


class PreparedTextCache:
    """All label-independent structures for internal practice split and full history -> dev evaluation."""

    def __init__(self, ordered_history, dev_eval_rows):
        self.ordered_history = ordered_history
        self.train_idx, self.val_raw_idx, self.val_dedup_idx = split_history_practice_indices(ordered_history)
        hist_tokens = [tokenize(r['text']) for r in ordered_history]
        hist_qcounts = [Counter(toks) for toks in hist_tokens]

        # Practice text index (train_idx) and precomputed practice-val queries.
        self.practice_text = TextIndex([hist_tokens[i] for i in self.train_idx])
        self.val_qcounts = [hist_qcounts[i] for i in self.val_dedup_idx]
        self.val_top4 = [self.practice_text.top_k_bm25(qc, k=4) for qc in self.val_qcounts]
        self.val_unit_tfidf = [self.practice_text.query_unit_tfidf(qc) for qc in self.val_qcounts]

        # Full history text index and precomputed dev queries.
        self.full_text = TextIndex(hist_tokens)
        self.dev_tokens = [tokenize(r['text']) for r in dev_eval_rows]
        self.dev_qcounts = [Counter(toks) for toks in self.dev_tokens]
        self.dev_top4 = [self.full_text.top_k_bm25(qc, k=4) for qc in self.dev_qcounts]
        self.dev_unit_tfidf = [self.full_text.query_unit_tfidf(qc) for qc in self.dev_qcounts]


def fit_and_predict_prepared(cache, history_labels):
    """Make every choice strictly on internal practice split, refit on all history, and predict dev (no dev labels read)."""
    train_labels = [history_labels[i] for i in cache.train_idx]
    val_labels = [history_labels[i] for i in cache.val_dedup_idx]
    practice_models = LabelModels(cache.practice_text, train_labels, nb_alphas=NB_ALPHAS)

    seen_pos = [pos for pos, lbl in enumerate(val_labels) if lbl in practice_models.label_set]
    eval_pos = seen_pos if seen_pos else list(range(len(val_labels)))
    val_total = len(eval_pos)

    nb_right_by_alpha = {}
    for alpha in NB_ALPHAS:
        nb_right_by_alpha[alpha] = sum(
            1 for pos in eval_pos if practice_models.predict_nb(cache.val_qcounts[pos], alpha) == val_labels[pos]
        )

    # Prefer smoother alpha on exact tie: 1.0 > 0.1 > 0.01.
    chosen_alpha = max(NB_ALPHAS, key=lambda a: (nb_right_by_alpha[a], a))

    practice_right = {name: 0 for name in BASE_ANSWERERS}
    for pos in eval_pos:
        gold = val_labels[pos]
        top4_labels = [train_labels[idx] for idx in cache.val_top4[pos]]
        preds = dict(
            commonest=practice_models.commonest,
            bm25_1nn=top4_labels[0],
            bm25_vote4=vote_nearest(top4_labels),
            naive_bayes=practice_models.predict_nb(cache.val_qcounts[pos], chosen_alpha),
            nearest_centroid=practice_models.predict_centroid_from_unit(cache.val_unit_tfidf[pos]),
        )
        for name, pred in preds.items():
            if pred == gold:
                practice_right[name] += 1

    practice_order = sorted(BASE_ANSWERERS, key=lambda m: (-practice_right[m], BASE_ANSWERERS.index(m)))
    practice_meta = dict(
        train_rows=len(cache.train_idx),
        train_groups=len({cache.ordered_history[i]['group'] for i in cache.train_idx}),
        val_rows_raw=len(cache.val_raw_idx),
        val_groups=len(cache.val_dedup_idx),
        val_scored=len(seen_pos),
        val_unseen=len(val_labels) - len(seen_pos),
        val_eval_total=val_total,
        chosen_nb_alpha=chosen_alpha,
        nb_alpha_accuracy={
            str(a): dict(right=nb_right_by_alpha[a], total=val_total, rate=nb_right_by_alpha[a] / val_total)
            for a in NB_ALPHAS
        },
        weights={
            name: dict(right=practice_right[name], total=val_total, rate=practice_right[name] / val_total)
            for name in BASE_ANSWERERS
        },
        practice_order=practice_order,
    )

    full_models = LabelModels(cache.full_text, history_labels, nb_alphas=(chosen_alpha,))
    dev_preds = []
    for pos in range(len(cache.dev_qcounts)):
        top4_labels = [history_labels[idx] for idx in cache.dev_top4[pos]]
        base = dict(
            commonest=full_models.commonest,
            bm25_1nn=top4_labels[0],
            bm25_vote4=vote_nearest(top4_labels),
            naive_bayes=full_models.predict_nb(cache.dev_qcounts[pos], chosen_alpha),
            nearest_centroid=full_models.predict_centroid_from_unit(cache.dev_unit_tfidf[pos]),
        )
        combo = combine_votes(base, practice_right, practice_order)
        dev_preds.append(dict(**base, combination=combo, top4_labels=top4_labels))

    return full_models, practice_meta, dev_preds


def count_corpus(history_rows, dev_rows, label_prefix=None, shuffles=DEFAULT_SHUFFLES):
    check(type(shuffles) is int and shuffles >= 0, f'invalid shuffles: {shuffles!r}')
    hist = apply_label_prefix(history_rows, label_prefix)
    dev = apply_label_prefix(dev_rows, label_prefix)
    max_hist_date = validate_splits(hist, dev)
    dev_groups = dedup_by_group(dev)

    ordered_hist = sorted(hist, key=lambda r: r['id'])
    hist_labels = [r['label'] for r in ordered_hist]
    hist_label_set = frozenset(hist_labels)

    dev_seen = [r for r in dev_groups if r['label'] in hist_label_set]
    dev_unseen_count = len(dev_groups) - len(dev_seen)
    check(len(dev_seen) > 0, 'no development rows have labels seen in history')

    # Strip dev labels before building cache and making predictions.
    unlabeled_seen = [dict(id=r['id'], date=r['date'], group=r['group'], text=r['text']) for r in dev_seen]
    cache = PreparedTextCache(ordered_hist, unlabeled_seen)
    full_models, practice_meta, preds = fit_and_predict_prepared(cache, hist_labels)

    near_copies_scored = sum(1 for toks in cache.dev_tokens if cache.full_text.has_near_copy(toks))
    near_copies_all_groups = sum(1 for r in dev_groups if cache.full_text.has_near_copy(tokenize(r['text'])))

    total = len(dev_seen)
    right = {name: 0 for name in ALL_ANSWERERS}
    unique_wins = {name: 0 for name in ALL_ANSWERERS}
    shared_misses = 0
    seen_not_in_top4 = 0
    per_row_ok = []

    for r, p in zip(dev_seen, preds):
        gold = r['label']
        ok_map = {name: (p[name] == gold) for name in ALL_ANSWERERS}
        per_row_ok.append(ok_map)
        winners = [name for name, ok in ok_map.items() if ok]
        for name in winners:
            right[name] += 1
        if len(winners) == 1:
            unique_wins[winners[0]] += 1
        elif len(winners) == 0:
            shared_misses += 1
        if gold not in p['top4_labels']:
            seen_not_in_top4 += 1

    answerer_stats = {}
    for name in ALL_ANSWERERS:
        stats = wilson_95(right[name], total)
        stats['unique_wins'] = unique_wins[name]
        answerer_stats[name] = stats

    best_name = max(ALL_ANSWERERS, key=lambda m: (right[m], -ALL_ANSWERERS.index(m)))
    best_right = right[best_name]
    commonest_right = right['commonest']
    real_lead_count = best_right - commonest_right
    real_lead = real_lead_count / total

    # Shuffle control: permute history labels with a fixed seed, remake every choice from scratch.
    rng = random.Random(SHUFFLE_SEED)
    shuffle_lead_counts = []
    shuffle_leads = []
    gold_seen = [r['label'] for r in dev_seen]
    for _ in range(shuffles):
        shuf_labels = list(hist_labels)
        rng.shuffle(shuf_labels)
        _, _, shuf_preds = fit_and_predict_prepared(cache, shuf_labels)
        shuf_right = {name: 0 for name in ALL_ANSWERERS}
        for gold, p in zip(gold_seen, shuf_preds):
            for name in ALL_ANSWERERS:
                if p[name] == gold:
                    shuf_right[name] += 1
        shuf_best_right = max(shuf_right.values())
        lead_cnt = shuf_best_right - shuf_right['commonest']
        shuffle_lead_counts.append(lead_cnt)
        shuffle_leads.append(lead_cnt / total)

    exceeded_or_tied = sum(1 for c in shuffle_lead_counts if c >= real_lead_count)
    beats_all_shuffles = (shuffles > 0) and (exceeded_or_tied == 0)

    paired_best = dict(both_right=0, best_only=0, vote4_only=0, neither=0)
    for ok_map in per_row_ok:
        b_ok = ok_map[best_name]
        v_ok = ok_map['bm25_vote4']
        if b_ok and v_ok:
            paired_best['both_right'] += 1
        elif b_ok:
            paired_best['best_only'] += 1
        elif v_ok:
            paired_best['vote4_only'] += 1
        else:
            paired_best['neither'] += 1

    dev_all_label_counts = Counter(r['label'] for r in dev_groups)
    dev_seen_label_counts = Counter(gold_seen)
    hist_commonest_count = full_models.label_counts[full_models.commonest]

    row5_pass = 3 * best_right <= 2 * total
    row6_n_ok = total >= 200
    row6_lead_ok = 10 * real_lead_count >= total

    return dict(
        label_prefix=label_prefix,
        history=dict(
            rows=len(ordered_hist),
            groups=len({r['group'] for r in ordered_hist}),
            labels=len(full_models.label_counts),
            newest_date=max_hist_date,
            commonest_label=full_models.commonest,
            commonest_share=hist_commonest_count / len(ordered_hist),
        ),
        practice=practice_meta,
        dev=dict(
            rows_raw=len(dev),
            groups=len(dev_groups),
            labels=len(dev_all_label_counts),
            scored_rows=total,
            scored_labels=len(dev_seen_label_counts),
            seen_in_history=total,
            seen_in_history_share=total / len(dev_groups),
            unseen_in_history=dev_unseen_count,
            unseen_in_history_share=dev_unseen_count / len(dev_groups),
            commonest_share=max(dev_seen_label_counts.values()) / total,
            commonest_share_all_groups=max(dev_all_label_counts.values()) / len(dev_groups),
        ),
        answerers=answerer_stats,
        shared_misses=dict(
            count=shared_misses,
            total=total,
            share=shared_misses / total,
        ),
        best_answerer=best_name,
        paired_best_vs_vote4=dict(
            best_answerer=best_name,
            **paired_best,
            total=total,
            best_minus_vote4=(best_right - right['bm25_vote4']) / total,
        ),
        seen_not_in_top4=dict(
            count=seen_not_in_top4,
            total=total,
            share=seen_not_in_top4 / total,
            share_of_all_dev_groups=seen_not_in_top4 / len(dev_groups),
        ),
        near_copies=dict(
            threshold=0.8,
            count=near_copies_scored,
            total=total,
            share=near_copies_scored / total,
            all_dev_groups_count=near_copies_all_groups,
            all_dev_groups_total=len(dev_groups),
            all_dev_groups_share=near_copies_all_groups / len(dev_groups),
        ),
        shuffles=dict(
            count=shuffles,
            seed=SHUFFLE_SEED,
            real_lead=real_lead,
            leads=shuffle_leads,
            max_shuffle_lead=max(shuffle_leads) if shuffle_leads else None,
            exceeded_or_tied_count=exceeded_or_tied,
            real_beats_all_shuffles=beats_all_shuffles,
        ),
        gate_2=dict(
            best_answerer=best_name,
            best_rate=best_right / total,
            commonest_rate=commonest_right / total,
            best_minus_commonest=real_lead,
            row_5_best_at_most_two_thirds=row5_pass,
            row_6_at_least_200_scored=row6_n_ok,
            row_6_best_beats_commonest_by_10pp=row6_lead_ok,
            row_6_beats_all_shuffles=beats_all_shuffles,
            row_6_pass=(row6_n_ok and row6_lead_ok and beats_all_shuffles),
        ),
    )


def parse_args(argv=None):
    p = argparse.ArgumentParser(description='Count candidate question sources against PLAN.md.')
    p.add_argument('history', type=Path, help='HISTORY.jsonl')
    p.add_argument('dev', type=Path, help='DEV.jsonl')
    p.add_argument('--label-prefix', type=int, default=None, help='Cut each label to its first N characters.')
    p.add_argument('--shuffles', type=int, default=DEFAULT_SHUFFLES, help='History-label shuffle repeats (default: 20).')
    args = p.parse_args(argv)
    if args.label_prefix is not None:
        check(args.label_prefix >= 1, '--label-prefix must be a positive integer')
    check(args.shuffles >= 0, '--shuffles must be non-negative')
    return args


def main(argv=None):
    args = parse_args(argv)
    history_rows = load_jsonl(args.history, 'history')
    dev_rows = load_jsonl(args.dev, 'dev')
    result = count_corpus(history_rows, dev_rows, label_prefix=args.label_prefix, shuffles=args.shuffles)
    print(json.dumps(result, allow_nan=False, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
