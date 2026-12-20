"""Run the adapter's repeated blocks on chosen passes only. The first and last six blocks keep it on, as in adapter 7's own pass study.

`mask` such as '110' means on, on, off for the three passes through blocks 6 to 17. All three passes always run.
"""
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

    def block(self, i, *rest):
        if self.loaded:
            if i == 0:
                self.trip = -1
                self.layers = list(self.loaded)
            if i == CORE.start:
                self.trip += 1
            if i in CORE:
                self.layers[i] = (self.loaded if self.mask[self.trip] == '1' else self.stock)[i]
        return super().block(i, *rest)
