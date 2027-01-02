"""One extra mixer vote from a case-, digit- and separator-folded suffix."""
from hashlib import sha256
from pathlib import Path
import sys

PIN = "c87eac2a8a699b5cb570a28845528ffc86711ece6aca9f50ed6ddd706dc3f69d"


def variant(data):
    if sha256(data).hexdigest() != PIN:
        raise ValueError("expected the assembled WWX hybrid revision 41")
    code = data.decode()
    edits = [
        ("REVISION 41U", "REVISION 73U"),
        ("NCTX * 3 + 6", "NCTX * 3 + 7"),
        ("int expected;", """int expected, folded;
    uint32_t *fold_pos;
    uint64_t suffix;"""),
        ("m->wrt = wrt;", """m->wrt = wrt;
    m->folded = -1;
    m->fold_pos = zeroed((1U << 22) * sizeof(uint32_t));"""),
        ("free(m->seen_long);", "free(m->fold_pos); free(m->seen_long);"),
        ("    *x = 256;", """    *x++ = 256;
    *x = 0;
    if (m->folded >= 0 && (((uint32_t)m->folded | 256U) >> (8U - bit)) == c0)
        *x = ((m->folded >> (7U - bit)) & 1) ? 768 : -768;"""),
        ("    match_find(m);", """    match_find(m);
    // Normalize for lookup only. Copy the historical byte unchanged.
    uint32_t f = c;
    if (f >= 'A' && f <= 'Z') f += 32;
    else if (f >= '0' && f <= '9') f = '0';
    else if (f == '_') f = ' ';
    m->suffix = (m->suffix << 8) | f;
    if (m->pos >= 8) {
        uint32_t slot = hash2((uint32_t)m->suffix, (uint32_t)(m->suffix >> 32)) & 0x3FFFFFU;
        uint32_t prev = m->fold_pos[slot];
        m->fold_pos[slot] = (uint32_t)m->pos;
        m->folded = prev && !m->match_len ? m->buf[prev] : -1;
    }"""),
    ]
    for a, b in edits:
        if code.count(a) != 1:
            raise ValueError(a)
        code = code.replace(a, b)
    return code.encode()


if __name__ == "__main__":
    with Path(sys.argv[2]).open("xb") as out:
        out.write(variant(Path(sys.argv[1]).read_bytes()))
