"""Reproduce the phase 4 forecasts and phase 5 resource schedule."""

from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta
from pathlib import Path
from random import Random
from statistics import mean
import re

ROOT = Path(__file__).resolve().parents[1]
ROLES = dict(A="Аналитик / UX", B="Серверный разработчик", F="Клиентский разработчик", Q="Тестировщик")
RUNS = 50_000
START = date(2027, 1, 11)

# Учебные работы фазы 5, часы команды: минимум, мода, максимум.
ACADEMIC = [
    ("Декомпозиция разработки MVP", 1, 2, 3.5),
    ("Уточнение специализаций и доступности", .5, 1, 2),
    ("Оценка длительности работ разработки", 1.5, 3, 5),
    ("Определение ресурсных потребностей", 1, 2, 3.5),
    ("Построение и проверка зависимостей", 1, 2, 4),
    ("Разработка и проверка алгоритма расписания", 2, 4, 7),
    ("Расчёт приоритетов и сравнение эвристик", 1, 2, 4),
    ("Эксперимент со случайными правилами", .5, 1.5, 3),
    ("Перевод расписания в календарь", .5, 1, 2),
    ("Оформление отчёта и графика", 1, 2, 3.5),
    ("Проверка результатов и материалов", .5, 1.5, 3),
    ("Согласование и подготовка показа", .5, 1, 2),
]

# Длительность в рабочих часах. Буква означает одного специалиста соответствующей роли.
TASKS = [
    ("Границы MVP и критерии приёмки", 32, "A", ()),
    ("Роли, правила доступа и переходы статусов", 40, "A", (1,)),
    ("Прототипы интерфейсов по ролям", 56, "A", (1,)),
    ("Схема базы и контракт API", 56, "B", (2,)),
    ("Репозиторий, CI и тестовое окружение", 32, "B", (1,)),
    ("План тестирования и тестовые данные", 64, "Q", (2,)),
    ("Серверная аутентификация и авторизация", 56, "B", (4, 5)),
    ("Каркас интерфейса и вход", 64, "F", (3, 5)),
    ("API подачи и просмотра заявки", 64, "B", (7,)),
    ("API очереди, назначения и приоритета", 64, "B", (9,)),
    ("API комментариев, закрытия и повторного открытия", 56, "B", (10,)),
    ("Интерфейс подачи и списка заявок", 64, "F", (8, 9)),
    ("Очередь диспетчера и управление назначениями", 72, "F", (8, 10)),
    ("Карточка, история и действия специалиста", 72, "F", (12, 11)),
    ("Загрузка и защищённая выдача фотографий", 48, "B", (9,)),
    ("Фото в интерфейсе заявки", 32, "F", (12, 15)),
    ("API административной статистики", 40, "B", (11,)),
    ("Панель статистики", 40, "F", (17, 8)),
    ("Тестирование API, ролей и переходов", 64, "Q", (6, 11, 15)),
    ("Сквозные сценарии и регрессия", 72, "Q", (13, 14, 16, 18, 19)),
    ("Исправления по итогам регрессии", 48, "BF", (20,)),
    ("Приёмка и выпуск MVP", 24, "BQ", (21,)),
]


