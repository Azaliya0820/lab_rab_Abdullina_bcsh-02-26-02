"""ПР № 4 (Вариант А): Расчёт статистик энергоаудита, выборки на set и акт report.txt."""

from pathlib import Path
from typing import Any

from loader import FLOOR_ID, KNOWN_ROOMS, N, load_meters

Record = dict[str, Any]

# === Нормативы этажа 12-7 (N = 6) ===
POWER_MAX: float = 6.0 + 0.5 * (N % 8)         # 9.0 кВт*ч
WATER_MAX: float = 40.0 + 5.0 * (N % 6)        # 40.0 л/ч
TEMP_MIN: float = 18.0
TEMP_MAX: float = 25.0 + float(N % 4)          # 27.0 °C


def median(values: list[float]) -> float:
    """Медиана числового ряда без изменения исходного списка."""
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2


def find_violations(records: list[Record]) -> list[Record]:
    """Проверяет каждую запись по нормативам света, воды и температуры."""
    violations: list[Record] = []
    for rec in records:
        if rec["power_kwh"] > POWER_MAX:
            violations.append({**rec, "type": "СВЕТ_ПЕРЕРАСХОД", "val": rec["power_kwh"]})
        if rec["water_l"] > WATER_MAX:
            violations.append({**rec, "type": "ВОДА_ПРОТЕЧКА", "val": rec["water_l"]})
        if not (TEMP_MIN <= rec["temp_c"] <= TEMP_MAX):
            violations.append({**rec, "type": "ТЕМП_НАРУШЕНИЕ", "val": rec["temp_c"]})
    return violations


def build_report(records: list[Record], err_count: int, violations: list[Record]) -> str:
    """Формирует итоговый акт энергоаудита для коменданта корпуса."""
    by_room: dict[str, list[Record]] = {}
    for rec in records:
        by_room.setdefault(rec["room_id"], []).append(rec)

    lines: list[str] = [
        "=" * 68,
        f"АКТ ЭНЕРГОАУДИТА КОРПУСА № 12 · ЭТАЖ {FLOOR_ID} (Вариант A, N={N})",
        "=" * 68,
        f"Пара: Горбунова Вероника (5), Абдуллина Азалия (1)",
        f"Нормативы: свет <= {POWER_MAX} кВт*ч | вода <= {WATER_MAX} л/ч | T [{TEMP_MIN}; {TEMP_MAX}] °C",
        "-" * 68,
        f"1. ЗАГРУЗКА CSV: принято {len(records)} строк | отсеяно в errors.log: {err_count}",
        "",
        "2. СВОДКА ПО АУДИТОРИЯМ (Свет ср/медиана, Сумма воды, Мин..Макс Т):",
    ]
    for room in sorted(by_room):
        recs = by_room[room]
        pwr = [r["power_kwh"] for r in recs]
        wtr = [r["water_l"] for r in recs]
        tmp = [r["temp_c"] for r in recs]
        lines.append(
            f"   Ауд. {room}: свет {sum(pwr)/len(pwr):.2f} / мед. {median(pwr):.2f} кВт*ч | "
            f"вода {sum(wtr):.0f} л | T {min(tmp):.1f}..{max(tmp):.1f} °C"
        )

    counts: dict[str, int] = {}
    for v in violations:
        counts[v["room_id"]] = counts.get(v["room_id"], 0) + 1
    ranking = sorted(counts.items(), key=lambda pair: pair[1], reverse=True)

    lines.append(f"\n3. РЕЙТИНГ НАРУШЕНИЙ (всего зафиксировано: {len(violations)} случаев):")
    for idx, (room, cnt) in enumerate(ranking, start=1):
        types = sorted({v["type"] for v in violations if v["room_id"] == room})
        lines.append(f"   {idx}. Ауд. {room} - {cnt} ч ({', '.join(types)})")

    pwr_rooms = {v["room_id"] for v in violations if v["type"] == "СВЕТ_ПЕРЕРАСХОД"}
    wtr_rooms = {v["room_id"] for v in violations if v["type"] == "ВОДА_ПРОТЕЧКА"}
    tmp_rooms = {v["room_id"] for v in violations if v["type"] == "ТЕМП_НАРУШЕНИЕ"}

    both_pwr_tmp = pwr_rooms & tmp_rooms
    all_bad = pwr_rooms | wtr_rooms | tmp_rooms
    good_rooms = KNOWN_ROOMS - all_bad

    lines.append("\n4. ВЫБОРКИ НА МНОЖЕСТВАХ (set):")
    lines.append(f"   Свет (power_kwh > {POWER_MAX}): {sorted(pwr_rooms) or 'нет'}")
    lines.append(f"   Вода (water_l > {WATER_MAX}): {sorted(wtr_rooms) or 'нет'}")
    lines.append(f"   Темп. (вне [{TEMP_MIN}; {TEMP_MAX}]): {sorted(tmp_rooms) or 'нет'}")
    lines.append(f"   Свет & Темп. (set & set): {sorted(both_pwr_tmp) or 'нет'}")
    lines.append(f"   Образцовые (KNOWN_ROOMS - all_bad): {sorted(good_rooms) or 'нет'}")

    lines.append("\n" + "=" * 68)
    lines.append("Акт сформирован автоматически. Подпись: комендант корпуса № 12")
    lines.append("=" * 68)
    return "\n".join(lines)


def run_self_tests() -> None:
    """TC-01: встроенные assert-проверки median."""
    assert median([1, 2, 3]) == 2
    assert median([1, 2, 3, 4]) == 2.5
    src = [5, 1, 4, 2, 3]
    snapshot = list(src)
    _ = median(src)
    assert src == snapshot, "median не должен менять исходный список"
    print("[TC-01] assert-проверки median пройдены OK")


def main() -> None:
    run_self_tests()
    records, errors = load_meters("meters.csv")
    violations = find_violations(records)
    report = build_report(records, len(errors), violations)
    Path("report.txt").write_text(report, encoding="utf-8")
    print(report)
    print("\n[OK] Файл report.txt сохранён (UTF-8)")


if __name__ == "__main__":
    main()