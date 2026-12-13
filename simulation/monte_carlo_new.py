import numpy as np

from model.luck import random_luck
from viz.plots import build_figures
from .monte_carlo import monte_carlo

SIMULATIONS = 10000
LUCK_SIGMA = 5  # разброс случайной везучести внутри сессии, у клода было 1,5


def get_exam_probability(params):
    """
    Вызывает симуляцию Монте-Карло и возвращает float результат по экзамену
    """
    _, binary_results, _ = monte_carlo(
        subject=params["subject"],
        has_debts=params["has_debts"],
        hours_per_day=params["hours_per_day"],
        missed_lectures=params["missed_lectures"],
        total_tickets=params["total_tickets"],
        learned_tickets=params["learned_tickets"],
        simulations=SIMULATIONS
    )

    return float(np.mean(binary_results))


def simulate_session(session_params_list, simulations=SIMULATIONS, seed=None,
                     with_base_scores=False):
    """
    Прогоняет Монте-Карло для всей сессии и возвращает матрицу N x m из 0/1:
    строка - итерация, столбец - экзамен (1 - сдан). На каждой итерации
    везучесть одна для всех экзаменов (среднее - везучесть из ввода студента).
    seed нужен для графика чувствительности: одинаковый шум во всех прогонах
    """
    if seed is not None:
        np.random.seed(seed)

    mu = session_params_list[0]["luck"]
    luck_values = np.array(
        [random_luck(mu=mu, sigma=LUCK_SIGMA) for _ in range(simulations)]
    )

    columns = []
    score_columns = []
    for params in session_params_list:
        _, binary_results, base_scores  = monte_carlo(
            subject=params["subject"],
            has_debts=params["has_debts"],
            hours_per_day=params["hours_per_day"],
            missed_lectures=params["missed_lectures"],
            total_tickets=params["total_tickets"],
            learned_tickets=params["learned_tickets"],
            simulations=simulations,
            luck_values=luck_values
        )
        columns.append(binary_results)
        score_columns.append(base_scores)

    results = np.column_stack(columns)
    if with_base_scores:
        return results, np.column_stack(score_columns)
    return results


def calculate_session_probability(session_params_list):
    """
    Вычисляет вероятность сдачи сессии как долю итераций, где сданы все экзамены.
    Возвращает три значения:
    float вероятность сессии, словарь {subject_name: exam_probability}
    и список из трёх графиков (matplotlib Figure)
    """
    # ЗАЩИТА! (от пустого списка)
    if not session_params_list:
        return 0.0, {}, []

    results = simulate_session(session_params_list, seed=12345)

    exam_probs = results.mean(axis=0)
    exam_probabilities = {}
    for params, prob in zip(session_params_list, exam_probs):
        exam_probabilities[params["subject"]] = float(prob)

    session_probability = float(np.mean(results.all(axis=1)))

    figures = build_figures(session_params_list, results, simulate_session)

    return session_probability, exam_probabilities, figures

# Блок для теста (запуск из корня проекта: python -m simulation.monte_carlo_new)
if __name__ == "__main__":
    session_list = []

    print("ВВОД ДАННЫХ ДЛЯ 5 ЭКЗАМЕНОВ")

    for i in range(5):
        print(f"\nЭкзамен {i+1} из 5")

        subject = input("Введите название предмета (например, Математика): ")
        has_debts = input("Есть ли хвосты? (да/нет): ").lower() == "да"
        hours = float(input("Сколько часов в день учил?: "))
        missed = int(input("Сколько занятий пропустил?: "))
        luck = int(input("Везучесть от 1 до 10: "))
        total = int(input("Всего билетов: "))
        learned = int(input("Сколько билетов выучил: "))

        rank = int(input("Сложность предмета (1-5): "))
        exam_type = input("Тип экзамена (Экзамен/Зачет/Зачет с оценкой): ")

        exam_params = {
            "subject": subject,
            "has_debts": has_debts,
            "hours_per_day": hours,
            "missed_lectures": missed,
            "luck": luck,
            "total_tickets": total,
            "learned_tickets": learned,
            "subject_rank": rank,
            "exam_type": exam_type
        }

        session_list.append(exam_params)

    print("\nЗАПУСК СИМУЛЯЦИИ")

    result, exam_probabilities, figures = calculate_session_probability(session_list)

    print(f"\nИТОГОВАЯ ВЕРОЯТНОСТЬ СДАТЬ СЕССИЮ: {result * 100:.1f}%")
    for i in range(len(session_list)):
        subject_name = session_list[i]["subject"]
        prob = exam_probabilities[subject_name]
        print(f"Вероятность сдать {subject_name}: {prob * 100:.1f}%")

    # Сохраняем графики в файлы, чтобы посмотреть без окна
    for number, fig in enumerate(figures, start=1):
        fig.savefig(f"plot_{number}.png", dpi=120)
    print("Графики сохранены: plot_1.png, plot_2.png, plot_3.png")