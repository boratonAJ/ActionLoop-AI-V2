"""Read-only CPU/embedding smoke test. Does not print credentials or call providers.

Basic CPU check:
    python scripts/check_compute_runtime.py --require-cpu
Offline installed-model check:
    python scripts/check_compute_runtime.py --require-cpu --semantic

The semantic option checks execution and vector shape, NOT retrieval relevance,
authorization, PostgreSQL behavior, application acceptance, or production readiness.
"""
from __future__ import annotations

import argparse
import importlib.metadata as metadata
import json
import math
import os
import platform
import re
import sys
from pathlib import Path
from typing import Any


def gpu_packages() -> list[str]:
    """List installed NVIDIA CUDA packages; do not alter the environment."""
    packages: list[str] = []
    for distribution in metadata.distributions():
        name = distribution.metadata.get("Name", "")
        normalized = re.sub(r"[-_.]+", "-", name).lower()
        if normalized.startswith("nvidia-"):
            packages.append(f"{name}=={distribution.version}")
    return sorted(packages)


def finite_memory_limit() -> int | None:
    """Return a finite Linux cgroup memory limit when readable, in bytes."""
    for filename in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            value = Path(filename).read_text(encoding="utf-8").strip()
            if value != "max" and 0 < int(value) < 2**60:
                return int(value)
        except (OSError, ValueError):
            pass
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-cpu", action="store_true")
    parser.add_argument("--expected-torch")
    parser.add_argument("--check-semantic-import", action="store_true")
    parser.add_argument("--semantic", action="store_true", help="Load the installed local model and encode two fictional test texts.")
    parser.add_argument("--model-path", default=os.getenv("EMBEDDING_MODEL_PATH", "/app/models/embedding"))
    args = parser.parse_args(argv)
    report: dict[str, Any] = {
        "status": "FAIL",
        "python": platform.python_version(),
        "operating_system": platform.system(),
        "architecture": platform.machine(),
        "visible_logical_cpus": os.cpu_count(),
        "cgroup_memory_limit_bytes": finite_memory_limit(),
        "thread_settings": {key: os.getenv(key) for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")},
        "scope": "Compute smoke test only; not retrieval quality or production acceptance.",
    }
    try:
        import torch

        report.update({
            "torch_version": torch.__version__,
            "compiled_cuda": torch.version.cuda,
            "compiled_rocm": getattr(torch.version, "hip", None),
            "cuda_available": torch.cuda.is_available(),
            "torch_cpu_threads": torch.get_num_threads(),
            "installed_nvidia_packages": gpu_packages(),
        })
        if args.expected_torch and torch.__version__ != args.expected_torch:
            raise RuntimeError(f"Expected torch {args.expected_torch}, found {torch.__version__}.")
        if args.require_cpu:
            if torch.version.cuda is not None or getattr(torch.version, "hip", None) is not None:
                raise RuntimeError("This installation contains a GPU build; the CPU profile requires a CPU-only build.")
            if report["installed_nvidia_packages"]:
                raise RuntimeError("Unexpected NVIDIA packages remain in the CPU profile. Rebuild the clean CPU image.")
        with torch.inference_mode():
            a = torch.tensor([[1.0, 2.0], [3.0, 4.0]], device="cpu")
            b = a @ a.T
            expected = torch.tensor([[5.0, 11.0], [11.0, 25.0]], device="cpu")
            if not torch.allclose(b, expected):
                raise RuntimeError("CPU matrix calculation did not match the expected result.")
        report["cpu_calculation"] = "PASS"

        if args.check_semantic_import or args.semantic:
            from sentence_transformers import SentenceTransformer
            report["sentence_transformers_version"] = metadata.version("sentence-transformers")
            report["semantic_import"] = "PASS"
        if args.semantic:
            path = Path(args.model_path)
            if not path.is_dir():
                raise RuntimeError("Local model directory is missing. Run the existing model-download service first.")
            # Match the existing application's CPU-only local loading behavior.
            model = SentenceTransformer(str(path), device="cpu", local_files_only=True, trust_remote_code=False)
            if model.get_sentence_embedding_dimension() != 384:
                raise RuntimeError("The installed model must produce 384-dimensional embeddings.")
            vectors = model.encode(
                ["Workload and scheduling concerns", "Employees have too much work"],
                normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True,
            )
            if tuple(vectors.shape) != (2, 384):
                raise RuntimeError(f"Unexpected embedding shape: {vectors.shape}")
            if not all(math.isfinite(float(v)) for row in vectors for v in row):
                raise RuntimeError("Model generated non-finite embeddings.")
            if not all(abs(sum(float(v)**2 for v in row) - 1.0) < 1e-4 for row in vectors):
                raise RuntimeError("Model vectors are not normalized.")
            report.update({"semantic_encode": "PASS", "semantic_shape": [2, 384], "semantic_device": str(model.device)})
        report["status"] = "PASS"
    except Exception as exc:
        report["error_type"] = type(exc).__name__
        report["error"] = str(exc)
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
