"""Интеграционные тесты: main.py в отдельном процессе (subprocess).

Проверяют CLI (аргументы, stdin/stdout/stderr, коды возврата, файлы),
не отдельные функции. Запуск: python test_integration.py
"""

import json
import os
import subprocess
import sys
import tempfile

PROJECT = os.path.dirname(os.path.abspath(__file__))
MAIN = os.path.join(PROJECT, "main.py")


def run_cli(args, stdin_text=None, cwd=None):
    """Запуск main.py отдельным процессом; stdout/stderr — раздельно."""
    cmd = [sys.executable, MAIN] + args
    return subprocess.run(
        cmd, input=stdin_text, capture_output=True, text=True,
        cwd=cwd or PROJECT, timeout=30,
    )


results = []


def check(name, fn):
    try:
        fn()
        results.append((name, True, ""))
    except AssertionError as exc:
        results.append((name, False, f"assert: {exc}"))
    except Exception as exc:
        results.append((name, False, f"{type(exc).__name__}: {exc}"))


def i01_help():
    """--help: код 0, usage в stdout, файлы не создаются."""
    with tempfile.TemporaryDirectory() as td:
        # Arrange: пустой temp-каталог как cwd
        # Act
        r = run_cli(["--help"], cwd=td)
        # Assert
        assert r.returncode == 0
        assert "--demo" in r.stdout
        assert not os.path.exists(os.path.join(td, "shipments.json"))
        assert not os.path.exists(os.path.join(td, "dicts.json"))


def i02_demo_creates_file():
    """--demo: код 0, создаёт shipments.json с 5 записями."""
    with tempfile.TemporaryDirectory() as td:
        # Arrange: temp cwd, файлов нет
        # Act
        r = run_cli(["--demo"], stdin_text="q\n", cwd=td)
        # Assert
        assert r.returncode == 0
        path = os.path.join(td, "shipments.json")
        assert os.path.exists(path)
        with open(path, encoding="utf-8") as fh:
            assert len(json.load(fh)) == 5


def i03_demo_idempotent():
    """--demo дважды: всё ещё 5 записей, не 10."""
    with tempfile.TemporaryDirectory() as td:
        # Arrange
        run_cli(["--demo"], stdin_text="q\n", cwd=td)
        # Act
        run_cli(["--demo"], stdin_text="q\n", cwd=td)
        # Assert
        with open(os.path.join(td, "shipments.json"), encoding="utf-8") as fh:
            assert len(json.load(fh)) == 5


def i04_file_option_other_path():
    """--file my.json: пишет в my.json, shipments.json не создан."""
    with tempfile.TemporaryDirectory() as td:
        # Arrange
        # Act
        r = run_cli(["--demo", "--file", "my.json"],
                    stdin_text="q\n", cwd=td)
        # Assert
        assert r.returncode == 0
        assert os.path.exists(os.path.join(td, "my.json"))
        assert not os.path.exists(os.path.join(td, "shipments.json"))


def i05_menu_0_export():
    """Меню 0 на непустом реестре: summary.json создан, поля верны."""
    with tempfile.TemporaryDirectory() as td:
        # Arrange
        run_cli(["--demo"], stdin_text="q\n", cwd=td)
        # Act
        r = run_cli([], stdin_text="0\nq\n", cwd=td)
        # Assert
        assert r.returncode == 0
        path = os.path.join(td, "summary.json")
        assert os.path.exists(path)
        with open(path, encoding="utf-8") as fh:
            s = json.load(fh)
        assert s["shipments"] == 5
        assert s["unique_destinations"] == 4


def i06_menu_0_empty_registry():
    """Меню 0 на пустом реестре: отказ, summary.json НЕ создан."""
    with tempfile.TemporaryDirectory() as td:
        # Arrange: реестр пуст (нет --demo)
        # Act
        r = run_cli([], stdin_text="0\nq\n", cwd=td)
        # Assert
        assert r.returncode == 0
        assert "реестр пуст" in r.stdout
        assert not os.path.exists(os.path.join(td, "summary.json"))


def i07_q_no_file():
    """Просто q: код 0, никаких файлов не создаётся."""
    with tempfile.TemporaryDirectory() as td:
        # Arrange / Act
        r = run_cli([], stdin_text="q\n", cwd=td)
        # Assert
        assert r.returncode == 0
        assert not os.path.exists(os.path.join(td, "shipments.json"))
        assert not os.path.exists(os.path.join(td, "dicts.json"))


def i08_menu_6_stdout():
    """Меню 6 печатает заголовки сводки."""
    with tempfile.TemporaryDirectory() as td:
        # Arrange
        run_cli(["--demo"], stdin_text="q\n", cwd=td)
        # Act
        r = run_cli([], stdin_text="6\nq\n", cwd=td)
        # Assert
        assert "Объём по продуктам" in r.stdout
        assert "Объём по статусам" in r.stdout
        assert "Уникальных пунктов назначения" in r.stdout


def i09_bad_file_path():
    """--file в несуществующий каталог: код ≠0, traceback в stderr (не stdout)."""
    with tempfile.TemporaryDirectory() as td:
        # Arrange / Act
        r = run_cli(["--demo", "--file", "no_such_dir/x.json"],
                    stdin_text="q\n", cwd=td)
        # Assert
        assert r.returncode != 0
        assert "FileNotFoundError" in r.stderr
        assert "FileNotFoundError" not in r.stdout


def i10_menu_8_refusal():
    """Меню 8 на статусе с записями: 'отказ: значение используется'."""
    with tempfile.TemporaryDirectory() as td:
        # Arrange
        run_cli(["--demo"], stdin_text="q\n", cwd=td)
        # Act
        r = run_cli([], stdin_text="8\nstatuses\nдоставлено\nq\n", cwd=td)
        # Assert
        assert "отказ:" in r.stdout
        assert "by_status" in r.stdout


def i11_menu_4_substring():
    """Меню 4, подстрока 'Омск': найдено 2 записи (НПЗ Омск ×2)."""
    with tempfile.TemporaryDirectory() as td:
        # Arrange
        run_cli(["--demo"], stdin_text="q\n", cwd=td)
        # Act — 7 полей меню 4: продукт, dest, статус, даты, объёмы
        stdin = "4\n\nОмск\n\n\n\n\n\nq\n"
        r = run_cli([], stdin_text=stdin, cwd=td)
        # Assert
        assert "записей: 2" in r.stdout


for fn in (i01_help, i02_demo_creates_file, i03_demo_idempotent,
           i04_file_option_other_path, i05_menu_0_export,
           i06_menu_0_empty_registry, i07_q_no_file, i08_menu_6_stdout,
           i09_bad_file_path, i10_menu_8_refusal, i11_menu_4_substring):
    check(fn.__name__, fn)

passed = sum(1 for _, ok, _ in results if ok)
for name, ok, msg in results:
    print(f"  {'ok' if ok else 'FAIL'} {name}" + ("" if ok else f" — {msg}"))
print(f"\nпройдено {passed} из {len(results)}")