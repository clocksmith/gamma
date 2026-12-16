# Four examples travel in 495 bytes

**A standard compressor packs all four demonstrations into 495 bytes, including order information and a checksum.** After unpacking, each of the 16 complete input token arrays matched its recorded [physical Doppler run](DEVICE-RESULT.md) by SHA-256. That run solved 16 of 16. No new model inference was needed. This removes a transport-size argument for a 496-byte expert edit on this particular task.

[Recount](DEMO-TABLE.md) · [Codec](demo_bytes.py) · [Token digests](receipts/packed-demo.json) · [Original inputs on the peer](receipts/device01/events.jsonl)

## Representation

The four formatted demonstration turns occupy 1,886 UTF-8 bytes including message delimiters. Store just the requests and replies, separated by seven zero bytes. Those 1,513 bytes still reproduce the original message content. The ordinary message template is common runtime code.

Enumerate 24 orders of the requests times 24 orders of the replies, both group orders, and raw DEFLATE at levels four and nine. Use the shortest byte string, breaking ties by header and body. This offline choice was made on training strings only. It changes storage order, never prompt order. In the winning record the 455-byte compressed stream has an eight-byte header with format, permutations, group order and level, and a 32-byte SHA-256 digest. No task-specific dictionary or separate address file. The decoder verifies the header and checksum and restores each group independently. Two local runs spent 35.9 and 37.0 milliseconds on the packing search alone.

Compression saves network or disk bytes. After expansion the model still sees 430 additional tokens per request. The compressor, message formatting, tokenizer, expansion buffers, prompt prefill and retained context are separate costs. Cached prompts may avoid some of those costs. Arm times in the existing physical trace used cold requests on a shared device and cannot establish the advantage of an edit over a warm control.

## Reproduce

This is an exploratory ordinary control, added after the [496-byte encoding](BITS.md) was frozen. With the open training exports, original tokenizer and same private input file used to prepare the physical trace, run python3 -B demo_bytes.py ST14_DATA TOKENIZER DEVICE_INPUTS. Verify the published digest using zlib 1.2.12. Different compressors can generate different streams. The receipt was identical across two processes. Changing one bit in each of the 495 byte positions was detected. No public artifact contains the encoded examples themselves.

The archival check, python3 -B demo_report.py, requires only the hash receipt and original GPU log. It compares the reconstructed digests with all sixteen device prompts and checks their length increments. Re-encoding requires the three inputs above.
