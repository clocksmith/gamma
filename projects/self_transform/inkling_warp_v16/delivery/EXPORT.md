# What moves between peers

**All twenty jobs from the physical AMD worker fit in 334,307 bytes of inert data.** The packed, uncompressed local ZIP is 336,209 bytes. The per-file size ranges from 16,567 to 16,837 bytes. That includes the example history, the two small corrections and framing. The independent JSON approval records take another 6,182 bytes. The recipient also needs the matching runtime, tokenizer, model, task definitions and conversation. The file does not grant access or carry any executable code. It is not a standalone model.

[Source measurement](../branch/RESULT.md) · [Transfer plan](PLAN.md) · [Practice build](BUILD.md) · [Practice manifest](smoke.sha256) · [Full manifest](full.sha256)

The independent Python reader verified every frame, header, label and component digest against the physical AMD source. With the original stored model observations the recipient scheduler reproduced all 160 subsequent decisions and 20 repeats. It reopened each check individually. The test rejected changed bytes, a different job, an absent approval and a different conversation. This checks the data path with stored inputs. It cannot predict agreement on a different machine.

Use the [build instructions](BUILD.md) with the full AMD worker, verified private source files and `full.sha256`. The files contain demonstration text in token form and compressed observations. Keep the files private even though the study items are fictional. The aggregate local archive is a convenient transport. The guarded receiver loads the individual files and independently checks its approved manifest.

```sh
python3 -B delivery/package_local.py "$NEW" "$ARCHIVE"
shasum -a 256 "$ARCHIVE"
```

Expected SHA-256 for this export is `e456e36b1829e8a6ecd0940377281f48ff9e2395767a2f0337e2d3287bbbb43b`. For device evidence use [the receiving checker](check.py) after actual receipt. Record cold preparation, original feedback collection, transfer and all reconstruction costs separately. No service is changed. No previous reserve is used.