def weekly_history():
    rows = []
    for line in (ROOT / "TASK_TRACKER.md").read_text(encoding="utf-8").splitlines():
        if not re.match(r"^\| F[123]-\d+ \|", line):
            continue
        code, _, _, period, hours, status = (v.strip() for v in line.strip("|").split("|"))
        if status != "Завершена":
            continue
        end = datetime.strptime(period.split("-")[-1], "%d.%m.%Y").date()
        rows.append((code, end, float(hours.replace(",", "."))))
    counts, effort, confirmed = Counter(), Counter(), Counter()
    monday = lambda day: day - timedelta(days=day.weekday())
    for code, day, hours in rows:
        week = monday(day)
        counts[week] += 1
        effort[week] += hours
        if not code.startswith("F1"):
            confirmed[week] += hours
    first, last = min(counts), max(counts)
    weeks = [first + timedelta(weeks=i) for i in range((last-first).days//7+1)]
    return [(w, counts[w], effort[w], confirmed[w]) for w in weeks]


def forecast(samples, use_hours, seed):
    rng = Random(seed)
    results = []
    assert max(samples) > 0
    for _ in range(RUNS):
        work = sum(rng.triangular(low, high, mode) for _, low, mode, high in ACADEMIC) if use_hours else len(ACADEMIC)
        weeks = 0
        while work > 0:
            work -= rng.choice(samples)
            weeks += 1
        results.append(weeks)
    results.sort()
    p50, p80, p90 = (results[(RUNS*p+99)//100-1] for p in (50, 80, 90))
    return p50, p80, p90, mean(results), sum(x <= p80 for x in results)/RUNS


def make_forecast():
    weeks = weekly_history()
    results = [
        ("A. По числу закрытых задач", forecast([row[1] for row in weeks], False, 4201)),
        ("B. По доступным часам", forecast([row[2] for row in weeks], True, 4202)),
        ("B. Только недели фаз 2–3", forecast([row[3] for row in weeks if row[3]], True, 4203)),
    ]
    out = ["# Фаза 4. Прогноз учебных работ", "",
           "Прогноз относится к подготовке материалов фазы 5. Календарь разработки продукта рассчитан отдельно в фазе 5.", "",
           "## Работы фазы 5 и трёхточечные оценки", "",
           "| Код | Учебная задача | Минимум, ч | Мода, ч | Максимум, ч |", "| --- | --- | ---: | ---: | ---: |"]
    out += [f"| F5-{i:02} | {name} | {a:g} | {m:g} | {b:g} |" for i,(name,a,m,b) in enumerate(ACADEMIC,1)]
    out += ["", f"Сумма мод — **{sum(x[2] for x in ACADEMIC):g} чел.-ч**. Оценки приняты для планирования.", "",
            "## История пропускной способности", "",
            "Источник — [журнал фаз 1–3](../TASK_TRACKER.md). Окно охватывает недели от первой до последней зарегистрированной работы. Недели внутри окна без закрытий включены с нулём. Поскольку по дням часы не разнесены, все часы каждой задачи отнесены к неделе её закрытия. Часы фазы 1 в журнале ориентировочные. Для проверки чувствительности расчёт по часам повторён на пяти неделях с подтверждёнными часами фаз 2–3.", "",
            "| Неделя с понедельника | Закрыто задач | Часы по журналу | Из них часы фаз 2–3 |", "| --- | ---: | ---: | ---: |"]
    out += [f"| {w:%d.%m.%Y} | {n} | {h:g} | {c:g} |" for w,n,h,c in weeks]
    out += ["", "## Монте-Карло", "",
            f"Для каждого варианта — {RUNS:,} прогонов. В модели A еженедельные закрытия выбираются с возвращением из исторических недель. В модели B на каждом прогоне для каждой из 12 задач независимо выбираются часы из треугольного распределения, затем общий объём покрывается недельными часами, выбранными из истории с возвращением. P80 — первая целая неделя, к которой завершились не менее 80% прогонов.", "",
            "| Модель | P50, нед. | P80, нед. | P90, нед. | Среднее, нед. | Доля завершений к P80 |", "| --- | ---: | ---: | ---: | ---: | ---: |"]
    out += [f"| {name} | {a} | {b} | {c} | {avg:.2f} | {coverage:.1%} |" for name,(a,b,c,avg,coverage) in results]
    a,b = results[0][1][1],results[1][1][1]
    comparison = f"Разница между P80 двух моделей составляет **{abs(a-b)} нед.**" if a!=b else "Обе модели дали одинаковый P80. Сравнить распределения можно по среднему и P90."
    out += ["", f"{comparison} Модель A считает задачи одинаковыми единицами. Модель B учитывает трудоёмкость будущего набора и недельный бюджет времени. Выборка короткая, а отнесение всех часов к неделе закрытия может усиливать разброс.", "",
            "Расчёт воспроизводится [скриптом Python](../report/plan-repairdesk.py)."]
    (ROOT/"phase-04/README.md").write_text("\n".join(out)+"\n", encoding="utf-8")


def priorities():
    count = len(TASKS)
    duration = [t[1] for t in TASKS]
    followers = [[] for _ in TASKS]
    early = [0]*count
    for i,(_,hours,_,deps) in enumerate(TASKS):
        assert all(1 <= j <= i for j in deps)
        early[i] = max((early[j-1]+duration[j-1] for j in deps),default=0)
        for j in deps:
            followers[j-1].append(i)
    end = max(a+b for a,b in zip(early,duration))
    late = [0]*count
    for i in reversed(range(count)):
        late[i] = min((late[j] for j in followers[i]),default=end)-duration[i]
    load = [d*len(t[2]) for d,t in zip(duration,TASKS)]
    keys = {}
    for i,t in enumerate(TASKS):
        d = duration[i]
        kids = followers[i]
        values = {
            "SLK": late[i]-early[i], "FREE": min((early[j] for j in kids),default=end)-early[i]-d,
            "LST": late[i], "LFT": late[i]+d, "LSTLFT": 2*late[i]+d,
            "GRPW": -(d+sum(duration[j] for j in kids)), "LPT": -d, "MIS": -len(kids),
            "GRD": -d*len(t[2]), "GRWC": -load[i],
            "GCRWC": -(load[i]+sum(load[j] for j in kids)), "ROT": -len(t[2])/d,
        }
        for key,value in values.items():
            keys.setdefault(key,[]).append(value)
    return keys,end,load


def schedule(keys):
    booked = defaultdict(set)
    slots = {}
    remaining = set(range(len(TASKS)))
    while remaining:
        i = min((i for i in remaining if all(j-1 in slots for j in TASKS[i][3])),key=lambda i:(keys[i],i))
        _,hours,roles,deps = TASKS[i]
        start = max((slots[j-1][1] for j in deps),default=0)
        while any(any(h in booked[r] for h in range(start,start+hours)) for r in roles):
            start += 1
        finish = start+hours
        slots[i] = start,finish
        for r in roles:
            booked[r].update(range(start,finish))
        remaining.remove(i)
    return max(b for a,b in slots.values()),slots


def calendar(hour, finish=False):
    day, h = divmod(hour,8)
    if finish and h==0:
        day,h = day-1,8
    weeks, weekdays = divmod(day,5)
    stamp = datetime.combine(START+timedelta(days=weeks*7+weekdays),time(9))+timedelta(hours=h)
    return stamp.strftime("%d.%m.%Y %H:%M")


def make_schedule():
    keys, critical, effort = priorities()
    rng = Random(501)
    trials = [(name,*schedule(key)) for name,key in keys.items()]
    random_trials = [(f"Random {i:03}",*schedule([rng.random() for _ in TASKS])) for i in range(1,501)]
    name,length,slots = min(trials+random_trials,key=lambda trial:trial[1])
    for i,(_,hours,roles,deps) in enumerate(TASKS):
        start,end = slots[i]
        assert end-start==hours and all(slots[j-1][1]<=start for j in deps)
        for j in range(i):
            if set(roles)&set(TASKS[j][2]):
                assert end<=slots[j][0] or slots[j][1]<=start
    role_hours = {r:sum(t[1] for t in TASKS if r in t[2]) for r in ROLES}
    out = ["# Фаза 5. Календарный план разработки RepairDesk", "",
           "## Ресурсы и допущения", "",
           "Четыре роли из [фазы 3](../phase-03/estimation-notes.md), по одному специалисту каждой роли. Для календаря по заданию принят единый режим с понедельника по пятницу, 09:00–17:00, по 8 рабочих часов в день и 40 в неделю на специалиста. Праздники и отпуска в сценарии не моделируются. Старт 11 января 2027 года выбран для примера.", "",
           "| Ресурс | Специализация | Доступно, чел. | Трудозатраты, чел.-ч |", "| --- | --- | ---: | ---: |"]
    out += [f"| {r} | {role} | 1 | {role_hours[r]} |" for r,role in ROLES.items()]
    out += ["", f"План из 22 работ даёт **{sum(effort)} чел.-ч**. В строках с двумя ролями оба специалиста заняты одновременно. Трудозатраты строки равны длительности, умноженной на число специалистов. Ориентир фазы 3 составлял 1 230 чел.-ч при частичной занятости, а здесь срок рассчитан для полного рабочего графика с зависимостями и ограничениями на одновременные работы.", "",
            "## Сравнение эвристик", "",
            "Использована последовательная схема построения расписания. Из доступных по зависимостям работ выбирается работа с лучшим приоритетом и ставится на первый свободный общий интервал нужных специалистов. Равенство приоритетов разрешается по коду. Проверены 12 правил из задания и 500 порядков со случайными приоритетами. GRD использует длительность и число специалистов, GRWC — собственные трудозатраты, GCRWC — собственные и трудозатраты прямых последователей, ROT — долю доступных ресурсов на час. Календарь строится [скриптом Python](../report/plan-repairdesk.py).", "",
            "| Эвристика | Срок, рабочих ч |", "| --- | ---: |"]
    out += [f"| {method} | {span} |" for method,span,_ in trials]
    out += [f"| Лучший случайный | {min(t[1] for t in random_trials)} |",
            f"| Медиана случайных | {sorted(t[1] for t in random_trials)[249]} |",
            f"| Худший случайный | {max(t[1] for t in random_trials)} |",
            "", f"Выбран **{name}**. Срок **{length} рабочих ч ({length/8:g} раб. дн.)**. Старт — {calendar(0)}, выпуск — **{calendar(length,True)}**. Нижняя граница по зависимостям без учёта ресурсов — {critical} ч. Дополнительная нижняя граница по самой загруженной роли — {max(role_hours.values())} ч.", "",
            "## Календарь работ", "",
            "| Код | Работа | Длительность, ч | Ресурсы | Предшественники | Начало | Окончание |",
            "| --- | --- | ---: | --- | --- | --- | --- |"]
    for i,(title,hours,roles,deps) in enumerate(TASKS):
        start,end = slots[i]
        pred = ", ".join(f"P{j:02}" for j in deps) or "—"
        out.append(f"| P{i+1:02} | {title} | {hours} | {' + '.join(roles)} | {pred} | {calendar(start)} | {calendar(end,True)} |")
    out += ["", "## Сроки этапов", "", "| Этап | Начало | Окончание |", "| --- | --- | --- |"]
    for title,ids in [("Требования и проектирование",range(1,5)),("Реализация и интеграция",range(5,19)),("Проверка, исправления и выпуск",range(19,23))]:
        begin = min(slots[i-1][0] for i in ids)
        end = max(slots[i-1][1] for i in ids)
        out.append(f"| {title} | {calendar(begin)} | {calendar(end,True)} |")
    (ROOT/"phase-05/README.md").write_text("\n".join(out)+"\n", encoding="utf-8")


if __name__ == "__main__":
    make_forecast()
    make_schedule()
