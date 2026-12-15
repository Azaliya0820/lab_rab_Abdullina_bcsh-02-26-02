"""Модульные тесты (паттерн 3А: Arrange-Act-Assert).

Каждый тест самодостаточен: свой реестр, свой набор данных — независимо
от порядка запуска. Запуск: python test_dispatch.py
"""

import json
import os

from models import (make_shipment, add_reference, remove_reference,
                    PRODUCTS)
from storage import Registry
from search import multi, by_product, by_status, by_destination
from sorting import sort_by_keys, binary_search
from report import summary, export_summary


# --- общие Arrange-helpers ---

_DEMO = [
    ("2026-10-05", "АИ-92", 2400, "НПЗ Омск", "жд", "доставлено"),
    ("2026-11-02", "ДТ", 5100, "Станция Войновка", "жд", "в пути"),
    ("2026-11-18", "АИ-95", 1800, "НПЗ Омск", "авто", "погрузка"),
    ("2026-11-20", "мазут М-100", 7300, "Порт Приморск", "вода", "план"),
    ("2026-11-25", "СУГ", 900, "ГНС Челябинск", "авто", "план"),
]


def ensure_product(value="Керосин ТС-1"):
    """Arrange: значение есть в PRODUCTS."""
    if value not in PRODUCTS:
        add_reference("products", value)


def drop_product(value="Керосин ТС-1"):
    """Arrange: значения нет в PRODUCTS (для повторных запусков)."""
    if value in PRODUCTS:
        remove_reference("products", value)


def demo_reg(path="unit_test.json"):
    """Arrange: свежий реестр с 5 демо-записями (id 1..5)."""
    if os.path.exists(path):
        os.remove(path)
    r = Registry(path)
    for date, product, volume, dest, transport, status in _DEMO:
        r.add(make_shipment(r.next_id(), date, product, volume,
                            dest, transport, status))
    return r


def demo_reg_plus_kerozin(path="unit_test.json"):
    """Arrange: 5 демо + запись с «Керосин ТС-1» (id=6, 1200 т)."""
    ensure_product("Керосин ТС-1")
    r = demo_reg(path)
    r.add(make_shipment(r.next_id(), "2026-11-30", "Керосин ТС-1", 1200,
                        "НПЗ Омск", "жд", "план"))
    return r


# --- раннер без pytest ---

def raises(exc, fn):
    try:
        fn()
    except exc:
        return
    except Exception as other:
        raise AssertionError(
            f"ожидался {exc.__name__}, получен {other.__name__}: {other}"
        ) from other
    raise AssertionError(f"{exc.__name__} не поднят")


results = []


def check(name, fn):
    try:
        fn()
        results.append((name, True, ""))
    except AssertionError as exc:
        results.append((name, False, f"assert: {exc}"))
    except Exception as exc:
        results.append((name, False, f"{type(exc).__name__}: {exc}"))


# --- 11 модульных тестов (3А в каждом) ---

def t01_multi_empty():
    # Arrange
    reg = demo_reg()
    # Act
    ids = multi(reg)
    # Assert
    assert ids == set()
    assert isinstance(ids, set)


def t02_multi_one_criterion():
    # Arrange
    reg = demo_reg()                # id=2 — «в пути»
    # Act
    ids = multi(reg, status="в пути")
    # Assert
    assert ids == by_status(reg, "в пути") == {2}
    assert multi(reg, status="в пути", date_from=None, date_to=None) == ids


def t03_copy_not_link():
    # Arrange
    reg = demo_reg()                # id=1 — «АИ-92»
    # Act
    ids = by_product(reg, "АИ-92")
    ids.add(999)                    # попытка испортить индекс
    # Assert
    assert 999 not in reg.by_product["АИ-92"]
    assert reg.by_product["АИ-92"] == {1}


def t04_add_reference_twice():
    # Arrange
    drop_product("Керосин ТС-1")
    # Act / Assert — первое добавление
    assert add_reference("products", "Керосин ТС-1") is True
    assert "Керосин ТС-1" in PRODUCTS
    # Act / Assert — повтор: False, файл не переписывается
    assert add_reference("products", "Керосин ТС-1") is False
    # Assert — неизвестный справочник
    raises(KeyError, lambda: add_reference("no_such", "x"))


def t05_shipment_after_refill():
    # Arrange
    ensure_product("Керосин ТС-1")
    reg = demo_reg()
    # Act
    rec = make_shipment(reg.next_id(), "2026-11-30", "Керосин ТС-1", 1200,
                        "НПЗ Омск", "жд", "план")
    # Assert — значение из пополненного справочника принято
    assert rec["product"] == "Керосин ТС-1"
    # Assert — значение не из справочника → ValueError
    raises(ValueError, lambda: make_shipment(
        99, "2026-11-30", "Керосин ТС-2", 100, "НПЗ Омск", "жд", "план"))
    # Act — положить в реестр
    reg.add(rec)
    # Assert
    assert reg.records[6]["product"] == "Керосин ТС-1"
    assert reg.by_product["Керосин ТС-1"] == {6}


