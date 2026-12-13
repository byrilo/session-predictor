import numpy as np
from matplotlib.figure import Figure

from simulation.monte_carlo import monte_carlo

SAMPLE_SIZE = 10000

# Результат симуляции не зависит от введённых данных, поэтому считаем один раз
_cache = {}


def analyze_base_score(
    base_scores: np.ndarray,
    binary_results: np.ndarray,
):
    """
    Вычисляет коэффициент Пирсона и строит гистограмму base_score

    Возвращает коэффициент Пирсона между base_scores и binary_results,
    а также объект фигуры (гистограммы). Фигура не сохраняется в файл и не
    показывается: её можно вставить в окно или сохранить кнопкой на графике.
    """

    # Вычисление коэффициента
    if np.std(base_scores) == 0 or np.std(binary_results) == 0:
        pearson_r = 0.0
    else:
        pearson_r = float(np.corrcoef(base_scores, binary_results)[0, 1])

    # Построение гистограммы (Figure, а не pyplot - чтобы не открывались лишние окна)
    fig = Figure(figsize=(8, 5), layout="constrained")
    ax = fig.add_subplot(111)
    ax.hist(
        base_scores, bins=25, color="steelblue", edgecolor="black", alpha=0.8
    )
    ax.set_title(
        f"Коэффициент Пирсона r = {pearson_r:.3f}\n"
        f"{len(base_scores)} случайных студентов, предмет «Математика» "
        "(не зависит от введённых данных)"
    )
    ax.set_xlabel("Значение base_score")
    ax.set_ylabel("Частота (количество симуляций)")
    ax.grid(axis="y", linestyle="--", alpha=0.5)

    return pearson_r, fig


# Генерирует выборку случайных студентов (по одной симуляции на студента)
# Возвращает массивы base_score и исходов (0/1)
def simulate_population(sample_size=SAMPLE_SIZE, seed=42):
    np.random.seed(seed)
    all_base_scores = []
    all_results = []

    for _ in range(sample_size):
        hours = np.random.uniform(0.5, 6.0)
        learned = np.random.randint(1, 31)
        missed = np.random.randint(0, 15)

        _, res, scores = monte_carlo(
            subject="Математика",
            has_debts=False,
            hours_per_day=hours,
            missed_lectures=missed,
            total_tickets=30,
            learned_tickets=learned,
            simulations=1,
        )
        all_base_scores.append(scores[0])
        all_results.append(res[0])

    return np.array(all_base_scores), np.array(all_results)


# График для окна приложения
def build_population_figure():
    if "data" not in _cache:
        _cache["data"] = simulate_population()
    base_scores, binary_results = _cache["data"]
    _, fig = analyze_base_score(base_scores, binary_results)
    return fig


# БЛОК ДЛЯ ГЕНЕРАЦИИ ГИСТОГРАММЫ (отдельный запуск: сохраняет картинку в файл)
if __name__ == "__main__":
    scores, results = simulate_population()
    pearson_r, figure = analyze_base_score(scores, results)
    figure.savefig("base_score_hist.png", bbox_inches="tight")
    print(f"Коэффициент корреляции Пирсона (по выборке студентов): {pearson_r:.4f}")