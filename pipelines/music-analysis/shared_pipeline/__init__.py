"""Shared CPU pipeline candidate (v0.2.0 A2 R9, #208).

Bounded, explicit, opt-in alternative to the three CPU measurement stages of
the default producer. The default producer (unified.py, features.py,
acoustic.py, SHA256SUMS) is not modified and remains the production path.
Nothing here writes to the producer's observation database or falls back to it.

    SourceSnapshot -> DecodeContext -> SharedFeatureContext
        -> AcousticAnalysis / HarmonyAnalysis / ProductionAnalysis
        -> ValidatedObservation -> AtomicStagePublication
"""
import pathlib,sys
_PIPELINE=str(pathlib.Path(__file__).resolve().parent.parent)   # pinned producer directory
if _PIPELINE not in sys.path:sys.path.insert(0,_PIPELINE)
