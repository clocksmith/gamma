"""Keep multi-shard packed experts file-backed, with automatic unlink on open."""
from pathlib import Path
s=Path('model.py').read_text()
p=s.index('exec(compile(')
s=s[:p]+'''import tempfile
src=src.replace("            w = buf.view(dtype)", """
            if dtype is t.uint8 and len(meta.get('spans',[meta]))>1:
                # Only the current packed tensor exists in anonymous memory.
                # This anonymous temp file is closed once mapped.
                with tempfile.TemporaryFile(dir='.') as f:
                    assert f.write(memoryview(buf.numpy()))==buf.numel()
                    f.flush()
                    buf=t.from_file('/proc/self/fd/'+str(f.fileno()),shared=False,size=buf.numel(),dtype=t.uint8)
                    self.mapped+=buf.numel()
                del target
            w = buf.view(dtype)""")
''' +s[p:]
Path('model.py').write_text(s)
