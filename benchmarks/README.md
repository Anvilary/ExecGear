# Offline benchmarks

Run from the checkout with Python 3.10+ and Linux pidfds:

```bash
python benchmarks/measure.py --trials 3
python benchmarks/measure.py --trials 3 --cases build backup deploy data
```

The default cases are a short command, paced output and a deliberate failure. The optional local workloads require `cc` and `make` for the C build and enough temporary disk space for backup and SQLite fixtures. The deployment fixture is synthetic and local only. All three modes must produce equivalent combined output and the expected exit status. Rotating mode order reduces, but does not eliminate, cache/order effects.

One-second wait expirations model a naive yielding host. They are not actual inference requests. The direct blocking baseline already has zero intermediate model returns. No provider, user transcript, credential store or production agent profile is accessed. See [Benchmark evidence](../docs/benchmarks.md).
