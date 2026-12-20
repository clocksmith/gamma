"""Run the adapter's repeated blocks on chosen passes only. The first and last six blocks keep it on, as in adapter 7's own pass study.

`mask` such as '110' means on, on, off for the three passes through blocks 6 to 17. All three passes always run.
"""
import torch

import adapter
import passes

CORE = range(6, 18)


class Switched(passes.Folded):
    """Every block reads its weights from self.layers[i], so the right set goes in just before the block runs."""
    stock = loaded = None
    mask = '111'

    def switch(self, pairs, mask):
        if len(mask) != self.passes or set(mask) - {'0', '1'}:
            raise ValueError('mask ' + mask)
        self.stock, self.mask = [dict(x) for x in self.layers], mask
        with adapter.Installed(self.layers, pairs):
            self.loaded = [dict(x) for x in self.layers]

    def clear(self):
        self.layers = self.stock or self.layers
        self.stock = self.loaded = None

    def pinned(self, ids):
        """The pinned reader has no passes to switch, and Folded.pinned leaves a plain Folded behind. Put this class back."""
        if self.loaded:
            raise ValueError('clear the switch before the parity check')
        kind = type(self)
        try:
            return super().pinned(ids)
        finally:
            self.__class__ = kind

    def block(self, i, *rest):
        if self.loaded:
            if i == 0:
                self.trip, self.visits = -1, []
                self.layers = list(self.loaded)
            if i == CORE.start:
                self.trip += 1
            if i in CORE:
                self.layers[i] = (self.loaded if self.mask[self.trip] == '1' else self.stock)[i]
                self.visits.append(self.mask[self.trip])
        return super().block(i, *rest)


def cached(model, pairs, mask, texts, tail=6):
    """One mask, read whole and then token by token with a fresh cache. Each read must visit the 12 repeated blocks once a pass."""
    from incremental import Cache
    want_visits = [m for m in mask for _ in CORE]

    def read(ids, cache=None):
        h = model.read(ids, cache)
        if model.visits != want_visits:
            raise ValueError(f'visits under {mask}')
        return h

    model.switch(pairs, mask)
    try:
        worst = 0.
        for ids in texts:
            whole, cache = read(ids), Cache(1, len(ids) + 1)
            cache.prefill(0, len(ids) - tail)
            steps = [read(ids[:-tail], cache)]
            for token in ids[-tail:]:
                cache.step([0])
                steps.append(read([token], cache))
            got = torch.cat(steps)
            worst = max(worst, float((got - whole).abs().max()))
            if worst >= 1e-2 or model.top(got[-tail:]) != model.top(whole[-tail:]):
                raise ValueError(f'cached reads differ under {mask}: {worst}')
    finally:
        model.clear()
    return worst


def verify(model, pairs, texts):
    """On the real model: all passes on is the plain adapter, all off is its outer blocks alone, and clearing leaves stock. Exact."""
    def read():
        return [model.read(ids) for ids in texts]

    def same(a, b):
        return all(bool((x == y).all()) for x, y in zip(a, b, strict=True))

    stock = read()
    with adapter.Installed(model.layers, pairs):
        full = read()
    with adapter.Installed(model.layers, pairs, lambda block, site: block not in CORE):
        outer = read()
    got = {}
    for mask in ('1' * model.passes, '0' * model.passes):
        model.switch(pairs, mask)
        try:
            got[mask] = read()
        finally:
            model.clear()
    result = dict(kind=type(model) is Switched, full=same(got['1' * model.passes], full), outer=same(got['0' * model.passes], outer),
                  cleared=same(read(), stock), differs=not same(full, outer) and not same(full, stock))
    if not all(result.values()):
        raise ValueError(f'pass switch {result}')
    return result
