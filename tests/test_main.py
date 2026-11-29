import os
import subprocess
import sys


def test_roda_como_python_m_sonda() -> None:
    # Alternativa ao sonda.cmd do Poetry, que quebra com o "í" de Indizível no caminho
    # quando o terminal não está na página de código UTF-8.
    resultado = subprocess.run(
        [sys.executable, "-m", "sonda", "--help"],
        capture_output=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        check=False,
    )
    assert resultado.returncode == 0, resultado.stderr
    assert "outliers" in resultado.stdout
