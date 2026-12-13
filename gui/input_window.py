import traceback
import tkinter as tk
from tkinter import ttk

from data.subjects import SUBJECTS_DATA
from gui.validation import SUBJECTS, validate_exam, validate_session

from pathlib import Path
ICON_PATH = Path(__file__).parent / "assets" / "icon.ico"

HIGH_CHANCE_THRESHOLD = 0.75

INPUT_TAB_TITLE = "Ввод экзаменов"

# Названия вкладок с графиками (порядок совпадает с порядком графиков
# в списке figures, который возвращает симуляция)
PLOT_TABS = [
    "Вероятность сдачи по экзаменам",
    "Распределение числа сданных экзаменов",
    "Чувствительность (торнадо)",
    "Гистограмма: вероятность сдать сессию",
    "Зависимость от часов подготовки",
    "Тепловая карта: часы vs выученные билеты",
    "Проверка модели: распределение base_score"
]

ADVICE_PLACEHOLDER = "Добавьте экзамены и нажмите «Рассчитать»."
TOTAL_PROB_PLACEHOLDER = "Вероятность сдать сессию: —"


def _prob_to_percent(value):
    return value * 100 if value <= 1.0 else value


def build_recommendations(session_params_list, session_probability):
    prob_percent = _prob_to_percent(session_probability)

    if prob_percent >= HIGH_CHANCE_THRESHOLD * 100:
        return []

    recommendations = []

    low_tickets = []
    many_missed = []
    little_hours = []
    debts = []
    low_luck = []

    for params in session_params_list:
        subject = params["subject"]

        learned = params["learned_tickets"]
        total = params["total_tickets"]
        ratio = learned / total if total else 0
        if ratio < 0.6:
            low_tickets.append(f"{subject} (выучено {learned} из {total})")

        if params["missed_lectures"] > 10:
            many_missed.append(f"{subject} (пропущено {params['missed_lectures']})")

        if params["hours_per_day"] < 2:
            little_hours.append(subject)

        if params["has_debts"]:
            debts.append(subject)

        if params["luck"] <= 3:
            low_luck.append(subject)

    if low_tickets:
        recommendations.append(
            "Подтяни билеты по предметам: " + ", ".join(low_tickets) +
            ". Постарайся выучить хотя бы 70-80% билетов."
        )

    if many_missed:
        recommendations.append(
            "Слишком много пропусков: " + ", ".join(many_missed) +
            ". Постарайся посещать оставшиеся занятия и переписать пропущенное."
        )

    if little_hours:
        recommendations.append(
            "Увеличь часы подготовки (сейчас меньше 2 ч/день) по: " +
            ", ".join(little_hours) +
            ". Даже 1-2 дополнительных часа в день дают заметный прирост."
        )

    if debts:
        recommendations.append(
            "Есть задолженности по: " + ", ".join(debts) +
            ". Закрой хвосты до сессии — они сильно снижают шансы."
        )

    if low_luck and len(low_luck) == len(session_params_list):
        recommendations.append(
            "Везучесть ниже средней по всем предметам. Стоит подстраховаться "
            "и выучить больше билетов."
        )

    if not recommendations:
        recommendations.append(
            "Шанс сдачи ниже желаемого. Попробуй увеличить часы подготовки "
            "и долю выученных билетов — это даёт наибольший эффект."
        )

    return recommendations


def format_recommendations(recommendations):
    if not recommendations:
        return "Шансы высокие, дополнительные рекомендации не нужны."
    lines = ["Рекомендации для повышения шансов:"]
    for rec in recommendations:
        lines.append("- " + rec)
    return "\n".join(lines)


def _make_toolbar_class():
    from matplotlib.backends.backend_tkagg import NavigationToolbar2Tk

    # Та же панель, но без кнопки "Configure subplots":
    # она ломает автоматическую раскладку графика
    class Toolbar(NavigationToolbar2Tk):
        toolitems = [item for item in NavigationToolbar2Tk.toolitems
                     if item[0] != "Subplots"]

    return Toolbar


