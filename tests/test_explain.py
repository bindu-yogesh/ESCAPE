"""Unit tests for core/explain.py."""

from __future__ import annotations

from core.explain import build_explanation
from core.simulate import SIM_STATE


def test_all_five_bottleneck_explanations() -> None:
    """Every bottleneck template produces populated title, text, concept, analogy, and lesson."""
    snap = SIM_STATE.scan("memory_bound")
    expected_concepts = {
        "memory-bound": "Virtual memory and paging",
        "cpu-bound": "Process scheduling and priority",
        "startup-bloat": "Startup and boot load",
        "io-bound": "Disk I/O and thrashing",
        "healthy": "Healthy system",
    }
    for bn, concept in expected_concepts.items():
        exp = build_explanation(snap, bn)
        assert exp.concept == concept
        assert len(exp.title) > 5
        assert len(exp.text) > 10
        assert len(exp.analogy) > 10
        assert len(exp.lesson) > 20
