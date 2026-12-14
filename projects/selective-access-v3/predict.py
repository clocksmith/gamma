"""Zero-parameter analytical occupancy law predicting fetched bytes and net savings
before running any workload.

For any archive (SR02/SR03 Codec 6 composed, Codec 7 flat literal, plain zstd at any
block size M, or trained-dict zstd at any block size M):
  - Build-time archive stats (ZERO query/workload execution):
      dir_bytes  = exact archive directory header length (identical across arms on a group)
      r_arm      = total payload bytes / total raw uncompressed archive bytes
      D_arm      = cold dictionary byte size (0 for plain zstd, core_size for trained-dict zstd)
      gamma_hdr  = shared header + band-table length (6 + 2 * n_bands) for Codec 6/7
      q_u        = fraction of 256-byte blocks touching shared definition byte u (1.0 in dense mode)
      q_{f,v}    = fraction of file f's blocks touching local definition byte v (1.0 in dense mode)

  - Given only a read session S = [(file, start, end), ...] over k distinct files (each one
    contiguous range) and file sizes L_f from the directory:
      B_M(S) = total distinct M-byte blocks touched
      U_M(S) = total uncompressed bytes covered by those touched M-byte blocks

      E[Base_M(S)] = dir_bytes + D_base + r_base * U_M(S) + 4 * (B_M(S) + k)

      E[Shared(B)]   = gamma_hdr + sum_u (1 - (1 - q_u)^B)
      E[Local(B, k)] = k * mean_f ( 4 * 1_{|L_f|>0} + sum_v (1 - (1 - q_{f,v})^(B / k)) )
      E[SR(S)]       = dir_bytes + r_sr * U_256(S) + 4 * (B_256(S) + k)
                       + E[Shared(B_256)] + E[Local(B_256, k)]

      E[Delta(S)]    = E[Base_M(S)] - E[SR(S)]

Zero fitted parameters across languages, block sizes, codecs, or read modes.
"""

from __future__ import annotations

from statistics import mean
from reader import Reader


def session_block_geometry(
    visits: list[tuple[str, int, int]],
    file_sizes: dict[str, int],
    block_size: int,
) -> tuple[int, int, int]:
    """Return (k_distinct_files, n_blocks, raw_bytes_covered) from directory sizes alone."""
    touched_files: set[str] = set()
    seen_blocks: set[tuple[str, int]] = set()
    raw_covered = 0
    for fn, s, e in visits:
        touched_files.add(fn)
        fsize = file_sizes[fn]
        lo = s // block_size
        hi = (e - 1) // block_size
        for bi in range(lo, hi + 1):
            key = (fn, bi)
            if key not in seen_blocks:
                seen_blocks.add(key)
                raw_covered += min(fsize, (bi + 1) * block_size) - bi * block_size
    return len(touched_files), len(seen_blocks), raw_covered


