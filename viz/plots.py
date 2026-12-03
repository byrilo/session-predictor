import textwrap

import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import Patch

# Цвета
COLOR_NORMAL = "#4c8bc4"
COLOR_BAD = "#d9534f"
COLOR_GOOD = "#5cb85c"

# Для торнадо: короткий прогон и одинаковый seed во всех прогонах,
# чтобы шум совпадал и разница вероятностей не была шумом
SENS_SIMULATIONS = 10000
SENS_SEED = 12345


# ---------- Расчёты по матрице результатов ----------
# results - матрица N x m из 0/1: results[t, i] = 1, если на итерации t сдан экзамен i

# Вероятность сдать экзамен i: доля итераций, где он сдан
def exam_probabilities(results):
    return results.mean(axis=0)


# Вероятность сдать всю сессию: доля итераций, где сданы все экзамены
def session_probability(results):
    return float(np.mean(results.all(axis=1)))


# P(K = k), k = 0..m, где K - сколько экзаменов сдано на итерации
def count_distribution(results):
    n, m = results.shape
    counts = np.bincount(results.sum(axis=1).astype(int), minlength=m + 1)
    return counts / n


# Аналитическое P(K = k), если экзамены независимы (распределение Пуассона-Бернулли)
# probs - вероятности сдачи каждого экзамена
def independent_distribution(probs):
    pmf = np.array([1.0])
    for p in probs:
        pmf = np.convolve(pmf, [1.0 - p, p])
    return pmf


# ---------- Диаграмма 1: вероятности по экзаменам ----------
def plot_exam_probabilities(session_params_list, results):
    probs = exam_probabilities(results)
    m = len(probs)

    labels = []
    for params in session_params_list:
        name = textwrap.fill(params["subject"], 16)
        labels.append(f"{name}\n({params['exam_type']}, сложн. {params['subject_rank']})")

    # Самый слабый экзамен выделяем цветом
    worst = int(np.argmin(probs))
    colors = [COLOR_BAD if (i == worst and m > 1) else COLOR_NORMAL for i in range(m)]

    fig = Figure(figsize=(8, 5), layout="constrained")
    ax = fig.add_subplot(111)
    ax.bar(range(m), probs, color=colors, edgecolor="black", width=0.7)

    for i, p in enumerate(probs):
        ax.text(i, p + 0.01, f"{p:.2f}", ha="center", va="bottom", fontsize=10)

    ax.set_xticks(range(m))
    ax.set_xticklabels(labels, fontsize=8 if m <= 6 else 7)
    ax.set_ylim(0, 1.1)
    ax.set_ylabel("Вероятность сдачи")
    ax.set_title("Вероятность сдачи по экзаменам")
    ax.grid(axis="y", linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)

    if m > 1:
        ax.legend(handles=[Patch(color=COLOR_BAD, label="Самый слабый экзамен")],
                  loc="lower right")
    return fig


