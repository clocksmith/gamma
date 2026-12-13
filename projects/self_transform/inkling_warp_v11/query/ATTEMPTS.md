# Projection reader

The first single-tensor run at 7fab08be4 stopped before reading the query matrix. The new reader expected the same single-shard layout as the output matrix. Queries occupy 8,260,192 bytes in shard 27 and 5,895,584 bytes in shard 28. The empty output and [diagnostic](first.txt) preceded any quantization, attention computation or training. The second reader joins the ordered spans and requires exact lengths. Nothing about the paired program, solver or acceptance checks changed.