class ArchiveProfile:
    """Build-time analytical profile of a single SR03 archive (zero workload info)."""

    def __init__(self, blob: bytes, file_sizes: dict[str, int], *, dense: bool = False) -> None:
        self.dense = dense
        r0 = Reader(blob, dense=True)
        self.codec = r0.codec
        self.block = r0.block
        self.dir_bytes = r0.base
        self.core_size = r0.core_size
        self.file_sizes = dict(file_sizes)
        total_raw = sum(file_sizes.values())
        for fn, sz in file_sizes.items():
            r0.read(fn, 0, sz)
        self.payload_rate = r0.io.cost["payload"] / total_raw if total_raw else 0.0
        self.gamma_hdr = 0
        self.sh_byte_qs: list[float] = []
        self.file_loc_models: list[tuple[bool, list[float]]] = []
        self.cold_dict_bytes = 0

        if self.codec == 2:
            # Trained zstd loads full core_size dictionary on first block read
            self.cold_dict_bytes = r0.core_size
            return
        if self.codec not in (6, 7):
            return

        n_bands = blob[r0.base + 5]
        self.gamma_hdr = 6 + 2 * n_bands
        sh_lo = r0.base + self.gamma_hdr
        sh_hi = r0.base + r0.core_size
        total_blocks = sum((sz + self.block - 1) // self.block for sz in file_sizes.values())

        if dense:
            self.sh_byte_qs = [1.0] * (sh_hi - sh_lo)
            for fn in file_sizes:
                _, extra, _ = r0.files[fn]
                self.file_loc_models.append((extra > 0, [1.0] * max(0, extra - 4)))
            return

        sh_occ = [0] * (sh_hi - sh_lo)
        for fn, sz in file_sizes.items():
            _, extra, idx = r0.files[fn]
            n_fb = (sz + self.block - 1) // self.block
            loc_lo = idx - extra + 4 if extra > 0 else idx
            loc_hi = idx
            loc_occ = [0] * (loc_hi - loc_lo)
            for bi in range(n_fb):
                bs = bi * self.block
                be = min(sz, bs + self.block)
                rb = Reader(blob, dense=False)
                rb.read(fn, bs, be)
                seen = rb.io.seen
                for off_i in range(sh_hi - sh_lo):
                    if seen[sh_lo + off_i]:
                        sh_occ[off_i] += 1
                for off_i in range(loc_hi - loc_lo):
                    if seen[loc_lo + off_i]:
                        loc_occ[off_i] += 1
            self.file_loc_models.append((extra > 0, [c / n_fb for c in loc_occ]))
        self.sh_byte_qs = [c / total_blocks for c in sh_occ]

    def predict_bytes(self, visits: list[tuple[str, int, int]]) -> float:
        if self.codec == 5:
            raw_req = sum(e - s for _, s, e in visits)
            return float(self.dir_bytes + raw_req)
        k, n_blk, u_raw = session_block_geometry(visits, self.file_sizes, self.block)
        # Index bytes: 4 * (n_blocks + n_contiguous_runs), where visits has 1 run per visit
        n_runs = len(visits)
        base_cost = self.dir_bytes + self.payload_rate * u_raw + 4.0 * (n_blk + n_runs)
        if self.codec == 2:
            return base_cost + self.cold_dict_bytes
        if self.codec not in (6, 7):
            return base_cost
        if self.dense:
            e_sh = self.gamma_hdr + len(self.sh_byte_qs)
            e_loc_per_file = mean((4.0 + len(qs)) if hl else 0.0 for hl, qs in self.file_loc_models)
        else:
            e_sh = self.gamma_hdr + sum(1.0 - (1.0 - q) ** n_blk for q in self.sh_byte_qs)
            bpf = n_blk / max(1, k)
            e_loc_per_file = mean(
                ((4.0 + sum(1.0 - (1.0 - q) ** bpf for q in qs)) if hl else 0.0)
                for hl, qs in self.file_loc_models
            )
        return base_cost + e_sh + k * e_loc_per_file


class ZeroParamPredictor:
    """Convenience wrapper comparing an SR03 candidate profile against zstd baseline profiles."""

    def __init__(
        self,
        sr_blob: bytes,
        base_blobs: dict[str, bytes],
        file_sizes: dict[str, int],
        *,
        dense: bool = False,
    ) -> None:
        self.sr = ArchiveProfile(sr_blob, file_sizes, dense=dense)
        self.bases = {name: ArchiveProfile(blob, file_sizes, dense=False) for name, blob in base_blobs.items()}

    def predict_delta(self, visits: list[tuple[str, int, int]], base_name: str) -> float:
        """Predict base_bytes - sr_bytes (> 0 means SR03 saves bytes)."""
        return self.bases[base_name].predict_bytes(visits) - self.sr.predict_bytes(visits)

    def predict_best_zstd_name(self, visits_list: list[list[tuple[str, int, int]]], zstd_names: list[str]) -> str:
        """Predict which zstd block size minimizes mean bytes over a workload before executing reads."""
        return min(
            zstd_names,
            key=lambda name: mean(self.bases[name].predict_bytes(v) for v in visits_list),
        )