def t06_destination_substring():
    # Arrange
    reg = demo_reg()    # id=1,3 — «НПЗ Омск»; id=2 — «Станция Войновка»
    # Act / Assert
    assert by_destination(reg, "Омск") == {1, 3}
    assert by_destination(reg, "Войновка") == {2}
    assert by_destination(reg, "zzz") == set()


def t08_volume_bounds():
    # Arrange — валидация объёма от состояния реестра не зависит
    # Act / Assert
    raises(ValueError, lambda: make_shipment(
        99, "2026-11-30", "АИ-92", 0, "НПЗ Омск", "жд", "план"))
    raises(ValueError, lambda: make_shipment(
        99, "2026-11-30", "АИ-92", 100001, "НПЗ Омск", "жд", "план"))


def t09_summary_full():
    # Arrange — 5 демо + «Керосин ТС-1» = 18700 т, 4 уник. пункта
    reg = demo_reg_plus_kerozin()
    ids = reg.all_ids()
    # Act
    s = summary(reg, ids)
    # Assert — равенство сумм и число пунктов
    assert (sum(s["volume_by_product"].values())
            == sum(s["volume_by_status"].values())
            == 18700)
    assert s["unique_destinations"] == 4
    # Act — экспорт
    assert export_summary(reg, ids, "summary_test.json") is True
    # Assert — round-trip json.load == summary
    with open("summary_test.json", encoding="utf-8") as fh:
        assert json.load(fh) == s
    os.remove("summary_test.json")
    # Assert — пустой реестр: отказ ДО open, файла нет
    empty = Registry("shipments_empty_test.json")
    assert export_summary(empty, set(), "summary_empty.json") is False
    assert not os.path.exists("summary_empty.json")


def t10_persistence():
    # Arrange — реестр с 6 записями на диске
    reg = demo_reg_plus_kerozin("persist_test.json")
    # Act — перечитать с диска
    r2 = Registry("persist_test.json")
    # Assert — records и индексы совпадают
    assert r2.records == reg.records
    assert r2.by_product["Керосин ТС-1"] == {6}
    assert r2.by_product["АИ-92"] == {1}
    os.remove("persist_test.json")


def t07_delete_last_id():
    # Arrange — id=6 «Керосин ТС-1» — единственный носитель значения
    reg = demo_reg_plus_kerozin()
    # Act
    ok = reg.delete(6)
    # Assert
    assert ok is True
    assert "Керосин ТС-1" not in reg.by_product    # ключ ИСЧЕЗ, не set()
    assert by_product(reg, "Керосин ТС-1") == set()
    assert reg.by_product["АИ-92"] == {1}


def t11_new_ops():
    # Arrange
    reg = demo_reg()    # id=3 — «погрузка» (1800), id=5 — «план» (900)
    # Act 1 — edit: смена статуса id=5
    assert reg.edit(5, status="погрузка") is True
    # Assert 1 — переиндексация
    assert 5 not in reg.by_status.get("план", set())
    assert 5 in reg.by_status["погрузка"]
    assert reg.records[5]["status"] == "погрузка"
    # Assert 1 — сводка: «погрузка» = 1800 (id=3) + 900 (id=5) = 2700
    s = summary(reg, reg.all_ids())
    assert s["volume_by_status"]["погрузка"] == 2700
    # Act 2 / Assert — remove_reference при ссылке (id=1) — отказ
    ok, reason = reg.remove_reference("statuses", "доставлено")
    assert ok is False and "by_status" in reason
    # Act 3 / Assert — add + remove значения без ссылок
    assert add_reference("products", "Тест-маркер") is True
    ok, reason = reg.remove_reference("products", "Тест-маркер")
    assert ok is True and "Тест-маркер" not in PRODUCTS
    # Act 4 / Assert — binary_search по дате
    ids_sorted = sort_by_keys(reg, reg.all_ids(), "date")
    assert binary_search(reg, ids_sorted, "date", "2026-11-20") == 4
    assert binary_search(reg, ids_sorted, "date", "2026-12-31") is None


# --- запуск ---

for fn in (t01_multi_empty, t02_multi_one_criterion, t03_copy_not_link,
           t04_add_reference_twice, t05_shipment_after_refill,
           t06_destination_substring, t08_volume_bounds, t09_summary_full,
           t10_persistence, t07_delete_last_id, t11_new_ops):
    check(fn.__name__, fn)

passed = sum(1 for _, ok, _ in results if ok)
for name, ok, msg in results:
    print(f"  {'ok' if ok else 'FAIL'} {name}" + ("" if ok else f" — {msg}"))
print(f"\nпройдено {passed} из {len(results)}")

# --- уборка ---
for path in ("unit_test.json", "persist_test.json",
             "shipments_empty_test.json", "summary_empty.json",
             "shipments_test.json", "summary_test.json"):
    if os.path.exists(path):
        os.remove(path)
drop_product("Керосин ТС-1")
drop_product("Тест-маркер")