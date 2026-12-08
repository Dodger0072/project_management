"""Reproduce the RepairDesk phase 3 assignments from the phase 2 workbook."""

from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from statistics import median

from openpyxl import load_workbook


def read_inputs():
    path = Path(__file__).with_name("effort-and-preferences.xlsx")
    book = load_workbook(path, read_only=True)
    try:
        rows = list(book["Назначения"].iter_rows(max_row=19, max_col=10, values_only=True))
    finally:
        book.close()
    names = rows[4][1:5]
    limits = tuple(Fraction(str(value)) for value in rows[5][1:5])
    tasks = []
    for row in rows[9:19]:
        effort = tuple(Fraction(str(value)) for value in row[2:6])
        scores = row[6:10]
        if min(effort) <= 0 or any(type(score) is not int or not 1 <= score <= 5 for score in scores):
            raise ValueError(f"{row[0]}: ожидаются положительные часы и баллы от 1 до 5")
        tasks.append((row[0], row[1], median(effort), scores))
    if min(limits) <= 0:
        raise ValueError("Лимиты участников должны быть положительными")
    return names, limits, tasks


def solve(tasks, limits):
    remaining = [0] * (len(tasks) + 1)
    for index in range(len(tasks) - 1, -1, -1):
        remaining[index] = remaining[index + 1] + max(tasks[index][3])

    loads = [Fraction(0) for _ in limits]
    assignments = []
    best = None

    def search(index, score):
        nonlocal best
        if best is not None and score + remaining[index] < best[0]:
            return
        if index == len(tasks):
            if len(set(assignments)) != len(limits):
                return
            peak = max(load / limit for load, limit in zip(loads, limits))
            if best is None or (score, -peak) > (best[0], -best[1]):
                best = score, peak, tuple(assignments), tuple(loads)
            return

        _, _, effort, scores = tasks[index]
        for person, limit in enumerate(limits):
            if loads[person] + effort > limit:
                continue
            loads[person] += effort
            assignments.append(person)
            search(index + 1, score + scores[person])
            assignments.pop()
            loads[person] -= effort

    search(0, 0)
    if best is None:
        raise ValueError("При заданных лимитах допустимых назначений нет")
    return best, remaining[0]


def hours(value):
    return format(Decimal(value.numerator) / Decimal(value.denominator), "f").replace(".", ",")


def main():
    names, limits, tasks = read_inputs()
    (score, peak, assignment, loads), ceiling = solve(tasks, limits)
    print(f"Предпочтения: {score} из {ceiling} баллов")
    print(f"Общая загрузка: {hours(sum(loads))} чел.-ч")
    print(f"Пиковая загрузка: {float(peak):.1%}")
    print()
    for (code, title, effort, scores), person in zip(tasks, assignment):
        print(f"{code}: {title} — {names[person]}, {hours(effort)} ч, балл {scores[person]}")
    print()
    for name, load, limit in zip(names, loads, limits):
        print(f"{name}: {hours(load)} из {hours(limit)} ч")


if __name__ == "__main__":
    main()
