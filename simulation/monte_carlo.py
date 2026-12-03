import numpy as np

from model.luck import random_luck
from model.ticket import calculate_p_ticket as calculate_ticket
from model.base_score import base_score, SUBJECTS


# luck_values - необязательный массив длиной simulations: везучесть на каждой итерации.
# Если его передать, экзамены разных предметов видят одну и ту же везучесть
# на одной итерации (общий случайный эффект сессии). Если None - как раньше,
# везучесть генерируется заново
def monte_carlo(
    subject: str,
    has_debts: bool,
    hours_per_day: float,
    missed_lectures: int,
    total_tickets: int,
    learned_tickets: int,
    simulations: int = 10000,
    luck_values=None
):
    # Получаем параметры предмета
    difficulty, exam_type = SUBJECTS.get(subject, (3, "Экзамен"))

    # 1 — экзамен сдан, 0 — экзамен не сдан
    binary_results = []
    # Значения base_score на каждой итерации (для анализа)
    base_scores = []

    for i in range(simulations):

        #Берём общую везучесть или генерируем случайное значение удачи
        if luck_values is None:
            luck_value = random_luck(mu=5.0, sigma=1.5)
        else:
            luck_value = int(luck_values[i])

        #Рассчитываем вероятность вытянуть подготовленный билет
        p_ticket = calculate_ticket(
            learned=learned_tickets,
            total=total_tickets,
            exam_type=exam_type,
            rank=difficulty,
            luck=luck_value
        )

        #Передаём рассчитанную вероятность в базовую модель
        simulated_learned_tickets = p_ticket * total_tickets

        success_chance = base_score(
            subject=subject,
            has_debts=has_debts,
            hours_per_day=hours_per_day,
            missed_lectures=missed_lectures,
            luck=luck_value,
            total_tickets=total_tickets,
            learned_tickets=simulated_learned_tickets
        )
        base_scores.append(success_chance)

        #Результат экзамена
        if np.random.random() < success_chance:
            is_passed = 1
        else:
            is_passed = 0

        binary_results.append(is_passed)

    binary_results = np.array(binary_results)

    total_probability = np.mean(binary_results) * 100

    # Возвращаем три значения: monte_carlo_new ждёт именно три
    return float(total_probability), binary_results, np.array(base_scores)