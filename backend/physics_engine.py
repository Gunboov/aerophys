"""
AeroPhys — физическое ядро.
Чистая логика: константы, генераторы 20 уровней, валидация ответов.
Правильный ответ НИКОГДА не покидает этот модуль до проверки.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any

# ============================================================
# ФИЗИЧЕСКИЕ КОНСТАНТЫ (строго по стандарту ЦТ/ЦЭ)
# ============================================================
G = 10.0           # м/с² — ускорение свободного падения
PI = 3.14          # строго 3.14, НЕ math.pi
RHO_AIR = 1.2      # кг/м³ — плотность воздуха
KMH_PER_MS = 3.6   # 1 м/с = 3.6 км/ч


# ============================================================
# УТИЛИТЫ
# ============================================================
def round_to(x: float, digits: int) -> float:
    """Округление до digits знаков после запятой (half-up, как в школе)."""
    if digits <= 0:
        return float(round(x))
    factor = 10 ** digits
    return math.floor(x * factor + 0.5) / factor


def tolerance_for(round_to_digits: int) -> float:
    """Допуск проверки в зависимости от требуемого округления."""
    if round_to_digits <= 0:
        return 0.5
    if round_to_digits == 1:
        return 0.051
    return 0.011


def fmt(x: float) -> str:
    """Форматирование числа: целое — без дробной части, иначе до 2 знаков."""
    if abs(x - round(x)) < 1e-9:
        return str(int(round(x)))
    s = f"{x:.2f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def parse_user_answer(raw: str) -> float | None:
    """Парсит ответ пользователя: запятая/точка, пробелы."""
    if raw is None:
        return None
    s = str(raw).strip().replace(" ", "").replace("\u00a0", "")
    s = s.replace(",", ".").replace("−", "-").replace("–", "-")
    if not s:
        return None
    try:
        v = float(s)
    except ValueError:
        return None
    if not math.isfinite(v):
        return None
    return v


# ============================================================
# МОДЕЛЬ ЗАДАЧИ
# ============================================================
@dataclass
class Task:
    """Внутреннее представление задачи. correct_answer НЕ сериализуется наружу."""
    question: str
    correct_answer: float
    explanation: str
    trap: str
    is_choice: bool = False
    options: list[str] = field(default_factory=list)
    formula: str = ""
    round_to_digits: int = 2

    def public(self) -> dict[str, Any]:
        """Публичная проекция: без правильного ответа."""
        return {
            "question": self.question,
            "is_choice": self.is_choice,
            "options": self.options,
            "formula": self.formula,
        }


# ============================================================
# ГЕНЕРАТОР ВАРИАНТОВ (строго уникальные, положительные, той же точности)
# ============================================================
def make_choice_options(correct: float, digits: int,
                        distractors: list[float]) -> list[str]:
    """Собирает 4 уникальных положительных варианта с той же точностью."""
    target = round_to(correct, digits)
    seen: set[str] = set()
    out: list[float] = []

    def push(v: float) -> None:
        r = round_to(v, digits)
        if r <= 0:
            return
        key = f"{r:.{max(digits, 0)}f}"
        if key in seen:
            return
        seen.add(key)
        out.append(r)

    push(target)
    for d in distractors:
        push(d)

    k = 1
    while len(out) < 4:
        push(target * (1 + 0.13 * k))
        k += 1
        if k > 50:
            break

    random.shuffle(out)
    return [fmt(v) for v in out[:4]]


# ============================================================
# УРОВНИ 1–20
# Каждый генератор: (step: int, rng: random.Random) -> Task
# step: 1..10
#   1–3  — выбор из 4 вариантов (база)
#   4–6  — ручной ввод (база)
#   7–8  — ловушки перевода единиц
#   9–10 — обратные задачи
# ============================================================

def _gen_level_1(step: int, rng: random.Random) -> Task:
    """Равномерное движение: s = v · t."""
    if step <= 3:
        v = rng.randint(2, 20) * 10
        t = rng.randint(2, 10)
        ans = v * t
        return Task(
            question=f"Самолёт летит равномерно со скоростью {v} м/с. "
                     f"Какое расстояние он пролетит за {t} с?",
            correct_answer=ans,
            explanation=f"s = v · t = {v} · {t} = {ans} м",
            trap="⚠️ Единицы уже в СИ: v в м/с, t в с.",
            is_choice=True,
            options=make_choice_options(ans, 0, [ans + v, ans * 2, ans / 2, ans - v]),
            formula="s = v · t",
            round_to_digits=0,
        )
    if step <= 6:
        v = rng.randint(2, 20) * 10
        t = rng.randint(2, 10)
        ans = v * t
        return Task(
            question=f"Самолёт летит равномерно со скоростью {v} м/с. "
                     f"Какое расстояние он пролетит за {t} с? Ответ в метрах.",
            correct_answer=ans,
            explanation=f"s = v · t = {v} · {t} = {ans} м",
            trap="⚠️ Единицы уже в СИ.",
            formula="s = v · t",
            round_to_digits=0,
        )
    if step <= 8:
        v_ms = rng.randint(20, 150)
        v_kmh = round_to(v_ms * KMH_PER_MS, 0)
        t_min = rng.randint(2, 10)
        t_s = t_min * 60
        ans = v_ms * t_s
        return Task(
            question=f"Самолёт летит со скоростью {fmt(v_kmh)} км/ч. "
                     f"Какое расстояние он пролетит за {t_min} мин? Ответ в метрах.",
            correct_answer=ans,
            explanation=f"v = {fmt(v_kmh)}/3,6 = {v_ms} м/с; "
                        f"t = {t_min} мин = {t_s} с; s = {v_ms} · {t_s} = {ans} м",
            trap="⚠️ км/ч → м/с (÷3,6), минуты → секунды (×60).",
            formula="s = v · t",
            round_to_digits=0,
        )
    v = rng.randint(5, 30) * 10
    t = rng.randint(2, 10)
    ans_s = v * t
    return Task(
        question=f"Самолёт пролетел {ans_s} м со скоростью {v} м/с. "
                 f"Сколько времени он летел? Ответ в секундах.",
        correct_answer=t,
        explanation=f"t = s/v = {ans_s}/{v} = {t} с",
        trap="⚠️ Обратная задача — делим путь на скорость.",
        formula="t = s / v",
        round_to_digits=0,
    )


def _gen_level_2(step: int, rng: random.Random) -> Task:
    """Средняя скорость: v_ср = s_общ / t_общ."""
    while True:
        v1 = rng.randint(10, 30) * 10
        v2 = rng.randint(10, 30) * 10
        t1 = rng.randint(1, 4)
        t2 = rng.randint(1, 4)
        if v1 != v2 and t1 != t2:
            break
    s1, s2 = v1 * t1, v2 * t2
    s_tot, t_tot = s1 + s2, t1 + t2
    ans = round_to(s_tot / t_tot, 0)

    if step <= 3:
        return Task(
            question=f"Самолёт летел {t1} ч со скоростью {v1} км/ч, затем {t2} ч "
                     f"со скоростью {v2} км/ч. Найдите среднюю скорость (км/ч), "
                     f"округли до целых.",
            correct_answer=ans,
            explanation=f"s_общ = {v1}·{t1} + {v2}·{t2} = {s1}+{s2} = {s_tot} км; "
                        f"t_общ = {t1}+{t2} = {t_tot} ч; "
                        f"v_ср = {s_tot}/{t_tot} ≈ {fmt(ans)} км/ч",
            trap="⚠️ Нельзя усреднять скорости — делим весь путь на всё время.",
            is_choice=True,
            options=make_choice_options(ans, 0, [v1, v2, round_to((v1 + v2) / 2, 0)]),
            formula="v_ср = s_общ / t_общ",
            round_to_digits=0,
        )
    if step <= 6:
        return Task(
            question=f"Самолёт летел {t1} ч со скоростью {v1} км/ч, затем {t2} ч "
                     f"со скоростью {v2} км/ч. Найдите среднюю скорость (км/ч), "
                     f"округли до целых.",
            correct_answer=ans,
            explanation=f"s_общ = {s_tot} км; t_общ = {t_tot} ч; "
                        f"v_ср = {s_tot}/{t_tot} ≈ {fmt(ans)} км/ч",
            trap="⚠️ Нельзя усреднять скорости.",
            formula="v_ср = s_общ / t_общ",
            round_to_digits=0,
        )
    if step <= 8:
        while True:
            v1m = rng.randint(10, 30) * 10
            v2m = rng.randint(10, 30) * 10
            t1m = rng.randint(30, 90)
            t2m = rng.randint(30, 90)
            if v1m != v2m:
                break
        s_tot_m = v1m * (t1m / 60) + v2m * (t2m / 60)
        t_tot_h = (t1m + t2m) / 60
        ans_m = round_to(s_tot_m / t_tot_h, 0)
        return Task(
            question=f"Самолёт летел {t1m} мин со скоростью {v1m} км/ч, затем "
                     f"{t2m} мин со скоростью {v2m} км/ч. Найдите среднюю скорость "
                     f"(км/ч), округли до целых.",
            correct_answer=ans_m,
            explanation=f"t₁ = {t1m}/60 = {fmt(round_to(t1m/60, 2))} ч; "
                        f"t₂ = {t2m}/60 = {fmt(round_to(t2m/60, 2))} ч; "
                        f"s_общ = {fmt(round_to(s_tot_m, 2))} км; "
                        f"t_общ = {fmt(round_to(t_tot_h, 2))} ч; "
                        f"v_ср ≈ {fmt(ans_m)} км/ч",
            trap="⚠️ Минуты → часы (÷60) перед расчётом средней скорости.",
            formula="v_ср = s_общ / t_общ",
            round_to_digits=0,
        )
    ans_t = t1 + t2
    return Task(
        question=f"Самолёт летел {t1} ч со скоростью {v1} км/ч, затем {t2} ч "
                 f"со скоростью {v2} км/ч. Найдите общее время полёта (ч).",
        correct_answer=ans_t,
        explanation=f"t_общ = {t1} + {t2} = {ans_t} ч",
        trap="⚠️ Время складывается напрямую.",
        formula="t_общ = t₁ + t₂",
        round_to_digits=0,
    )


def _gen_level_3(step: int, rng: random.Random) -> Task:
    """Ускорение при разбеге: a = (v − v₀) / t."""
    if step <= 3:
        v0 = rng.randint(0, 5) * 10
        v = v0 + rng.randint(10, 40)
        t = rng.randint(2, 10)
        ans = round_to((v - v0) / t, 1)
        return Task(
            question=f"Самолёт разгоняется от {v0} м/с до {v} м/с за {t} с. "
                     f"Найдите ускорение (м/с²), округли до десятых.",
            correct_answer=ans,
            explanation=f"a = (v−v₀)/t = ({v}−{v0})/{t} ≈ {fmt(ans)} м/с²",
            trap="⚠️ Разность скоростей делим на время.",
            is_choice=True,
            options=make_choice_options(ans, 1, [ans + 1, ans * 2, ans / 2]),
            formula="a = (v − v₀) / t",
            round_to_digits=1,
        )
    if step <= 6:
        v0 = rng.randint(0, 5) * 10
        v = v0 + rng.randint(10, 40)
        t = rng.randint(2, 10)
        ans = round_to((v - v0) / t, 1)
        return Task(
            question=f"Самолёт разгоняется от {v0} м/с до {v} м/с за {t} с. "
                     f"Найдите ускорение (м/с²), округли до десятых.",
            correct_answer=ans,
            explanation=f"a = ({v}−{v0})/{t} ≈ {fmt(ans)} м/с²",
            trap="⚠️ Разность скоростей делим на время.",
            formula="a = (v − v₀) / t",
            round_to_digits=1,
        )
    if step <= 8:
        v0_ms = rng.randint(0, 5) * 10
        v_ms = v0_ms + rng.randint(10, 40)
        t = rng.randint(2, 10)
        v0_kmh = round_to(v0_ms * KMH_PER_MS, 0)
        v_kmh = round_to(v_ms * KMH_PER_MS, 0)
        ans = round_to((v_ms - v0_ms) / t, 1)
        return Task(
            question=f"Самолёт разгоняется от {fmt(v0_kmh)} км/ч до {fmt(v_kmh)} км/ч "
                     f"за {t} с. Найдите ускорение (м/с²), округли до десятых.",
            correct_answer=ans,
            explanation=f"v₀ = {fmt(v0_kmh)}/3,6 = {v0_ms} м/с; "
                        f"v = {fmt(v_kmh)}/3,6 = {v_ms} м/с; "
                        f"a = ({v_ms}−{v0_ms})/{t} ≈ {fmt(ans)} м/с²",
            trap="⚠️ км/ч → м/с (÷3,6).",
            formula="a = (v − v₀) / t",
            round_to_digits=1,
        )
    v0 = rng.randint(0, 5) * 10
    v = v0 + rng.randint(10, 40)
    a = rng.randint(2, 5)
    t_ans = round_to((v - v0) / a, 1)
    return Task(
        question=f"Самолёт разгоняется от {v0} м/с до {v} м/с с ускорением {a} м/с². "
                 f"Сколько времени длится разгон? Ответ в секундах, округли до десятых.",
        correct_answer=t_ans,
        explanation=f"t = (v−v₀)/a = ({v}−{v0})/{a} ≈ {fmt(t_ans)} с",
        trap="⚠️ Обратная задача — разность скоростей делим на ускорение.",
        formula="t = (v − v₀) / a",
        round_to_digits=1,
    )


def _gen_level_4(step: int, rng: random.Random) -> Task:
    """Скорость при равноускоренном: v = v₀ + a·t."""
    if step <= 3:
        v0 = rng.randint(0, 10) * 5
        a = rng.randint(1, 5)
        t = rng.randint(2, 10)
        ans = v0 + a * t
        return Task(
            question=f"Начальная скорость {v0} м/с, ускорение {a} м/с². "
                     f"Какова скорость через {t} с?",
            correct_answer=ans,
            explanation=f"v = v₀ + a·t = {v0} + {a}·{t} = {ans} м/с",
            trap="⚠️ Всё в СИ.",
            is_choice=True,
            options=make_choice_options(ans, 0, [v0 + a, v0 * t, v0 + a * t * 2]),
            formula="v = v₀ + a · t",
            round_to_digits=0,
        )
    if step <= 6:
        v0 = rng.randint(0, 10) * 5
        a = rng.randint(1, 5)
        t = rng.randint(2, 10)
        ans = v0 + a * t
        return Task(
            question=f"Начальная скорость {v0} м/с, ускорение {a} м/с². "
                     f"Какова скорость через {t} с? Ответ в м/с.",
            correct_answer=ans,
            explanation=f"v = {v0} + {a}·{t} = {ans} м/с",
            trap="⚠️ Всё в СИ.",
            formula="v = v₀ + a · t",
            round_to_digits=0,
        )
    if step <= 8:
        v0 = rng.randint(0, 10) * 5
        a = rng.randint(1, 5)
        t = rng.randint(2, 10)
        v_ms = v0 + a * t
        ans_kmh = round_to(v_ms * KMH_PER_MS, 0)
        return Task(
            question=f"Начальная скорость {v0} м/с, ускорение {a} м/с². "
                     f"Какова скорость через {t} с? Ответ в км/ч (округли до целых).",
            correct_answer=ans_kmh,
            explanation=f"v = {v0} + {a}·{t} = {v_ms} м/с; "
                        f"в км/ч: {v_ms}·3,6 = {fmt(ans_kmh)} км/ч",
            trap="⚠️ Сначала в СИ, потом ×3,6 для км/ч.",
            formula="v = v₀ + a · t",
            round_to_digits=0,
        )
    v0 = rng.randint(0, 10) * 5
    v = v0 + rng.randint(10, 30)
    t = rng.randint(2, 10)
    a_ans = round_to((v - v0) / t, 1)
    return Task(
        question=f"Начальная скорость {v0} м/с, конечная {v} м/с за {t} с. "
                 f"Найдите ускорение (м/с²), округли до десятых.",
        correct_answer=a_ans,
        explanation=f"a = (v−v₀)/t = ({v}−{v0})/{t} ≈ {fmt(a_ans)} м/с²",
        trap="⚠️ Выражаем a из v = v₀ + at.",
        formula="a = (v − v₀) / t",
        round_to_digits=1,
    )


def _gen_level_5(step: int, rng: random.Random) -> Task:
    """Длина разбега: s = v₀t + a t²/2."""
    if step <= 3:
        v0 = rng.randint(0, 5) * 10
        a = rng.randint(2, 6)
        t = rng.randint(2, 8)
        ans = v0 * t + a * t * t / 2
        return Task(
            question=f"Самолёт начинает разбег со скоростью {v0} м/с и ускорением "
                     f"{a} м/с². Какую дистанцию он пройдёт за {t} с?",
            correct_answer=ans,
            explanation=f"s = v₀t + at²/2 = {v0}·{t} + {a}·{t}²/2 = {fmt(ans)} м",
            trap="⚠️ Всё в СИ.",
            is_choice=True,
            options=make_choice_options(ans, 0, [ans + 10, ans - 5, ans * 2]),
            formula="s = v₀t + a t²/2",
            round_to_digits=0,
        )
    if step <= 6:
        v0 = rng.randint(0, 5) * 10
        a = rng.randint(2, 6)
        t = rng.randint(2, 8)
        ans = v0 * t + a * t * t / 2
        return Task(
            question=f"Самолёт начинает разбег со скоростью {v0} м/с и ускорением "
                     f"{a} м/с². Какую дистанцию он пройдёт за {t} с? Ответ в метрах.",
            correct_answer=ans,
            explanation=f"s = {v0}·{t} + {a}·{t}²/2 = {fmt(ans)} м",
            trap="⚠️ Всё в СИ.",
            formula="s = v₀t + a t²/2",
            round_to_digits=0,
        )
    if step <= 8:
        v0 = rng.randint(0, 5) * 10
        a = rng.randint(2, 6)
        t_min = rng.randint(1, 3)
        t_s = t_min * 60
        ans = v0 * t_s + a * t_s * t_s / 2
        return Task(
            question=f"Самолёт начинает разбег со скоростью {v0} м/с и ускорением "
                     f"{a} м/с². Какую дистанцию он пройдёт за {t_min} мин? Ответ в метрах.",
            correct_answer=ans,
            explanation=f"t = {t_min} мин = {t_s} с; "
                        f"s = {v0}·{t_s} + {a}·{t_s}²/2 = {fmt(ans)} м",
            trap="⚠️ Минуты → секунды (×60).",
            formula="s = v₀t + a t²/2",
            round_to_digits=0,
        )
    v0 = rng.randint(0, 5) * 10
    a = rng.randint(2, 6)
    t = rng.randint(2, 8)
    s_ans = v0 * t + a * t * t / 2
    v0_ans = round_to((s_ans - a * t * t / 2) / t, 1)
    return Task(
        question=f"Самолёт за {t} с разбега с ускорением {a} м/с² прошёл {fmt(s_ans)} м. "
                 f"Найдите начальную скорость (м/с), округли до десятых.",
        correct_answer=v0_ans,
        explanation=f"v₀ = (s − at²/2)/t = ({fmt(s_ans)} − {fmt(a*t*t/2)})/{t} ≈ {fmt(v0_ans)} м/с",
        trap="⚠️ Выражаем v₀ из формулы пути.",
        formula="v₀ = (s − a t²/2) / t",
        round_to_digits=1,
    )


def _gen_level_6(step: int, rng: random.Random) -> Task:
    """Путь без времени: s = (v² − v₀²) / (2a)."""
    a = rng.randint(2, 5)
    t0 = rng.randint(0, 3)
    t1 = t0 + rng.randint(2, 6)
    v0 = a * t0
    v = a * t1
    ans = round_to((v * v - v0 * v0) / (2 * a), 1)

    if step <= 3:
        return Task(
            question=f"Самолёт увеличил скорость с {v0} м/с до {v} м/с с ускорением "
                     f"{a} м/с². Найдите путь (м), округли до десятых.",
            correct_answer=ans,
            explanation=f"s = (v²−v₀²)/(2a) = ({v*v}−{v0*v0})/{2*a} ≈ {fmt(ans)} м",
            trap="⚠️ Возводим скорости в квадрат.",
            is_choice=True,
            options=make_choice_options(ans, 1, [ans + 20, ans / 2, ans * 1.5]),
            formula="s = (v² − v₀²) / (2a)",
            round_to_digits=1,
        )
    if step <= 6:
        return Task(
            question=f"Самолёт увеличил скорость с {v0} м/с до {v} м/с с ускорением "
                     f"{a} м/с². Найдите путь (м), округли до десятых.",
            correct_answer=ans,
            explanation=f"s = ({v*v}−{v0*v0})/{2*a} ≈ {fmt(ans)} м",
            trap="⚠️ Формула без времени — разность квадратов скоростей.",
            formula="s = (v² − v₀²) / (2a)",
            round_to_digits=1,
        )
    if step <= 8:
        v0_ms = a * t0
        v_ms = a * t1
        v0_kmh = round_to(v0_ms * KMH_PER_MS, 0)
        v_kmh = round_to(v_ms * KMH_PER_MS, 0)
        ans2 = round_to((v_ms * v_ms - v0_ms * v0_ms) / (2 * a), 1)
        return Task(
            question=f"Самолёт увеличил скорость с {fmt(v0_kmh)} км/ч до {fmt(v_kmh)} км/ч "
                     f"с ускорением {a} м/с². Найдите путь (м), округли до десятых.",
            correct_answer=ans2,
            explanation=f"v₀ = {fmt(v0_kmh)}/3,6 = {v0_ms} м/с; "
                        f"v = {fmt(v_kmh)}/3,6 = {v_ms} м/с; s ≈ {fmt(ans2)} м",
            trap="⚠️ км/ч → м/с (÷3,6).",
            formula="s = (v² − v₀²) / (2a)",
            round_to_digits=1,
        )
    v0 = rng.randint(0, 5) * 10
    a = rng.randint(2, 5)
    s = rng.randint(20, 100) * 10
    v_ans = round_to(math.sqrt(v0 * v0 + 2 * a * s), 1)
    return Task(
        question=f"Самолёт увеличил скорость с {v0} м/с, пройдя {s} м с ускорением "
                 f"{a} м/с². Найдите конечную скорость (м/с), округли до десятых.",
        correct_answer=v_ans,
        explanation=f"v = √(v₀² + 2·a·s) = √({v0*v0} + 2·{a}·{s}) = √({v0*v0 + 2*a*s}) ≈ {fmt(v_ans)} м/с",
        trap="⚠️ Обратная задача — извлекаем корень.",
        formula="v = √(v₀² + 2 a s)",
        round_to_digits=1,
    )


def _gen_level_7(step: int, rng: random.Random) -> Task:
    """Свободное падение: h = g t² / 2."""
    if step <= 3:
        t = rng.randint(2, 6)
        ans = G * t * t / 2
        return Task(
            question=f"Груз сброшен с самолёта. Сколько метров он пролетит за {t} с "
                     f"свободного падения? (g = 10 м/с²)",
            correct_answer=ans,
            explanation=f"h = gt²/2 = 10·{t}²/2 = {fmt(ans)} м",
            trap="⚠️ g = 10 м/с².",
            is_choice=True,
            options=make_choice_options(ans, 0, [ans / 2, ans * 2, ans + G]),
            formula="h = g t² / 2",
            round_to_digits=0,
        )
    if step <= 6:
        t = rng.randint(2, 6)
        ans = G * t * t / 2
        return Task(
            question=f"Груз сброшен с самолёта. Сколько метров он пролетит за {t} с "
                     f"свободного падения? (g = 10 м/с²)",
            correct_answer=ans,
            explanation=f"h = 10·{t}²/2 = {fmt(ans)} м",
            trap="⚠️ g = 10 м/с².",
            formula="h = g t² / 2",
            round_to_digits=0,
        )
    if step <= 8:
        t_min = rng.randint(1, 3)
        t = t_min * 60
        ans = G * t * t / 2
        return Task(
            question=f"Груз сброшен с самолёта. Сколько метров он пролетит за {t_min} мин "
                     f"свободного падения? (g = 10 м/с²)",
            correct_answer=ans,
            explanation=f"t = {t_min} мин = {t} с; h = 10·{t}²/2 = {fmt(ans)} м",
            trap="⚠️ Минуты → секунды (×60).",
            formula="h = g t² / 2",
            round_to_digits=0,
        )
    t_ans = rng.randint(2, 6)
    h = G * t_ans * t_ans / 2
    return Task(
        question=f"Груз сброшен с высоты {h} м. Сколько секунд он будет падать? "
                 f"(g = 10 м/с²)",
        correct_answer=t_ans,
        explanation=f"t = √(2h/g) = √(2·{h}/10) = √({2*h/10}) = {t_ans} с",
        trap="⚠️ Обратная задача — извлекаем корень.",
        formula="t = √(2h/g)",
        round_to_digits=0,
    )


def _gen_level_8(step: int, rng: random.Random) -> Task:
    """Горизонтальный бросок: L = v₀ √(2h/g)."""
    t_fall = rng.randint(2, 5)
    h = G * t_fall * t_fall / 2
    v0 = rng.randint(5, 20) * 5
    ans = v0 * t_fall

    if step <= 3:
        return Task(
            question=f"Самолёт летит горизонтально со скоростью {v0} м/с на высоте {h} м. "
                     f"Найдите дальность полёта груза (м). g = 10 м/с².",
            correct_answer=ans,
            explanation=f"t = √(2h/g) = √(2·{h}/10) = {t_fall} с; "
                        f"L = v₀·t = {v0}·{t_fall} = {ans} м",
            trap="⚠️ Время падения зависит только от высоты.",
            is_choice=True,
            options=make_choice_options(ans, 0, [ans * 2, ans / 2, ans + 10]),
            formula="L = v₀ √(2h/g)",
            round_to_digits=0,
        )
    if step <= 6:
        return Task(
            question=f"Самолёт летит горизонтально со скоростью {v0} м/с на высоте {h} м. "
                     f"Найдите дальность полёта груза (м). g = 10 м/с².",
            correct_answer=ans,
            explanation=f"t = {t_fall} с; L = {v0}·{t_fall} = {ans} м",
            trap="⚠️ Время падения зависит только от высоты.",
            formula="L = v₀ √(2h/g)",
            round_to_digits=0,
        )
    if step <= 8:
        v0_ms = rng.randint(20, 80)
        v0_kmh = round_to(v0_ms * KMH_PER_MS, 0)
        ans2 = v0_ms * t_fall
        return Task(
            question=f"Самолёт летит горизонтально со скоростью {fmt(v0_kmh)} км/ч "
                     f"на высоте {h} м. Найдите дальность полёта груза (м). "
                     f"g = 10 м/с², округли до целых.",
            correct_answer=ans2,
            explanation=f"v₀ = {fmt(v0_kmh)}/3,6 = {v0_ms} м/с; "
                        f"t = {t_fall} с; L = {v0_ms}·{t_fall} = {ans2} м",
            trap="⚠️ км/ч → м/с (÷3,6).",
            formula="L = v₀ √(2h/g)",
            round_to_digits=0,
        )
    v0_ans = round_to(ans / t_fall, 1)
    return Task(
        question=f"Самолёт летит горизонтально на высоте {h} м. Груз упал на расстоянии "
                 f"{fmt(ans)} м от точки сброса. Найдите скорость самолёта (м/с), "
                 f"округли до десятых. g = 10 м/с².",
        correct_answer=v0_ans,
        explanation=f"t = {t_fall} с; v₀ = L/t = {fmt(ans)}/{t_fall} = {fmt(v0_ans)} м/с",
        trap="⚠️ Делим дальность на время падения.",
        formula="v₀ = L / t",
        round_to_digits=1,
    )


def _gen_level_9(step: int, rng: random.Random) -> Task:
    """Вращение винта: T = 1/ν, ω = 2πν."""
    nu_choices = [10, 20, 25, 40, 50, 100]
    nu = rng.choice(nu_choices)
    T = round_to(1 / nu, 3)
    omega = round_to(2 * PI * nu, 1)

    if step <= 3:
        return Task(
            question=f"Частота вращения винта {nu} Гц. Найдите период (с). "
                     f"Округли до тысячных.",
            correct_answer=T,
            explanation=f"T = 1/ν = 1/{nu} = {fmt(T)} с",
            trap="⚠️ Период — это 1/частота.",
            is_choice=True,
            options=make_choice_options(T, 3, [T * 2, 1 / (nu * 2), 2 / nu]),
            formula="T = 1 / ν",
            round_to_digits=3,
        )
    if step <= 6:
        if step % 2 == 1:
            return Task(
                question=f"Частота вращения винта {nu} Гц. Найдите период (с). "
                         f"Округли до тысячных.",
                correct_answer=T,
                explanation=f"T = 1/{nu} = {fmt(T)} с",
                trap="⚠️ Период — это 1/частота.",
                formula="T = 1 / ν",
                round_to_digits=3,
            )
        return Task(
            question=f"Частота вращения винта {nu} Гц. Найдите угловую скорость ω (рад/с). "
                     f"π ≈ 3,14, округли до десятых.",
            correct_answer=omega,
            explanation=f"ω = 2πν = 2·3,14·{nu} = {fmt(omega)} рад/с",
            trap="⚠️ π = 3,14 (не math.pi).",
            formula="ω = 2πν",
            round_to_digits=1,
        )
    if step <= 8:
        nu_rpm = rng.randint(1, 5) * 600
        nu_hz = nu_rpm / 60
        T_ans = round_to(1 / nu_hz, 3)
        return Task(
            question=f"Винт вращается с частотой {nu_rpm} об/мин. "
                     f"Найдите период вращения (с). Округли до тысячных.",
            correct_answer=T_ans,
            explanation=f"ν = {nu_rpm}/60 = {fmt(nu_hz)} Гц; T = 1/{fmt(nu_hz)} = {fmt(T_ans)} с",
            trap="⚠️ об/мин → Гц (÷60).",
            formula="T = 1 / ν",
            round_to_digits=3,
        )
    T_ans = rng.choice([0.02, 0.04, 0.05, 0.1])
    nu_ans = round_to(1 / T_ans, 1)
    return Task(
        question=f"Период вращения винта {fmt(T_ans)} с. "
                 f"Найдите частоту вращения (Гц), округли до десятых.",
        correct_answer=nu_ans,
        explanation=f"ν = 1/T = 1/{fmt(T_ans)} = {fmt(nu_ans)} Гц",
        trap="⚠️ Частота = 1/период.",
        formula="ν = 1 / T",
        round_to_digits=1,
    )


def _gen_level_10(step: int, rng: random.Random) -> Task:
    """Линейная скорость лопасти: v = ω · R."""
    if step <= 3:
        omega = rng.randint(5, 30)
        R = rng.randint(1, 5)
        ans = omega * R
        return Task(
            question=f"Угловая скорость {omega} рад/с, радиус лопасти {R} м. "
                     f"Найдите линейную скорость конца лопасти (м/с).",
            correct_answer=ans,
            explanation=f"v = ω·R = {omega}·{R} = {ans} м/с",
            trap="⚠️ Всё в СИ.",
            is_choice=True,
            options=make_choice_options(ans, 0, [ans * 2, omega + R, ans / 2]),
            formula="v = ω · R",
            round_to_digits=0,
        )
    if step <= 6:
        omega = rng.randint(5, 30)
        R = rng.randint(1, 5)
        ans = omega * R
        return Task(
            question=f"Угловая скорость {omega} рад/с, радиус лопасти {R} м. "
                     f"Найдите линейную скорость конца лопасти (м/с).",
            correct_answer=ans,
            explanation=f"v = ω·R = {omega}·{R} = {ans} м/с",
            trap="⚠️ Всё в СИ.",
            formula="v = ω · R",
            round_to_digits=0,
        )
    if step <= 8:
        omega = rng.randint(5, 30)
        R_cm = rng.randint(50, 300)
        R_m = R_cm / 100
        ans = round_to(omega * R_m, 1)
        return Task(
            question=f"Угловая скорость {omega} рад/с, радиус лопасти {R_cm} см. "
                     f"Найдите линейную скорость конца лопасти (м/с), округли до десятых.",
            correct_answer=ans,
            explanation=f"R = {R_cm} см = {fmt(R_m)} м; v = {omega}·{fmt(R_m)} = {fmt(ans)} м/с",
            trap="⚠️ см → м (÷100).",
            formula="v = ω · R",
            round_to_digits=1,
        )
    omega = rng.randint(5, 30)
    R_ans = rng.randint(1, 5)
    v = omega * R_ans
    return Task(
        question=f"Линейная скорость конца лопасти {v} м/с при угловой скорости "
                 f"{omega} рад/с. Найдите радиус лопасти (м).",
        correct_answer=R_ans,
        explanation=f"R = v/ω = {v}/{omega} = {R_ans} м",
        trap="⚠️ Делим скорость на угловую.",
        formula="R = v / ω",
        round_to_digits=0,
    )


def _gen_level_11(step: int, rng: random.Random) -> Task:
    """Центростремительное ускорение: a_ц = v² / R."""
    if step <= 3:
        v = rng.randint(10, 50) * 2
        R = rng.randint(5, 20) * 10
        ans = round_to(v * v / R, 1)
        return Task(
            question=f"Самолёт выполняет вираж со скоростью {v} м/с по радиусу {R} м. "
                     f"Найдите центростремительное ускорение (м/с²), округли до десятых.",
            correct_answer=ans,
            explanation=f"a_ц = v²/R = {v}²/{R} ≈ {fmt(ans)} м/с²",
            trap="⚠️ Скорость в квадрат.",
            is_choice=True,
            options=make_choice_options(ans, 1, [ans * 2, ans / 2, v / R]),
            formula="a_ц = v² / R",
            round_to_digits=1,
        )
    if step <= 6:
        v = rng.randint(10, 50) * 2
        R = rng.randint(5, 20) * 10
        ans = round_to(v * v / R, 1)
        return Task(
            question=f"Самолёт выполняет вираж со скоростью {v} м/с по радиусу {R} м. "
                     f"Найдите центростремительное ускорение (м/с²), округли до десятых.",
            correct_answer=ans,
            explanation=f"a_ц = {v}²/{R} ≈ {fmt(ans)} м/с²",
            trap="⚠️ Скорость в квадрат.",
            formula="a_ц = v² / R",
            round_to_digits=1,
        )
    if step <= 8:
        v = rng.randint(10, 50) * 2
        R_km = rng.randint(1, 10)
        R = R_km * 1000
        ans = round_to(v * v / R, 2)
        return Task(
            question=f"Самолёт выполняет вираж со скоростью {v} м/с по радиусу {R_km} км. "
                     f"Найдите центростремительное ускорение (м/с²), округли до сотых.",
            correct_answer=ans,
            explanation=f"R = {R_km} км = {R} м; a_ц = {v}²/{R} ≈ {fmt(ans)} м/с²",
            trap="⚠️ км → м (×1000).",
            formula="a_ц = v² / R",
            round_to_digits=2,
        )
    R = rng.randint(5, 20) * 10
    a = rng.randint(2, 10)
    v_ans = round_to(math.sqrt(a * R), 1)
    return Task(
        question=f"Центростремительное ускорение на вираже {a} м/с² при радиусе {R} м. "
                 f"Найдите скорость самолёта (м/с), округли до десятых.",
        correct_answer=v_ans,
        explanation=f"v = √(a_ц·R) = √({a}·{R}) ≈ {fmt(v_ans)} м/с",
        trap="⚠️ Извлекаем корень.",
        formula="v = √(a_ц · R)",
        round_to_digits=1,
    )


def _gen_level_12(step: int, rng: random.Random) -> Task:
    """Плотность: ρ = m / V."""
    if step <= 3:
        m = rng.randint(1, 20) * 100
        V = rng.randint(1, 5)
        ans = round_to(m / V, 2)
        return Task(
            question=f"Масса авиатоплива {m} кг, объём {V} м³. "
                     f"Найдите плотность (кг/м³), округли до сотых.",
            correct_answer=ans,
            explanation=f"ρ = m/V = {m}/{V} = {fmt(ans)} кг/м³",
            trap="⚠️ Всё в СИ.",
            is_choice=True,
            options=make_choice_options(ans, 2, [ans * 2, m + V, ans / 2]),
            formula="ρ = m / V",
            round_to_digits=2,
        )
    if step <= 6:
        m = rng.randint(1, 20) * 100
        V = rng.randint(1, 5)
        ans = round_to(m / V, 2)
        return Task(
            question=f"Масса авиатоплива {m} кг, объём {V} м³. "
                     f"Найдите плотность (кг/м³), округли до сотых.",
            correct_answer=ans,
            explanation=f"ρ = {m}/{V} = {fmt(ans)} кг/м³",
            trap="⚠️ Всё в СИ.",
            formula="ρ = m / V",
            round_to_digits=2,
        )
    if step <= 8:
        m_t = rng.randint(1, 10)
        m = m_t * 1000
        V = rng.randint(1, 5)
        ans = round_to(m / V, 2)
        return Task(
            question=f"Масса авиатоплива {m_t} т, объём {V} м³. "
                     f"Найдите плотность (кг/м³), округли до сотых.",
            correct_answer=ans,
            explanation=f"m = {m_t} т = {m} кг; ρ = {m}/{V} = {fmt(ans)} кг/м³",
            trap="⚠️ Тонны → кг (×1000).",
            formula="ρ = m / V",
            round_to_digits=2,
        )
    rho = rng.randint(5, 20) * 100
    m = rng.randint(1, 10) * 100
    V_ans = round_to(m / rho, 3)
    return Task(
        question=f"Масса авиатоплива {m} кг, плотность {rho} кг/м³. "
                 f"Найдите объём (м³), округли до тысячных.",
        correct_answer=V_ans,
        explanation=f"V = m/ρ = {m}/{rho} = {fmt(V_ans)} м³",
        trap="⚠️ Делим массу на плотность.",
        formula="V = m / ρ",
        round_to_digits=3,
    )


def _gen_level_13(step: int, rng: random.Random) -> Task:
    """Сила тяжести: F = m · g."""
    if step <= 3:
        m = rng.randint(1, 20) * 100
        ans = m * G
        return Task(
            question=f"Масса самолёта {m} кг. Найдите силу тяжести (Н). g = 10 м/с².",
            correct_answer=ans,
            explanation=f"F = m·g = {m}·10 = {ans} Н",
            trap="⚠️ g = 10 м/с².",
            is_choice=True,
            options=make_choice_options(ans, 0, [ans / 2, m + G, ans * 2]),
            formula="F = m · g",
            round_to_digits=0,
        )
    if step <= 6:
        m = rng.randint(1, 20) * 100
        ans = m * G
        return Task(
            question=f"Масса самолёта {m} кг. Найдите силу тяжести (Н). g = 10 м/с².",
            correct_answer=ans,
            explanation=f"F = {m}·10 = {ans} Н",
            trap="⚠️ g = 10 м/с².",
            formula="F = m · g",
            round_to_digits=0,
        )
    if step <= 8:
        m_t = rng.randint(1, 20)
        m = m_t * 1000
        ans = m * G
        return Task(
            question=f"Масса самолёта {m_t} т. Найдите силу тяжести (Н). g = 10 м/с².",
            correct_answer=ans,
            explanation=f"m = {m_t} т = {m} кг; F = {m}·10 = {ans} Н",
            trap="⚠️ Тонны → кг (×1000).",
            formula="F = m · g",
            round_to_digits=0,
        )
    F_ans = rng.randint(1, 10) * 1000
    m_ans = round_to(F_ans / G, 0)
    return Task(
        question=f"Сила тяжести самолёта {F_ans} Н. Найдите его массу (кг). g = 10 м/с².",
        correct_answer=m_ans,
        explanation=f"m = F/g = {F_ans}/10 = {fmt(m_ans)} кг",
        trap="⚠️ Делим силу на g.",
        formula="m = F / g",
        round_to_digits=0,
    )


def _gen_level_14(step: int, rng: random.Random) -> Task:
    """Второй закон Ньютона: F_тяги − F_сопр = m·a."""
    if step <= 3:
        m = rng.randint(1, 10) * 100
        a = rng.randint(1, 5)
        F_c = rng.randint(1, 5) * 100
        ans = m * a + F_c
        return Task(
            question=f"Самолёт массой {m} кг разгоняется с ускорением {a} м/с². "
                     f"Сила сопротивления {F_c} Н. Найдите силу тяги (Н).",
            correct_answer=ans,
            explanation=f"F_тяги = m·a + F_сопр = {m}·{a} + {F_c} = {ans} Н",
            trap="⚠️ Всё в СИ.",
            is_choice=True,
            options=make_choice_options(ans, 0, [ans + 100, m * a, F_c]),
            formula="F_тяги = m a + F_сопр",
            round_to_digits=0,
        )
    if step <= 6:
        m = rng.randint(1, 10) * 100
        a = rng.randint(1, 5)
        F_c = rng.randint(1, 5) * 100
        ans = m * a + F_c
        return Task(
            question=f"Самолёт массой {m} кг разгоняется с ускорением {a} м/с². "
                     f"Сила сопротивления {F_c} Н. Найдите силу тяги (Н).",
            correct_answer=ans,
            explanation=f"F_тяги = {m*a} + {F_c} = {ans} Н",
            trap="⚠️ Всё в СИ.",
            formula="F_тяги = m a + F_сопр",
            round_to_digits=0,
        )
    if step <= 8:
        m_t = rng.randint(1, 5)
        m = m_t * 1000
        a = rng.randint(1, 5)
        F_c = rng.randint(1, 5) * 100
        ans = m * a + F_c
        return Task(
            question=f"Самолёт массой {m_t} т разгоняется с ускорением {a} м/с². "
                     f"Сила сопротивления {F_c} Н. Найдите силу тяги (Н).",
            correct_answer=ans,
            explanation=f"m = {m_t} т = {m} кг; F_тяги = {m}·{a} + {F_c} = {ans} Н",
            trap="⚠️ Тонны → кг (×1000).",
            formula="F_тяги = m a + F_сопр",
            round_to_digits=0,
        )
    m = rng.randint(1, 10) * 100
    F_thrust = rng.randint(10, 30) * 100
    F_c = rng.randint(1, 5) * 100
    a_ans = round_to((F_thrust - F_c) / m, 2)
    return Task(
        question=f"Самолёт массой {m} кг. Сила тяги {F_thrust} Н, сила сопротивления "
                 f"{F_c} Н. Найдите ускорение (м/с²), округли до сотых.",
        correct_answer=a_ans,
        explanation=f"a = (F_тяги − F_сопр)/m = ({F_thrust}−{F_c})/{m} = {fmt(a_ans)} м/с²",
        trap="⚠️ Делим равнодействующую на массу.",
        formula="a = (F_тяги − F_сопр) / m",
        round_to_digits=2,
    )


def _gen_level_15(step: int, rng: random.Random) -> Task:
    """Сила трения: F_тр = μ · N = μ m g."""
    mu = rng.choice([0.02, 0.03, 0.04, 0.05, 0.1])

    if step <= 3:
        m = rng.randint(100, 1000) * 10
        ans = round_to(mu * m * G, 0)
        return Task(
            question=f"Коэффициент трения μ = {fmt(mu)}, масса самолёта {m} кг. "
                     f"Найдите силу трения (Н). g = 10 м/с².",
            correct_answer=ans,
            explanation=f"N = {m}·10 = {m*G} Н; F_тр = {fmt(mu)}·{m*G} = {fmt(ans)} Н",
            trap="⚠️ N = mg для горизонтальной ВПП.",
            is_choice=True,
            options=make_choice_options(ans, 0, [ans * 2, mu * 1000, m * G]),
            formula="F_тр = μ · m · g",
            round_to_digits=0,
        )
    if step <= 6:
        m = rng.randint(100, 1000) * 10
        ans = round_to(mu * m * G, 0)
        return Task(
            question=f"Коэффициент трения μ = {fmt(mu)}, масса самолёта {m} кг. "
                     f"Найдите силу трения (Н). g = 10 м/с².",
            correct_answer=ans,
            explanation=f"N = {m*G} Н; F_тр = {fmt(mu)}·{m*G} = {fmt(ans)} Н",
            trap="⚠️ N = mg.",
            formula="F_тр = μ · m · g",
            round_to_digits=0,
        )
    if step <= 8:
        m_t = rng.randint(1, 10)
        m = m_t * 1000
        ans = round_to(mu * m * G, 0)
        return Task(
            question=f"Коэффициент трения μ = {fmt(mu)}, масса самолёта {m_t} т. "
                     f"Найдите силу трения (Н). g = 10 м/с².",
            correct_answer=ans,
            explanation=f"m = {m_t} т = {m} кг; F_тр = {fmt(mu)}·{m*G} = {fmt(ans)} Н",
            trap="⚠️ Тонны → кг (×1000).",
            formula="F_тр = μ · m · g",
            round_to_digits=0,
        )
    m = rng.randint(100, 1000) * 10
    mu_clean = rng.choice([0.02, 0.03, 0.04, 0.05, 0.1])
    F_clean = round_to(mu_clean * m * G, 0)
    return Task(
        question=f"Самолёт массой {m} кг. Сила трения {fmt(F_clean)} Н. "
                 f"Найдите коэффициент трения μ. g = 10 м/с².",
        correct_answer=mu_clean,
        explanation=f"N = {m*G} Н; μ = F_тр/N = {fmt(F_clean)}/{m*G} = {fmt(mu_clean)}",
        trap="⚠️ Делим силу трения на нормальную силу.",
        formula="μ = F_тр / (m g)",
        round_to_digits=2,
    )


def _gen_level_16(step: int, rng: random.Random) -> Task:
    """Давление: p = F / S."""
    if step <= 3:
        F = rng.randint(100, 1000) * 10
        S = rng.randint(1, 10) * 0.01
        ans = round_to(F / S, 0)
        return Task(
            question=f"Сила давления на крыло {F} Н, площадь крыла {fmt(S)} м². "
                     f"Найдите давление (Па).",
            correct_answer=ans,
            explanation=f"p = F/S = {F}/{fmt(S)} = {fmt(ans)} Па",
            trap="⚠️ Всё в СИ.",
            is_choice=True,
            options=make_choice_options(ans, 0, [ans * 2, F + S, ans / 2]),
            formula="p = F / S",
            round_to_digits=0,
        )
    if step <= 6:
        F = rng.randint(100, 1000) * 10
        S = rng.randint(1, 10) * 0.01
        ans = round_to(F / S, 0)
        return Task(
            question=f"Сила давления на крыло {F} Н, площадь крыла {fmt(S)} м². "
                     f"Найдите давление (Па).",
            correct_answer=ans,
            explanation=f"p = {F}/{fmt(S)} = {fmt(ans)} Па",
            trap="⚠️ Всё в СИ.",
            formula="p = F / S",
            round_to_digits=0,
        )
    if step <= 8:
        F = rng.randint(100, 1000) * 10
        S_cm2 = rng.randint(100, 1000)
        S_m2 = S_cm2 / 10000
        ans = round_to(F / S_m2, 0)
        return Task(
            question=f"Сила давления на крыло {F} Н, площадь крыла {S_cm2} см². "
                     f"Найдите давление (Па).",
            correct_answer=ans,
            explanation=f"S = {S_cm2} см² = {fmt(S_m2)} м²; p = {F}/{fmt(S_m2)} = {fmt(ans)} Па",
            trap="⚠️ см² → м² (÷10 000).",
            formula="p = F / S",
            round_to_digits=0,
        )
    p_ans = rng.randint(100, 1000) * 100
    F_ans = rng.randint(100, 1000) * 10
    S_ans = round_to(F_ans / p_ans, 4)
    return Task(
        question=f"Давление на крыло {p_ans} Па при силе {F_ans} Н. "
                 f"Найдите площадь крыла (м²), округли до 4 знаков.",
        correct_answer=S_ans,
        explanation=f"S = F/p = {F_ans}/{p_ans} = {fmt(S_ans)} м²",
        trap="⚠️ Делим силу на давление.",
        formula="S = F / p",
        round_to_digits=4,
    )


def _gen_level_17(step: int, rng: random.Random) -> Task:
    """Барометрический высотомер: p = ρ g h."""
    if step <= 3:
        rho = rng.randint(1, 3) * 1000
        h = rng.randint(1, 10)
        ans = rho * G * h
        return Task(
            question=f"Плотность жидкости {rho} кг/м³, высота столба {h} м. "
                     f"Найдите давление (Па). g = 10 м/с².",
            correct_answer=ans,
            explanation=f"p = ρ·g·h = {rho}·10·{h} = {fmt(ans)} Па",
            trap="⚠️ g = 10 м/с².",
            is_choice=True,
            options=make_choice_options(ans, 0, [ans / 2, ans * 2, rho * h]),
            formula="p = ρ g h",
            round_to_digits=0,
        )
    if step <= 6:
        rho = rng.randint(1, 3) * 1000
        h = rng.randint(1, 10)
        ans = rho * G * h
        return Task(
            question=f"Плотность жидкости {rho} кг/м³, высота столба {h} м. "
                     f"Найдите давление (Па). g = 10 м/с².",
            correct_answer=ans,
            explanation=f"p = {rho}·10·{h} = {fmt(ans)} Па",
            trap="⚠️ g = 10 м/с².",
            formula="p = ρ g h",
            round_to_digits=0,
        )
    if step <= 8:
        rho = rng.randint(1, 3) * 1000
        h_cm = rng.randint(100, 1000)
        h_m = h_cm / 100
        ans = round_to(rho * G * h_m, 0)
        return Task(
            question=f"Плотность жидкости {rho} кг/м³, высота столба {h_cm} см. "
                     f"Найдите давление (Па). g = 10 м/с².",
            correct_answer=ans,
            explanation=f"h = {h_cm} см = {fmt(h_m)} м; p = {rho}·10·{fmt(h_m)} = {fmt(ans)} Па",
            trap="⚠️ см → м (÷100).",
            formula="p = ρ g h",
            round_to_digits=0,
        )
    rho = rng.randint(1, 3) * 1000
    p_ans = rng.randint(1, 10) * 10000
    h_ans = round_to(p_ans / (rho * G), 2)
    return Task(
        question=f"Давление столба жидкости {p_ans} Па при плотности {rho} кг/м³. "
                 f"Найдите высоту столба (м), округли до сотых. g = 10 м/с².",
        correct_answer=h_ans,
        explanation=f"h = p/(ρ·g) = {p_ans}/({rho}·10) = {fmt(h_ans)} м",
        trap="⚠️ Делим давление на ρ·g.",
        formula="h = p / (ρ g)",
        round_to_digits=2,
    )


def _gen_level_18(step: int, rng: random.Random) -> Task:
    """Сила Архимеда для дирижаблей: F_A = ρ_возд g V."""
    if step <= 3:
        V = rng.randint(1, 10) * 100
        ans = round_to(RHO_AIR * G * V, 0)
        return Task(
            question=f"Объём дирижабля {V} м³. Найдите силу Архимеда (Н). "
                     f"ρ_возд = 1,2 кг/м³, g = 10 м/с².",
            correct_answer=ans,
            explanation=f"F_A = 1,2·10·{V} = {fmt(ans)} Н",
            trap="⚠️ ρ_возд = 1,2 кг/м³.",
            is_choice=True,
            options=make_choice_options(ans, 0, [ans * 2, RHO_AIR * V, ans / 2]),
            formula="F_A = ρ_возд g V",
            round_to_digits=0,
        )
    if step <= 6:
        V = rng.randint(1, 10) * 100
        ans = round_to(RHO_AIR * G * V, 0)
        return Task(
            question=f"Объём дирижабля {V} м³. Найдите силу Архимеда (Н). "
                     f"ρ_возд = 1,2 кг/м³, g = 10 м/с².",
            correct_answer=ans,
            explanation=f"F_A = 1,2·10·{V} = {fmt(ans)} Н",
            trap="⚠️ ρ_возд = 1,2 кг/м³.",
            formula="F_A = ρ_возд g V",
            round_to_digits=0,
        )
    if step <= 8:
        V_th = rng.randint(1, 10)
        V = V_th * 1000
        ans = round_to(RHO_AIR * G * V, 0)
        return Task(
            question=f"Объём дирижабля {V_th} тыс. м³. Найдите силу Архимеда (Н). "
                     f"ρ_возд = 1,2 кг/м³, g = 10 м/с².",
            correct_answer=ans,
            explanation=f"V = {V_th} тыс. м³ = {V} м³; F_A = 1,2·10·{V} = {fmt(ans)} Н",
            trap="⚠️ тыс. м³ → м³ (×1000).",
            formula="F_A = ρ_возд g V",
            round_to_digits=0,
        )
    V_ans = rng.randint(1, 10) * 100
    F_ans = round_to(RHO_AIR * G * V_ans, 0)
    return Task(
        question=f"Сила Архимеда для дирижабля {fmt(F_ans)} Н. Найдите его объём (м³). "
                 f"ρ_возд = 1,2 кг/м³, g = 10 м/с².",
        correct_answer=V_ans,
        explanation=f"V = F_A/(ρ·g) = {fmt(F_ans)}/(1,2·10) = {V_ans} м³",
        trap="⚠️ Делим силу на ρ·g.",
        formula="V = F_A / (ρ_возд g)",
        round_to_digits=0,
    )


def _gen_level_19(step: int, rng: random.Random) -> Task:
    """Импульс и реактивная тяга: p = m v, F Δt = Δp."""
    if step <= 3:
        m = rng.randint(1, 20) * 100
        v = rng.randint(5, 50) * 2
        ans = m * v
        return Task(
            question=f"Масса самолёта {m} кг, скорость {v} м/с. "
                     f"Найдите импульс (кг·м/с).",
            correct_answer=ans,
            explanation=f"p = m·v = {m}·{v} = {ans} кг·м/с",
            trap="⚠️ Всё в СИ.",
            is_choice=True,
            options=make_choice_options(ans, 0, [ans / 2, m + v, ans * 2]),
            formula="p = m · v",
            round_to_digits=0,
        )
    if step <= 6:
        F = rng.randint(100, 1000)
        dt = rng.randint(1, 5)
        ans = F * dt
        return Task(
            question=f"Сила тяги {F} Н действует {dt} с. "
                     f"Найдите изменение импульса (кг·м/с).",
            correct_answer=ans,
            explanation=f"Δp = F·Δt = {F}·{dt} = {ans} кг·м/с",
            trap="⚠️ Импульс силы = F·Δt.",
            formula="Δp = F · Δt",
            round_to_digits=0,
        )
    if step <= 8:
        m_t = rng.randint(1, 20)
        m = m_t * 1000
        v = rng.randint(5, 50) * 2
        ans = m * v
        return Task(
            question=f"Масса самолёта {m_t} т, скорость {v} м/с. "
                     f"Найдите импульс (кг·м/с).",
            correct_answer=ans,
            explanation=f"m = {m_t} т = {m} кг; p = {m}·{v} = {ans} кг·м/с",
            trap="⚠️ Тонны → кг (×1000).",
            formula="p = m · v",
            round_to_digits=0,
        )
    m = rng.randint(1, 20) * 100
    p_ans = rng.randint(10, 50) * 1000
    v_ans = round_to(p_ans / m, 2)
    return Task(
        question=f"Импульс самолёта {p_ans} кг·м/с при массе {m} кг. "
                 f"Найдите скорость (м/с), округли до сотых.",
        correct_answer=v_ans,
        explanation=f"v = p/m = {p_ans}/{m} = {fmt(v_ans)} м/с",
        trap="⚠️ Делим импульс на массу.",
        formula="v = p / m",
        round_to_digits=2,
    )


def _gen_level_20(step: int, rng: random.Random) -> Task:
    """Работа, мощность, КПД: A = F s, N = F v, η = A_пол/A_затр · 100%."""
    if step <= 3:
        F = rng.randint(100, 1000)
        d = rng.randint(10, 100)
        ans = F * d
        return Task(
            question=f"Тяга {F} Н, самолёт прошёл {d} м. Найдите работу (Дж).",
            correct_answer=ans,
            explanation=f"A = F·s = {F}·{d} = {ans} Дж",
            trap="⚠️ Всё в СИ.",
            is_choice=True,
            options=make_choice_options(ans, 0, [ans * 2, F + d, ans / 2]),
            formula="A = F · s",
            round_to_digits=0,
        )
    if step <= 5:
        F = rng.randint(100, 1000)
        v = rng.randint(10, 100)
        ans = F * v
        return Task(
            question=f"Тяга {F} Н, скорость {v} м/с. Найдите мощность (Вт).",
            correct_answer=ans,
            explanation=f"N = F·v = {F}·{v} = {ans} Вт",
            trap="⚠️ Всё в СИ.",
            formula="N = F · v",
            round_to_digits=0,
        )
    if step <= 7:
        A_p = rng.randint(10, 50) * 100
        A_z = A_p + rng.randint(5, 30) * 100
        ans = round_to(A_p / A_z * 100, 0)
        return Task(
            question=f"Полезная работа {A_p} Дж, затраченная {A_z} Дж. "
                     f"Найдите КПД (%). Ответ округли до целых.",
            correct_answer=ans,
            explanation=f"η = {A_p}/{A_z}·100% ≈ {fmt(round_to(A_p/A_z*100, 2))}% → {fmt(ans)}%",
            trap="⚠️ КПД = отношение работ × 100%.",
            formula="η = A_пол / A_затр · 100%",
            round_to_digits=0,
        )
    if step <= 8:
        F = rng.randint(100, 1000)
        v = rng.randint(10, 100)
        N = F * v
        ans_kw = round_to(N / 1000, 1)
        return Task(
            question=f"Тяга {F} Н, скорость {v} м/с. "
                     f"Найдите мощность (кВт), округли до десятых.",
            correct_answer=ans_kw,
            explanation=f"N = {F}·{v} = {N} Вт = {fmt(ans_kw)} кВт",
            trap="⚠️ Вт → кВт (÷1000).",
            formula="N = F · v",
            round_to_digits=1,
        )
    A_z = rng.randint(20, 60) * 100
    eta = rng.randint(30, 80)
    A_p = round_to(A_z * eta / 100, 0)
    real_eta = round_to(A_p / A_z * 100, 0)
    return Task(
        question=f"КПД двигателя {fmt(real_eta)}%. Затраченная работа {A_z} Дж. "
                 f"Найдите полезную работу (Дж).",
        correct_answer=A_p,
        explanation=f"A_пол = η·A_затр/100 = {fmt(real_eta)}·{A_z}/100 = {fmt(A_p)} Дж",
        trap="⚠️ Умножаем КПД на затраченную работу.",
        formula="A_пол = η · A_затр / 100",
        round_to_digits=0,
    )


# ============================================================
# РЕЕСТР УРОВНЕЙ
# ============================================================
LEVELS_META: list[dict[str, Any]] = [
    {"id": 1,  "name": "Равномерное движение",             "formula": "s = v · t",
     "history": "Галилей в 1638 году доказал: при равномерном движении путь пропорционален времени. В авиации это основа расчёта: s — путь (м), v — скорость (м/с), t — время (с)."},
    {"id": 2,  "name": "Средняя скорость",                 "formula": "v_ср = s_общ / t_общ",
     "history": "Понятие средней скорости ввёл Пьер Вариньон. На маршруте самолёт летит с разной скоростью, но средняя = весь путь / всё время. Нельзя усреднять скорости без учёта времени!"},
    {"id": 3,  "name": "Ускорение при разбеге",            "formula": "a = (v − v₀) / t",
     "history": "Ньютон в «Началах» (1687) определил ускорение как изменение скорости за время. При разбеге: a = (v − v₀)/t, v₀ — начальная скорость, v — скорость отрыва."},
    {"id": 4,  "name": "Скорость при равноускоренном",     "formula": "v = v₀ + a · t",
     "history": "Формула выведена из определения ускорения. При разгоне скорость растёт линейно: v = v₀ + a·t. В авиации важно знать скорость в любой момент разбега."},
    {"id": 5,  "name": "Длина разбега по ВПП",             "formula": "s = v₀t + a t²/2",
     "history": "Галилей доказал: путь при равноускоренном движении ∝ квадрату времени. Для разбега: s = v₀t + at²/2. Критично для расчёта длины ВПП!"},
    {"id": 6,  "name": "Путь без времени",                 "formula": "s = (v² − v₀²) / (2a)",
     "history": "Формула получена исключением времени из уравнений кинематики. Позволяет найти длину разбега, зная только скорости и ускорение."},
    {"id": 7,  "name": "Свободное падение груза",          "formula": "h = g t² / 2",
     "history": "Галилей экспериментально доказал: все тела падают с одинаковым ускорением g ≈ 9,8 м/с². Для сброса груза: h = gt²/2."},
    {"id": 8,  "name": "Горизонтальный бросок",            "formula": "L = v₀ √(2h/g)",
     "history": "Движение брошенного горизонтально тела — суперпозиция равномерного по горизонтали и свободного падения по вертикали. Дальность L = v₀√(2h/g)."},
    {"id": 9,  "name": "Вращение винта",                   "formula": "T = 1/ν, ω = 2πν",
     "history": "Связь периода и частоты вращения установлена в XVII веке. Для винта: T = 1/ν (период), ω = 2πν (угловая скорость). Частота ν — в герцах (Гц)."},
    {"id": 10, "name": "Линейная скорость лопасти",        "formula": "v = ω · R",
     "history": "При вращении винта каждая точка лопасти движется со скоростью v = ωR. Кончики лопастей могут достигать сверхзвуковых скоростей!"},
    {"id": 11, "name": "Центростремительное ускорение",    "formula": "a_ц = v² / R",
     "history": "Гюйгенс в 1673 году вывел формулу. При вираже: a_ц = v²/R, R — радиус виража. Перегрузка n = a_ц/g + 1."},
    {"id": 12, "name": "Плотность топлива и сплавов",      "formula": "ρ = m / V",
     "history": "Архимед ввёл понятие плотности. ρ = m/V — масса единицы объёма. Авиатопливо ρ ≈ 800 кг/м³, алюминиевые сплавы ρ ≈ 2700 кг/м³."},
    {"id": 13, "name": "Сила тяжести и перегрузка",        "formula": "F_тяж = m · g",
     "history": "Ньютон установил: сила тяжести ∝ массе, F = mg. Перегрузка n = F/mg. При взлёте n > 1, в невесомости n = 0."},
    {"id": 14, "name": "Второй закон Ньютона: тяга",       "formula": "F_тяги − F_сопр = m · a",
     "history": "Второй закон Ньютона (1687): равнодействующая = ma. Для самолёта: F_тяги − F_сопр = ma. Основа расчёта разгона и манёвров."},
    {"id": 15, "name": "Сила трения шасси",                "formula": "F_тр = μ · N",
     "history": "Закон Амонтона (1699): F_тр = μN. Для шасси N = mg, μ — коэффициент трения (0,02–0,05 для бетона)."},
    {"id": 16, "name": "Давление в гидросистеме",          "formula": "p = F / S",
     "history": "Паскаль (1653) сформулировал закон о передаче давления. p = F/S — давление (Па). В гидросистеме самолёта — до 300 атм."},
    {"id": 17, "name": "Барометрический высотомер",        "formula": "p = ρ g h",
     "history": "Торричелли (1643) изобрёл барометр. Давление столба: p = ρgh. В авиации высота определяется по атмосферному давлению."},
    {"id": 18, "name": "Сила Архимеда для дирижаблей",     "formula": "F_A = ρ_возд g V",
     "history": "Архимед открыл закон о выталкивающей силе. Для дирижабля F_A = ρ_возд gV. Подъёмная сила = F_A − mg."},
    {"id": 19, "name": "Импульс и реактивная тяга",        "formula": "p = m v, F Δt = Δp",
     "history": "Декарт и Ньютон ввели импульс. p = mv, импульс силы FΔt = Δp. Реактивная тяга: F = Δm/Δt · v_газа."},
    {"id": 20, "name": "Работа, мощность и КПД",           "formula": "A = F s, N = F v, η = A_пол/A_затр · 100%",
     "history": "Джоуль установил механический эквивалент теплоты. A = Fs, N = Fv, η = A_пол/A_затр ·100%. КПД авиадвигателя — 40–50%."},
]

GENERATORS = {
    1: _gen_level_1, 2: _gen_level_2, 3: _gen_level_3, 4: _gen_level_4,
    5: _gen_level_5, 6: _gen_level_6, 7: _gen_level_7, 8: _gen_level_8,
    9: _gen_level_9, 10: _gen_level_10, 11: _gen_level_11, 12: _gen_level_12,
    13: _gen_level_13, 14: _gen_level_14, 15: _gen_level_15, 16: _gen_level_16,
    17: _gen_level_17, 18: _gen_level_18, 19: _gen_level_19, 20: _gen_level_20,
}

LEVEL_META_BY_ID = {m["id"]: m for m in LEVELS_META}


def generate_task(level_id: int, step: int, rng: random.Random) -> Task:
    gen = GENERATORS.get(level_id)
    if gen is None:
        raise ValueError(f"Unknown level_id: {level_id}")
    if not (1 <= step <= 10):
        raise ValueError(f"step out of range: {step}")
    return gen(step, rng)


def check_answer(task: Task, raw_answer: str) -> bool:
    v = parse_user_answer(raw_answer)
    if v is None:
        return False
    return abs(v - task.correct_answer) <= tolerance_for(task.round_to_digits)


def describe_error(task: Task, raw_answer: str) -> dict[str, Any]:
    return {
        "question": task.question,
        "formula": task.formula,
        "explanation": task.explanation,
        "correct_answer": fmt(task.correct_answer),
        "trap": task.trap,
        "your_answer": raw_answer,
    }


def get_level_meta(level_id: int) -> dict[str, Any] | None:
    return LEVEL_META_BY_ID.get(level_id)
