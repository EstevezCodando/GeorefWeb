"""Testes de contrato para o sistema de AI Matching (app.core.ai_matching).

Anteriormente cobria o módulo legado `app.core.ai_matchers` (removido).
Agora valida os equivalentes funcionais no sistema de produção.
"""
from __future__ import annotations

import numpy as np
import pytest

from app.core.ai_matching.contracts import AIMatchingInput, AIMatchingOutput
from app.core.ai_matching.fake import FakeAIMatcher
from app.core.ai_matching.install_check import check_ai_matchers
from app.core.ai_matching.registry import AIMatcherRegistry, build_default_ai_registry
from app.core.benchmark.matchers import BenchmarkItem, run_rootsift_baseline
from app.core.search.index import PatchInput
from app.domain.geometry import Bounds


def _minimal_patch() -> PatchInput:
    return PatchInput(
        patch_id="test-patch-001",
        image=np.zeros((64, 64, 3), dtype=np.uint8),
        bounds=Bounds(minx=0.0, miny=0.0, maxx=1.0, maxy=1.0, crs="EPSG:3857"),
        zoom=12,
    )


def _minimal_input(*, mode_hint: str = "success") -> AIMatchingInput:
    return AIMatchingInput(
        source_image=np.zeros((64, 64, 3), dtype=np.uint8),
        reference_image=np.zeros((64, 64, 3), dtype=np.uint8),
        patch=_minimal_patch(),
        image_index=0,
        candidate_rank=0,
        source_asset_uri="upload://test.jpg",
        classical_attempt=None,
        max_image_side=512,
        max_matches=32,
        device="cpu",
    )


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

def test_default_registry_lists_known_matchers() -> None:
    """O registry padrão deve registrar os 4 matchers conhecidos."""
    registry = build_default_ai_registry()
    assert isinstance(registry, AIMatcherRegistry)
    names = registry.names()
    assert "lightglue" in names
    assert "efficientloftr" in names
    assert "matchanything" in names
    assert "fake_ai" in names


def test_default_registry_get_returns_matcher_by_name() -> None:
    registry = build_default_ai_registry()
    matcher = registry.get("fake_ai")
    assert matcher is not None
    assert matcher.name == "fake_ai"


def test_default_registry_get_unknown_returns_none() -> None:
    registry = build_default_ai_registry()
    assert registry.get("nonexistent_matcher") is None


# ---------------------------------------------------------------------------
# FakeAIMatcher — substitui a injeção de TranslationModel do sistema legado
# ---------------------------------------------------------------------------

def test_fake_ai_matcher_success_mode_returns_candidates() -> None:
    """FakeAIMatcher(mode='success') deve produzir candidatos determinísticos."""
    matcher = FakeAIMatcher(mode="success")
    assert matcher.is_available() is True
    output = matcher.match(_minimal_input())
    assert isinstance(output, AIMatchingOutput)
    assert output.status == "succeeded"
    assert len(output.candidates) > 0
    assert output.matcher_name == "fake_ai"
    assert output.production_safe is False  # fake nunca é production_safe


def test_fake_ai_matcher_failure_mode_reports_failure() -> None:
    matcher = FakeAIMatcher(mode="failure")
    output = matcher.match(_minimal_input())
    assert output.status == "failed"
    assert output.error_message is not None


def test_fake_ai_matcher_unavailable_mode() -> None:
    matcher = FakeAIMatcher(mode="unavailable")
    assert matcher.is_available() is False
    output = matcher.match(_minimal_input())
    assert output.status == "ai_unavailable"
    assert len(output.candidates) == 0


def test_fake_ai_matcher_output_is_serializable() -> None:
    matcher = FakeAIMatcher(mode="success")
    output = matcher.match(_minimal_input())
    payload = output.to_json()
    assert payload["matcher_name"] == "fake_ai"
    assert payload["status"] == "succeeded"
    assert isinstance(payload["raw_match_count"], int)
    assert isinstance(payload["confidence_stats"], dict)


def test_fake_ai_matcher_timeout_mode() -> None:
    matcher = FakeAIMatcher(mode="timeout")
    output = matcher.match(_minimal_input())
    assert output.status == "timeout"
    assert len(output.candidates) == 0


def test_fake_ai_output_respects_max_matches() -> None:
    matcher = FakeAIMatcher(mode="success")
    limited = AIMatchingInput(
        source_image=np.zeros((64, 64, 3), dtype=np.uint8),
        reference_image=np.zeros((64, 64, 3), dtype=np.uint8),
        patch=_minimal_patch(),
        image_index=0,
        candidate_rank=0,
        source_asset_uri=None,
        classical_attempt=None,
        max_image_side=512,
        max_matches=5,
        device="cpu",
    )
    output = matcher.match(limited)
    assert len(output.candidates) <= 5


# ---------------------------------------------------------------------------
# Install check — substitui check_ai_installation() do sistema legado
# ---------------------------------------------------------------------------

def test_check_ai_matchers_returns_install_report() -> None:
    """check_ai_matchers() deve retornar relatório com ao menos 3 matchers listados."""
    report = check_ai_matchers()
    assert report is not None
    payload = report.to_json()
    assert isinstance(payload, dict)
    matcher_names = [m["name"] for m in payload.get("matchers", [])]
    assert len(matcher_names) >= 3


def test_check_ai_matchers_report_is_serializable() -> None:
    report = check_ai_matchers()
    payload = report.to_json()
    import json
    dumped = json.dumps(payload, ensure_ascii=False)
    assert len(dumped) > 0


# ---------------------------------------------------------------------------
# Benchmark — mantém apenas rootsift (sem dependência do sistema legado)
# ---------------------------------------------------------------------------

def test_benchmark_rootsift_baseline_runs_on_synthetic_images() -> None:
    """O baseline RootSIFT deve executar sem erros em imagens sintéticas."""
    source = np.zeros((96, 96, 3), dtype=np.uint8)
    target = np.zeros((96, 96, 3), dtype=np.uint8)
    source[20:70, 20:70] = 200
    target[25:75, 25:75] = 200
    item = BenchmarkItem(name="synthetic_flat", source_image=source, target_image=target)
    result = run_rootsift_baseline(item)
    assert result.method == "rootsift_flann"
    assert result.elapsed_seconds >= 0
    assert result.match_count >= 0


# ---------------------------------------------------------------------------
# Guardrail: sem fallback aleatório no pacote ai_matching
# ---------------------------------------------------------------------------

def test_no_random_or_synthetic_fallback_in_ai_matching_sources() -> None:
    """Nenhum arquivo do pacote ai_matching deve conter fallback aleatório ou sintético."""
    from pathlib import Path
    package_dir = Path("app/core/ai_matching")
    forbidden = ("np.random", "random.", "grid fallback", "fallback aleatório")
    # fake.py é explicitamente permitido — é o matcher sintético intencional
    offenders: list[str] = []
    for path in package_dir.glob("*.py"):
        if path.name == "fake.py":
            continue
        text = path.read_text(encoding="utf-8")
        for token in forbidden:
            if token in text:
                offenders.append(f"{path}:{token}")
    assert offenders == []


@pytest.mark.gpu
@pytest.mark.slow
def test_gpu_model_loading_is_optional_and_skipped_by_default() -> None:
    pytest.skip("Teste reservado para runner GPU com adaptadores reais instalados.")