# Единое окно программы. Вверху четыре вкладки, каждая занимает весь экран:
#   1) ввод экзаменов, таблица, общая вероятность и советы
#   2-4) по одному графику на вкладку
# Никаких всплывающих окон - ошибки и подсказки показываются внутри окна
class InputWindow:

    # on_submit(session_params_list) - функция расчёта, необязательна.
    # Должна вернуть словарь:
    #   {"session_probability": float,           # 0..1
    #    "exam_probabilities": {предмет: float}, # 0..1
    #    "figures": [fig1, fig2, fig3]}          # необязательно, matplotlib Figure
    # Если on_submit не передан или вернул None, показываются заглушки
    def __init__(self, on_submit=None):
        self._figures = []
        self._embedded = set()

        self.on_submit = on_submit

        self.root = tk.Tk()
        self.root.title("Прогноз сдачи сессии")
        try:
            self.root.iconbitmap(default=str(ICON_PATH))
        except tk.TclError:
            pass  # нет файла или система не поддерживает .ico - останется стандартная иконка
        self._maximize()

        # Добавленные экзамены: предмет -> проверенные параметры (порядок сохраняется)
        self.exams = {}

        # Переменные связаны с полями окна и хранят введённые значения
        self.luck_var = tk.StringVar(value="5")

        self.subject_var = tk.StringVar()
        self.has_debts_var = tk.BooleanVar(value=False)
        self.hours_var = tk.StringVar(value="3")
        self.missed_var = tk.StringVar(value="0")
        self.total_var = tk.StringVar(value="25")
        self.learned_var = tk.StringVar(value="15")
        self.exam_type_var = tk.StringVar()

        self.status_var = tk.StringVar()
        self.total_prob_var = tk.StringVar(value=TOTAL_PROB_PLACEHOLDER)

        self._build()
        self._refresh_subject_list()

    # Разворачивает окно на весь экран (с рамкой, чтобы его можно было свернуть)
    def _maximize(self):
        try:
            self.root.state("zoomed")  # Windows
        except tk.TclError:
            try:
                self.root.attributes("-zoomed", True)  # Linux
            except tk.TclError:
                width = self.root.winfo_screenwidth()
                height = self.root.winfo_screenheight()
                self.root.geometry(f"{width}x{height}+0+0")  # запасной вариант
        self.root.minsize(1000, 600)

    # Собирает главный блок с вкладками
    def _build(self):
        style = ttk.Style()
        style.layout("Hidden.TNotebook.Tab", [])

        self.notebook = ttk.Notebook(self.root, style="Hidden.TNotebook")
        self.notebook.bind("<<NotebookTabChanged>>", self._on_page_changed)
        self.notebook.pack(fill="both", expand=True)

        self.nav_bar = ttk.Frame(self.root, padding=(12, 6))
        ttk.Button(self.nav_bar, text="← К вводу данных",
                   command=self._show_input_page).pack(side="left")
        self.nav_title = ttk.Label(self.nav_bar, font=("TkDefaultFont", 12, "bold"))
        self.nav_title.pack(side="left", padx=16)

        input_tab = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(input_tab, text=INPUT_TAB_TITLE)
        self._build_input_tab(input_tab)

        # По одной вкладке на каждый график
        self.plot_frames = []
        for title in PLOT_TABS:
            frame = ttk.Frame(self.notebook)
            self.notebook.add(frame, text=title)
            self.plot_frames.append(frame)
            self._put_plot_placeholder(frame)

    # ---------- Вкладка 1: ввод и результаты ----------
    def _build_input_tab(self, parent):
        parent.columnconfigure(0, weight=2)
        parent.columnconfigure(1, weight=3)
        parent.rowconfigure(0, weight=1)

        left = ttk.Frame(parent)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        left.columnconfigure(0, weight=1)

        right = ttk.Frame(parent)
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=3)
        right.rowconfigure(2, weight=1)

        self._build_left(left)
        self._build_right(right)

    # Левая часть: параметры сессии, форма добавления, кнопка расчёта
    def _build_left(self, parent):
        # Параметры всей сессии
        session_box = ttk.LabelFrame(parent, text="Параметры сессии", padding=10)
        session_box.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        ttk.Label(session_box, text="Везучесть (1-10), одна на все экзамены").grid(
            row=0, column=0, sticky="w", padx=(0, 12))
        ttk.Spinbox(session_box, textvariable=self.luck_var, from_=1, to=10,
                    width=8).grid(row=0, column=1, sticky="w")

        # Форма добавления экзамена
        form = ttk.LabelFrame(parent, text="Добавить экзамен", padding=10)
        form.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        form.columnconfigure(1, weight=1)

        ttk.Label(form, text="Предмет").grid(row=0, column=0, sticky="w", padx=(0, 12), pady=4)
        self.subject_box = ttk.Combobox(form, textvariable=self.subject_var,
                                        values=[], state="readonly")
        self.subject_box.grid(row=0, column=1, sticky="ew")
        self.subject_box.bind("<<ComboboxSelected>>", self._on_subject_change)

        ttk.Label(form, text="Тип сдачи").grid(row=1, column=0, sticky="w", padx=(0, 12), pady=4)
        ttk.Label(form, textvariable=self.exam_type_var).grid(row=1, column=1, sticky="w")

        ttk.Label(form, text="Есть хвосты").grid(row=2, column=0, sticky="w", padx=(0, 12), pady=4)
        ttk.Checkbutton(form, variable=self.has_debts_var).grid(row=2, column=1, sticky="w")

        ttk.Label(form, text="Часы подготовки в день (0-12)").grid(
            row=3, column=0, sticky="w", padx=(0, 12), pady=4)
        ttk.Spinbox(form, textvariable=self.hours_var, from_=0, to=12,
                    increment=0.5, width=8).grid(row=3, column=1, sticky="w")

        ttk.Label(form, text="Пропущено занятий (0-30)").grid(
            row=4, column=0, sticky="w", padx=(0, 12), pady=4)
        ttk.Spinbox(form, textvariable=self.missed_var, from_=0, to=30,
                    width=8).grid(row=4, column=1, sticky="w")

        # Билеты: выучено / всего в одной строке
        ttk.Label(form, text="Билеты: выучено / всего").grid(
            row=5, column=0, sticky="w", padx=(0, 12), pady=4)
        tickets = ttk.Frame(form)
        tickets.grid(row=5, column=1, sticky="w")
        ttk.Spinbox(tickets, textvariable=self.learned_var, from_=0, to=50,
                    width=6).pack(side="left")
        ttk.Label(tickets, text=" / ").pack(side="left")
        ttk.Spinbox(tickets, textvariable=self.total_var, from_=10, to=50,
                    width=6).pack(side="left")

        self.add_button = ttk.Button(form, text="Добавить экзамен", command=self._on_add)
        self.add_button.grid(row=6, column=0, columnspan=2, sticky="w", pady=(10, 0))

        # Кнопка расчёта и строка статуса
        ttk.Button(parent, text="Рассчитать", command=self._on_calculate).grid(
            row=2, column=0, sticky="ew", pady=(8, 4))
        self.status_label = tk.Label(parent, textvariable=self.status_var, anchor="w",
                                     justify="left", wraplength=480)
        self.status_label.grid(row=3, column=0, sticky="ew")

        graphs_box = ttk.LabelFrame(parent, text="Графики", padding=10)
        graphs_box.grid(row=4, column=0, sticky="ew", pady=(12, 0))
        graphs_box.columnconfigure(0, weight=1)

        self.plot_buttons = []
        for i, title in enumerate(PLOT_TABS):
            button = ttk.Button(graphs_box, text=title, command=lambda i=i: self._show_plot(i))
            button.grid(row=i, column=0, sticky="ew", pady=2)
            button.state(["disabled"])  # станут доступны после расчёта
            self.plot_buttons.append(button)

    # Правая часть: таблица экзаменов, общая вероятность, советы
    def _build_right(self, parent):
        list_box = ttk.LabelFrame(parent, text="Экзамены в сессии", padding=10)
        list_box.grid(row=0, column=0, sticky="nsew")
        list_box.columnconfigure(0, weight=1)
        list_box.rowconfigure(0, weight=1)

        columns = ("type", "rank", "debts", "hours", "missed", "tickets", "prob")
        self.tree = ttk.Treeview(list_box, columns=columns, show="tree headings",
                                 selectmode="browse")
        self.tree.heading("#0", text="Предмет")
        self.tree.column("#0", width=300, anchor="w")
        headings = {
            "type": ("Тип", 110),
            "rank": ("Сложн.", 60),
            "debts": ("Хвосты", 65),
            "hours": ("Ч/день", 60),
            "missed": ("Проп.", 55),
            "tickets": ("Билеты", 80),
            "prob": ("Вероятность", 95),
        }
        for col, (title, width) in headings.items():
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, anchor="center")

        scroll = ttk.Scrollbar(list_box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")

        buttons = ttk.Frame(list_box)
        buttons.grid(row=1, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Button(buttons, text="Удалить выбранный", command=self._on_delete).pack(side="left")
        ttk.Button(buttons, text="Очистить всё", command=self._on_clear).pack(
            side="left", padx=(8, 0))

        ttk.Label(parent, textvariable=self.total_prob_var,
                  font=("TkDefaultFont", 18, "bold")).grid(
            row=1, column=0, sticky="w", pady=(12, 8))

        advice_box = ttk.LabelFrame(parent, text="Советы", padding=8)
        advice_box.grid(row=2, column=0, sticky="nsew")
        advice_box.columnconfigure(0, weight=1)
        advice_box.rowconfigure(0, weight=1)

        self.advice_text = tk.Text(advice_box, height=8, wrap="word", state="disabled")
        self.advice_text.grid(row=0, column=0, sticky="nsew")
        advice_scroll = ttk.Scrollbar(advice_box, orient="vertical",
                                      command=self.advice_text.yview)
        self.advice_text.configure(yscrollcommand=advice_scroll.set)
        advice_scroll.grid(row=0, column=1, sticky="ns")
        self._set_advice(ADVICE_PLACEHOLDER)

    def _put_plot_placeholder(self, frame):
        for child in frame.winfo_children():
            child.destroy()
        ttk.Label(frame, text="График появится после расчёта").place(
            relx=0.5, rely=0.5, anchor="center")

    # ---------- Список предметов ----------
    # Обновляет выпадающий список: уже добавленные предметы недоступны
    def _refresh_subject_list(self):
        available = [name for name in SUBJECTS if name not in self.exams]
        self.subject_box["values"] = available

        if available:
            if self.subject_var.get() not in available:
                self.subject_var.set(available[0])
            self.subject_box.configure(state="readonly")
            self.add_button.state(["!disabled"])
        else:
            self.subject_var.set("")
            self.subject_box.configure(state="disabled")
            self.add_button.state(["disabled"])

        self._on_subject_change()

    # Показывает тип сдачи и сложность выбранного предмета
    def _on_subject_change(self, event=None):
        info = SUBJECTS_DATA.get(self.subject_var.get())
        if info is None:
            self.exam_type_var.set("все предметы уже добавлены")
        else:
            self.exam_type_var.set(f"{info['exam_type']} (сложность {info['rank']} из 5)")

    # ---------- Действия ----------
    def _on_add(self):
        raw = {
            "subject": self.subject_var.get(),
            "has_debts": self.has_debts_var.get(),
            "hours_per_day": self.hours_var.get(),
            "missed_lectures": self.missed_var.get(),
            "total_tickets": self.total_var.get(),
            "learned_tickets": self.learned_var.get(),
        }
        params, errors = validate_exam(raw, taken=self.exams.keys())
        if errors:
            self._set_status("\n".join(errors), error=True)
            return

        subject = params["subject"]
        self.exams[subject] = params
        self.tree.insert("", "end", iid=subject, text=subject, values=(
            params["exam_type"],
            params["subject_rank"],
            "да" if params["has_debts"] else "нет",
            params["hours_per_day"],
            params["missed_lectures"],
            f"{params['learned_tickets']} / {params['total_tickets']}",
            "—",
        ))
        self._reset_results()
        self._set_status(f"Добавлен предмет: {subject}")
        self._refresh_subject_list()

    def _on_delete(self):
        selected = self.tree.selection()
        if not selected:
            self._set_status("Выберите экзамен в списке, чтобы удалить", error=True)
            return

        subject = selected[0]
        self.tree.delete(subject)
        self.exams.pop(subject, None)
        self._reset_results()
        self._set_status(f"Удалён предмет: {subject}")
        self._refresh_subject_list()

    def _on_clear(self):
        for subject in list(self.exams):
            self.tree.delete(subject)
        self.exams.clear()
        self._reset_results()
        self._set_status("Список экзаменов очищен")
        self._refresh_subject_list()

    def _on_calculate(self):
        session_params_list, errors = validate_session(
            list(self.exams.values()), self.luck_var.get())
        if errors:
            self._set_status("\n".join(errors), error=True)
            return

        # Показываем надпись до начала долгого расчёта
        self._set_status("Расчёт...")
        self.root.update_idletasks()

        try:
            result = None
            if self.on_submit is not None:
                result = self.on_submit(session_params_list)
            if result is None:
                result = self._stub_result(session_params_list)
            self.show_results(session_params_list, result)
        except Exception as error:
            traceback.print_exc()
            self._set_status(f"Ошибка расчёта: {error}", error=True)
            return

        self._set_status("Расчёт выполнен")

    # Заглушка, пока не подключена симуляция
    def _stub_result(self, session_params_list):
        session_probability = 0.55
        count = len(session_params_list)
        per_exam = session_probability ** (1 / count)
        return {
            "session_probability": session_probability,
            "exam_probabilities": {p["subject"]: per_exam for p in session_params_list},
            "figures": None,
        }

    # ---------- Показ результатов ----------
    # Выводит общую вероятность, вероятности по экзаменам, советы и графики
    def show_results(self, session_params_list, result):
        session_probability = result["session_probability"]
        exam_probabilities = result.get("exam_probabilities", {})

        self.total_prob_var.set(
            f"Вероятность сдать сессию: {_prob_to_percent(session_probability):.1f}%")

        for subject, prob in exam_probabilities.items():
            if self.tree.exists(subject):
                self.tree.set(subject, "prob", f"{_prob_to_percent(prob):.1f}%")

        recommendations = build_recommendations(session_params_list, session_probability)
        self._set_advice(format_recommendations(recommendations))

        figures = result.get("figures")
        if figures:
            self.show_figures(figures)

    # Вставляет matplotlib-графики во вкладки (по порядку PLOT_TABS)
    # Пустое значение (None) оставляет заглушку на вкладке
    def show_figures(self, figures):
        self._figures = list(figures)
        self._embedded.clear()
        for frame in self.plot_frames:
            self._put_plot_placeholder(frame)
        self._embed_current_tab()
        for button, fig in zip(self.plot_buttons, self._figures):
            button.state(["!disabled"] if fig is not None else ["disabled"])

    # Встраивает график в открытую сейчас вкладку (первая вкладка - ввод)
    def _embed_current_tab(self):
        index = self.notebook.index(self.notebook.select()) - 1
        if index < 0 or index >= len(self.plot_frames) or index >= len(self._figures):
            return
        fig = self._figures[index]
        if fig is None or index in self._embedded:
            return

        from matplotlib.backends.backend_tkagg import (
            FigureCanvasTkAgg, NavigationToolbar2Tk)

        frame = self.plot_frames[index]
        for child in frame.winfo_children():
            child.destroy()

        toolbar_frame = ttk.Frame(frame)
        toolbar_frame.pack(side="bottom", fill="x")
        canvas = FigureCanvasTkAgg(fig, master=frame)
        _make_toolbar_class()(canvas, toolbar_frame)
        canvas.get_tk_widget().pack(side="top", fill="both", expand=True)
        canvas.draw_idle()
        self._embedded.add(index)

    # Сбрасывает старые результаты, когда меняется список экзаменов:
    # иначе на экране остались бы числа и графики от прошлого набора
    def _reset_results(self):
        self.total_prob_var.set(TOTAL_PROB_PLACEHOLDER)
        for subject in self.exams:
            self.tree.set(subject, "prob", "—")
        self._set_advice(ADVICE_PLACEHOLDER)
        for frame in self.plot_frames:
            self._put_plot_placeholder(frame)
        self._figures = []
        self._embedded.clear()
        for button in self.plot_buttons:
            button.state(["disabled"])

    # ---------- Вспомогательное ----------
    def _set_advice(self, text):
        self.advice_text.configure(state="normal")
        self.advice_text.delete("1.0", "end")
        self.advice_text.insert("1.0", text)
        self.advice_text.configure(state="disabled")

    def _set_status(self, text, error=False):
        self.status_var.set(text)
        self.status_label.configure(fg="#c62828" if error else "#2e7d32")

    # Открывает окно и ждёт действий пользователя
    def run(self):
        self.root.mainloop()

    def _show_input_page(self):
        self.notebook.select(0)

    def _show_plot(self, index):
        self.notebook.select(self.plot_frames[index])

    # Страница сменилась: на графиках показываем верхнюю полосу, на вводе прячем
    def _on_page_changed(self, event=None):
        index = self.notebook.index(self.notebook.select()) - 1  # 0 - страница ввода
        if index < 0:
            self.nav_bar.pack_forget()
        else:
            self.nav_title.configure(text=PLOT_TABS[index])
            self.nav_bar.pack(side="top", fill="x", before=self.notebook)
        self._embed_current_tab()


# Запуск окна для проверки
if __name__ == "__main__":
    window = InputWindow()
    window.run()