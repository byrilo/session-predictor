from data.subjects import SUBJECTS, SUBJECTS_DATA


# Функция преобразования строки в целое
# Принимает текст, введённый пользователем
# Возвращает целое число или None
def to_int(text):
    text = str(text).strip()
    try:
        return int(text)
    except ValueError:
        return None


# Функция преобразования строки в дробное число
# Принимает текст, введённый пользователем
# Возвращает дробное число или None
def to_float(text):
    text = str(text).strip().replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


# Функция, которая проверяет, что введённое число находится в заданном диапазоне
# value - проверяемое число
# low - минимально допустимое значение
# high - максимально допустимое значение
# name - название поля для текста ошибки
def check_range(value, low, high, name):
    if value is None:
        return f"«{name}»: нужно ввести число"
    if value < low or value > high:
        return f"«{name}»: допустимо от {low} до {high}"
    return None


# Проверяет везучесть (одна на всю сессию)
# Возвращает (luck, error): при успехе error = None
def validate_luck(text):
    luck = to_int(text)
    error = check_range(luck, 1, 10, "Везучесть")
    if error is not None:
        return None, error
    return luck, None


# Проверяет параметры ОДНОГО экзамена (без везучести - она общая для сессии)
# raw - словарь значений из полей окна
# taken - предметы, которые уже добавлены (повторно выбрать нельзя)
# Возвращает params и errors
def validate_exam(raw, taken=()):
    errors = []

    subject = raw["subject"]
    if subject not in SUBJECTS:
        errors.append("Выберите предмет из списка")
    elif subject in taken:
        errors.append(f"Предмет «{subject}» уже добавлен")

    has_debts = bool(raw["has_debts"])

    hours = to_float(raw["hours_per_day"])
    error = check_range(hours, 0, 12, "Часы подготовки в день")
    if error is not None:
        errors.append(error)

    missed = to_int(raw["missed_lectures"])
    error = check_range(missed, 0, 30, "Пропущено занятий")
    if error is not None:
        errors.append(error)

    total = to_int(raw["total_tickets"])
    error = check_range(total, 10, 50, "Всего билетов")
    if error is not None:
        errors.append(error)

    learned = to_int(raw["learned_tickets"])
    error = check_range(learned, 0, 50, "Выучено билетов")
    if error is not None:
        errors.append(error)

    if total is not None and learned is not None and learned > total:
        errors.append("Выученных билетов не может быть больше, чем всего билетов")

    if errors:
        return None, errors

    params = {
        "hours_per_day": hours,
        "missed_lectures": missed,
        "total_tickets": total,
        "learned_tickets": learned,
        "subject": subject,
        "subject_rank": SUBJECTS_DATA[subject]["rank"],
        "exam_type": SUBJECTS_DATA[subject]["exam_type"],
        "has_debts": has_debts,
    }
    return params, []


# Проверяет всю сессию целиком
# exams - список уже проверенных параметров экзаменов (результат validate_exam)
# luck_text - значение везучести из поля окна
# Возвращает (session_params_list, errors). В каждый экзамен
# добавляется одна и та же "luck", как ждёт остальной код
def validate_session(exams, luck_text):
    errors = []

    if not exams:
        errors.append("Добавьте хотя бы один экзамен")

    names = [params["subject"] for params in exams]
    if len(names) != len(set(names)):
        errors.append("В списке есть повторяющиеся предметы")

    luck, error = validate_luck(luck_text)
    if error is not None:
        errors.append(error)

    if errors:
        return None, errors

    session_params_list = []
    for params in exams:
        item = dict(params)
        item["luck"] = luck
        session_params_list.append(item)
    return session_params_list, []


# Проверка одного экзамена вместе с везучестью (как раньше)
# Оставлена для совместимости с кодом, который вызывает validate(raw)
def validate(raw):
    params, errors = validate_exam(raw)
    luck, luck_error = validate_luck(raw["luck"])
    if luck_error is not None:
        errors = (errors or []) + [luck_error]

    if errors:
        return None, errors

    params["luck"] = luck
    return params, []


if __name__ == "__main__":
    test1 = {"subject": "Математика", "has_debts": False,
             "hours_per_day": "3", "missed_lectures": "2", "luck": "7",
             "total_tickets": "25", "learned_tickets": "18"}
    test2 = {"subject": "Химия", "has_debts": True,
             "hours_per_day": "3", "missed_lectures": "2", "luck": "0",
             "total_tickets": "20", "learned_tickets": "25"}

    print(validate(test1))
    print(validate(test2))