# ---------- Диаграмма 2: распределение числа сданных экзаменов ----------
def plot_count_distribution(results):
    n, m = results.shape
    pmf = count_distribution(results)
    naive_pmf = independent_distribution(exam_probabilities(results))
    ks = np.arange(m + 1)

    # Столбец K = m (сдана вся сессия) выделяем зелёным
    colors = [COLOR_NORMAL] * m + [COLOR_GOOD]

    fig = Figure(figsize=(8, 5), layout="constrained")
    ax = fig.add_subplot(111)
    ax.bar(ks, pmf, width=0.8, color=colors, edgecolor="black",
           label="Монте-Карло (общая везучесть)")
    ax.plot(ks, naive_pmf, "o--", color="black",
            label="Независимые экзамены (аналитически)")

    # Подписи над столбцами, даже если столбец почти нулевой
    for k, p in zip(ks, pmf):
        ax.text(k, p + 0.005, f"{p * 100:.1f}%", ha="center", va="bottom", fontsize=9)

    ax.set_ylim(0, max(pmf.max(), naive_pmf.max()) * 1.4 + 0.02)
    ax.set_xticks(ks)
    ax.set_xlabel("Сколько экзаменов сдано (K)")
    ax.set_ylabel("Вероятность P(K = k)")
    ax.set_title("Распределение числа сданных экзаменов")
    ax.grid(axis="y", linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", fontsize=9)

    ax.text(
        0.98, 0.95,
        f"P(сессия) = {pmf[m]:.2f}\n" + r"наивная $\prod p_i$" + f" = {naive_pmf[m]:.2f}",
        transform=ax.transAxes, ha="right", va="top",
        fontsize=12, fontweight="bold", color="darkgreen",
        bbox={"boxstyle": "round", "facecolor": "white", "edgecolor": "darkgreen"},
    )
    return fig


# ---------- Диаграмма 3: торнадо (чувствительность) ----------
# Вариант A из задания: каждый параметр сдвигается сразу на всех экзаменах.
# Параметры "сложность предмета" и "тип сдачи" не двигаем: модель берёт их
# из названия предмета, и студент на них не влияет.
# Каждый сдвиг - функция, которая меняет словарь параметров одного экзамена

def _missed_bad(q):
    q["missed_lectures"] = min(q["missed_lectures"] + 10, 30)


def _missed_good(q):
    q["missed_lectures"] = 0


def _total_bad(q):
    q["total_tickets"] = min(int(round(q["total_tickets"] * 1.2)), 50)


def _total_good(q):
    q["total_tickets"] = max(int(round(q["total_tickets"] * 0.8)), 10)
    q["learned_tickets"] = min(q["learned_tickets"], q["total_tickets"])


def _learned_bad(q):
    q["learned_tickets"] = int(q["learned_tickets"] * 0.5)


def _learned_good(q):
    q["learned_tickets"] = q["total_tickets"]


def _debts_bad(q):
    q["has_debts"] = True


def _debts_good(q):
    q["has_debts"] = False


def _luck_bad(q):
    q["luck"] = max(q["luck"] - 2, 1)


def _luck_good(q):
    q["luck"] = min(q["luck"] + 2, 10)


def _hours_bad(q):
    q["hours_per_day"] = q["hours_per_day"] * 0.5


def _hours_good(q):
    q["hours_per_day"] = min(q["hours_per_day"] + 2, 12)


# (название, "худший" сдвиг, "лучший" сдвиг, функции)
SHIFTS = [
    ("Пропуски", "+10 / 0", _missed_bad, _missed_good),
    ("Всего билетов", "+20% / -20%", _total_bad, _total_good),
    ("Выучено билетов", "x0.5 / все", _learned_bad, _learned_good),
    ("Хвосты", "да / нет", _debts_bad, _debts_good),
    ("Везучесть", "-2 / +2", _luck_bad, _luck_good),
    ("Часы в день", "x0.5 / +2 ч", _hours_bad, _hours_good),
]


# Копирует параметры всех экзаменов и применяет сдвиг к каждому
def _shift_all(session_params_list, change):
    shifted = []
    for params in session_params_list:
        item = dict(params)
        change(item)
        shifted.append(item)
    return shifted


# Считает базовую вероятность и изменения при сдвигах
# simulate(params_list, simulations, seed) возвращает матрицу N x m
# Возвращает (base_p, rows), rows - список (подпись, delta_bad, delta_good),
# отсортированный по размаху |delta_bad| + |delta_good| по убыванию
def compute_sensitivity(session_params_list, simulate):
    def run(params_list):
        results = simulate(params_list, simulations=SENS_SIMULATIONS, seed=SENS_SEED)
        return session_probability(results)

    base_p = run(session_params_list)

    rows = []
    for name, shift_text, bad_fn, good_fn in SHIFTS:
        p_bad = run(_shift_all(session_params_list, bad_fn))
        p_good = run(_shift_all(session_params_list, good_fn))
        rows.append((f"{name}\n({shift_text})", p_bad - base_p, p_good - base_p))

    rows.sort(key=lambda row: abs(row[1]) + abs(row[2]), reverse=True)
    return base_p, rows


def plot_sensitivity(session_params_list, simulate):
    base_p, rows = compute_sensitivity(session_params_list, simulate)

    labels = [row[0] for row in rows]
    bad = [row[1] * 100 for row in rows]
    good = [row[2] * 100 for row in rows]
    ypos = np.arange(len(rows))

    fig = Figure(figsize=(8, 5), layout="constrained")
    ax = fig.add_subplot(111)
    ax.barh(ypos, bad, color=COLOR_BAD, edgecolor="black", label="Ухудшение")
    ax.barh(ypos, good, color=COLOR_GOOD, edgecolor="black", label="Улучшение")
    ax.axvline(0, color="black", linewidth=1)

    # подписи значений у концов столбцов (y повторяется для "bad" и "good")
    for y, value in zip(list(ypos) + list(ypos), bad + good):
        ax.annotate(f"{value:+.1f}", (value, y),
                    xytext=(-3 if value < 0 else 3, 0), textcoords="offset points",
                    ha="right" if value < 0 else "left", va="center", fontsize=8)

    ax.set_yticks(ypos)
    ax.set_yticklabels(labels, fontsize=8)
    ax.invert_yaxis()  # самый влиятельный параметр сверху

    low = min(bad + good + [0])
    high = max(bad + good + [0])
    pad = max((high - low) * 0.15, 1.0)
    ax.set_xlim(low - pad, high + pad)

    ax.set_xlabel("Изменение P(сессия), п.п.")
    ax.set_title(f"Чувствительность P(сессия) (базовая P = {base_p * 100:.1f}%)\n"
                 "сдвиг применён ко всем экзаменам сразу")
    ax.grid(axis="x", linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    ax.legend(loc="lower right", fontsize=8)
    return fig


# ---------- Все три графика ----------
# Порядок совпадает с вкладками в окне: вероятности по экзаменам,
# число сданных экзаменов, чувствительность
def build_figures(session_params_list, results, simulate):
    return [
        plot_exam_probabilities(session_params_list, results),
        plot_count_distribution(results),
        plot_sensitivity(session_params_list, simulate),
    ]