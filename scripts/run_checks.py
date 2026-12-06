"""Run the required checks in order and preserve their complete output."""

import argparse
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import platform
import re
import shlex
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = (
    "black",
    "flake8",
    "flake8-cognitive-complexity",
    "cognitive_complexity",
    "pyrefly",
    "vulture",
    "bandit",
    "pytest",
    "requests",
    "javaobj-py3",
    "types-requests",
)


@dataclass(frozen=True)
class Check:
    name: str
    arguments: list[str]

    @property
    def command(self) -> str:
        return shlex.join(["python", *self.arguments])


@dataclass
class Result:
    name: str
    command: str
    exit_code: int
    elapsed_seconds: float
    log: str
    output: str


def build_plan() -> list[Check]:
    format_paths = ["src", "tests", "scripts"]
    whitelist_paths = []
    if (ROOT / "vulture_whitelist.py").is_file():
        format_paths.append("vulture_whitelist.py")
        whitelist_paths.append("vulture_whitelist.py")
    return [
        Check("black", ["-m", "black", "--check", "--diff", *format_paths]),
        Check("flake8", ["-m", "flake8", "src", "--extend-ignore=CCR001"]),
        Check(
            "cognitive-complexity",
            [
                "-m",
                "flake8",
                "src",
                "--max-cognitive-complexity=7",
                "--select=CCR001",
            ],
        ),
        Check(
            "pyrefly",
            [
                "-m",
                "pyrefly",
                "check",
                "--config",
                "pyrefly.toml",
                "--python-interpreter-path",
                sys.executable,
            ],
        ),
        Check("vulture", ["-m", "vulture", "src", *whitelist_paths]),
        Check("bandit", ["-m", "bandit", "-r", "src"]),
        Check("pytest", ["-m", "pytest", "-q"]),
        Check("vulture-tests", ["-m", "vulture", "src", "tests", *whitelist_paths]),
        Check("bandit-tests", ["-m", "bandit", "-r", "tests", "-s", "B101,B105"]),
    ]


def package_versions() -> dict[str, str]:
    installed = {}
    for package in PACKAGES:
        try:
            installed[package] = version(package)
        except PackageNotFoundError:
            installed[package] = "not installed"
    return installed


def run_check(check: Check, position: int, output_dir: Path) -> Result:
    environment = os.environ.copy()
    environment["PYTHONIOENCODING"] = "utf-8"
    environment["NO_COLOR"] = "1"
    environment["PYREFLY_COLOR"] = "never"
    environment["BLACK_NUM_WORKERS"] = "1"
    started = time.monotonic()
    try:
        completed = subprocess.run(
            [sys.executable, *check.arguments],
            cwd=ROOT,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
            timeout=600,
            check=False,
        )
        exit_code, output = completed.returncode, completed.stdout
    except subprocess.TimeoutExpired as error:
        partial = error.stdout or b""
        output = partial.decode("utf-8", errors="replace")
        output += "\nCheck exceeded the 600 second timeout.\n"
        exit_code = 124
    except OSError as error:
        output = f"Unable to start the check: {error}\n"
        exit_code = 127
    elapsed = round(time.monotonic() - started, 3)
    log = f"{position:02d}_{check.name}.log"
    (output_dir / log).write_text(
        f"Command: {check.command}\n"
        f"Exit code: {exit_code}\n"
        f"Elapsed seconds: {elapsed:.3f}\n\n{output}",
        encoding="utf-8",
    )
    return Result(check.name, check.command, exit_code, elapsed, log, output)


def fenced(text: str) -> str:
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}text\n{text.rstrip()}\n{fence}\n"


def write_report(
    plan: list[Check],
    results: list[Result],
    output_dir: Path,
    metadata: dict[str, object],
) -> None:
    success = len(results) == len(plan) and all(r.exit_code == 0 for r in results)
    summary = {**metadata, "success": success, "checks": [asdict(r) for r in results]}
    (output_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# Результаты проверок ДЗ6",
        "",
        f"Время UTC: {metadata['started_utc']}",
        f"Python: {metadata['python']}",
        f"Среда: {metadata['environment']}",
        "Все шаги прошли." if success else "Проверки не завершены успешно.",
        "",
        "Полный вывод каждого шага приведён в сворачиваемых разделах ниже "
        "и в журналах по ссылкам. "
        "Данные запуска и версии также сохранены в [summary.json](summary.json).",
        "",
        "| № | Проверка и журнал | Код возврата | Время, с |",
        "|---|---|---:|---:|",
    ]
    completed = {result.name: result for result in results}
    for number, check in enumerate(plan, 1):
        result = completed.get(check.name)
        if result is None:
            lines.append(f"| {number} | {check.name} | не запускалась | |")
        else:
            lines.append(
                f"| {number} | [{check.name}]({result.log}) | {result.exit_code} | "
                f"{result.elapsed_seconds:.3f} |"
            )
    pytest_result = completed.get("pytest")
    if pytest_result is not None and pytest_result.exit_code == 0:
        test_summary = next(
            (
                line.strip()
                for line in reversed(pytest_result.output.splitlines())
                if line.strip()
            ),
            "",
        )
        if test_summary:
            lines.extend(["", f"Тесты: {test_summary}"])
    lines.extend(
        [
            "",
            "## Команды по порядку",
            "",
            fenced("\n".join(check.command for check in plan)),
            "## Исключения",
            "",
            "Vulture использует адресный whitelist. В Bandit только для tests "
            "исключены B101 и B105, это assert pytest и фиктивные пароли. "
            "В src эти правила включены, уровни замечаний не фильтруются. "
            "Все исключения, включая точечные nosec для процессов, "
            "объяснены в ANALYSIS.txt.",
            "",
            "## Версии зависимостей",
            "",
            "; ".join(f"{name} {value}" for name, value in metadata["versions"].items())
            + ".",
        ]
    )
    if metadata["environment"] == "GitHub Actions":
        lines.extend(
            [
                "## GitHub Actions",
                "",
                f"Репозиторий: {metadata['repository']}",
                f"Коммит: {metadata['commit']}",
                f"Запуск: {metadata['run_url']}",
                "",
            ]
        )
    lines.extend(["", "## Полный вывод проверок", ""])
    for result in results:
        lines.extend(
            [
                "<details>",
                f"<summary>{result.name}, код {result.exit_code}</summary>",
                "",
                fenced(result.output),
                "</details>",
                "",
            ]
        )
    (output_dir / "factual.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", default="reports", help="report directory in project"
    )
    arguments = parser.parse_args()
    output_dir = (ROOT / arguments.output).resolve()
    if not output_dir.is_relative_to(ROOT):
        parser.error("output must be inside the project directory")
    output_dir.mkdir(parents=True, exist_ok=True)
    repository = os.getenv("GITHUB_REPOSITORY", "")
    run_id = os.getenv("GITHUB_RUN_ID", "")
    metadata: dict[str, object] = {
        "started_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "environment": "GitHub Actions" if os.getenv("GITHUB_ACTIONS") else "local",
        "versions": package_versions(),
        "repository": repository,
        "commit": os.getenv("GITHUB_SHA", ""),
        "run_url": (
            f"https://github.com/{repository}/actions/runs/{run_id}"
            if repository and run_id
            else ""
        ),
    }
    plan, results = build_plan(), []
    for position, check in enumerate(plan, 1):
        print(f"[{position}/{len(plan)}] {check.command}", flush=True)
        result = run_check(check, position, output_dir)
        results.append(result)
        write_report(plan, results, output_dir, metadata)
        print(result.output, end="" if result.output.endswith("\n") else "\n")
        if result.exit_code != 0:
            return result.exit_code
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
