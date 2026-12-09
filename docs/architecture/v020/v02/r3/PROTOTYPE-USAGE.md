# R3 first CPU prototypes

The modules are callable from Python with NumPy; run from pipelines/music-analysis:

```sh
python -m unittest -v music_algorithms.test_vocal_r3_research_controls
```

```python
from music_algorithms.vocal_source_filter import describe
from music_algorithms.vocal_phase_advance import refine
# mono float PCM at 16 kHz; 2048 or 2304 samples respectively
cepstral = describe(pcm[:2048])
phase = refine(pcm[:2304], candidate_hz=220.0)
```

None indicates absent evidence; ValueError for invalid geometry. Phase advance requires a supplied near-bin hypothesis, reports local frequency and bin power fraction, does not select F0. Real cepstrum reports normalized envelope, not identity/formants. Both need independent reference and paired baseline evaluation before adoption. The 36 known-answer frequency cases and 4 envelope controls ran on exact tested source commit in PROTOTYPE-RESULT.json; runner details are preserved in the durable Gateway job and local receipt. No real song or paper-model reproduction claimed. Future evaluation must be repository-versioned, executable and pinned, not only command history. No external model artifacts fetched.
