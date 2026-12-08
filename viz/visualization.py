import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from model.base_score import SUBJECTS
from simulation.monte_carlo import monte_carlo

for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass

SIMULATIONS = 10000
DEFAULTS = {
    "hours_per_day": 3.0, "missed_lectures": 0, "luck": 5,
    "total_tickets": 25, "learned_tickets": 15, "has_debts": False,
}
DEFAULT_SESSION = [
    {"subject": "Математика", "hours_per_day": 4.5, "learned_tickets": 18},
    {"subject": "Программирование", "hours_per_day": 3.0, "learned_tickets": 12},
    {"subject": "Информатика", "hours_per_day": 2.0, "learned_tickets": 20},
]


def resolve_subject(name):
    name = str(name).strip().lower()
    found = next((s for s in SUBJECTS if s.lower() == name), None)
    if found is None:
        raise ValueError(f"неизвестный предмет: {name!r}")
    return found


def make_exam(item, luck):
    exam = {**DEFAULTS, "luck": luck, **{k: v for k, v in item.items() if v is not None}}
    exam["subject"] = resolve_subject(exam["subject"])
    exam["hours_per_day"] = float(str(exam["hours_per_day"]).replace(",", "."))
    for key in ("missed_lectures", "luck", "total_tickets", "learned_tickets"):
        exam[key] = int(exam[key])
    exam["learned_tickets"] = min(exam["learned_tickets"], exam["total_tickets"])
    exam["has_debts"] = exam["has_debts"] in (True, 1, "1", "true", "да")
    return exam


def read_session(args):
    if args.params:
        data, source = json.loads(args.params), "--params"
    elif args.input:
        data, source = json.loads(Path(args.input).read_text(encoding="utf-8-sig")), args.input
    else:
        data, source = DEFAULT_SESSION, "значения по умолчанию"

    if isinstance(data, dict):
        data = data.get("exams", [data])
    luck = next((item["luck"] for item in data if item.get("luck") is not None), DEFAULTS["luck"])
    return [make_exam(item, luck) for item in data], source


def exam_probability(exam, hours=None, learned=None):
    _, results, _ = monte_carlo(
        subject=exam["subject"], has_debts=exam["has_debts"],
        hours_per_day=exam["hours_per_day"] if hours is None else hours,
        missed_lectures=exam["missed_lectures"], total_tickets=exam["total_tickets"],
        learned_tickets=exam["learned_tickets"] if learned is None else learned,
        simulations=SIMULATIONS,
    )
    return float(np.mean(results))


def session_probability(session):
    return float(np.prod([exam_probability(exam) for exam in session]))


def variants(session, count):
    hours = np.linspace(0, 12, 7)
    steps = max(2, round(count / len(hours)))
    base = session[0]
    learned = np.unique(np.round(np.linspace(0, base["total_tickets"], steps)).astype(int))
    hours, learned = (grid.ravel() for grid in np.meshgrid(hours, learned))
    probs = np.array([
        np.prod([exam_probability(exam, float(h), int(l)) for exam in session])
        for h, l in zip(hours, learned)
    ])
    return hours, learned.astype(int), probs


def pyplot(show):
    import matplotlib
    if not show:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def style(ax, title, xlabel, ylabel, size=10):
    ax.set_title(title, fontsize=13, pad=10)
    ax.set_xlabel(xlabel, fontsize=size)
    ax.set_ylabel(ylabel, fontsize=size)


def draw(plt, session, hours, learned, probs, p_user):
    names = ", ".join(exam["subject"] for exam in session)
    fig = plt.figure(figsize=(12, 10))
    fig.suptitle(
        "Вероятность сдать сессию\n"
        f"{len(session)} предмет(ов): {names}\n"
        f"Ваш прогноз: {p_user:.1%} (рассчитано моделью приложения)",
        fontsize=14, fontweight="bold", y=0.99)
    ax1 = plt.subplot2grid((2, 2), (0, 0))
    ax2 = plt.subplot2grid((2, 2), (0, 1))
    ax3 = plt.subplot2grid((2, 2), (1, 0), colspan=2)

    ax1.hist(probs, bins=int(min(20, max(5, len(probs) // 2))),
             color="skyblue", edgecolor="black", alpha=0.8)
    ax1.axvline(probs.mean(), color="red", linestyle="--", linewidth=2,
                label=f"Средняя = {probs.mean():.2f}")
    ax1.axvline(p_user, color="darkred", linewidth=2.5,
                label=f"Ваш прогноз = {p_user:.2f}")
    style(ax1, "Гистограмма: вероятность сдать сессию", "Вероятность", "Кол-во вариантов")
    ax1.set_xlim(0, 1.02)
    ax1.legend(fontsize=9)
    ax1.grid(axis="y", alpha=0.5)

    ax2.scatter(hours, probs, alpha=0.5, color="teal", s=25, label="Варианты подготовки")
    ax2.scatter([session[0]["hours_per_day"]], [p_user], marker="*", s=340, color="red",
                edgecolors="black", linewidths=0.8, zorder=5, label="Вы")
    style(ax2, "Зависимость от часов подготовки", "Часы подготовки в день", "Вероятность")
    ax2.set_xlim(0, 12.5)
    ax2.set_ylim(0, 1.02)
    ax2.legend(loc="lower right", fontsize=9)
    ax2.grid(alpha=0.5)

    sc = ax3.scatter(hours, learned, c=probs, cmap="RdYlGn", s=60, alpha=0.9,
                     vmin=0, vmax=1, edgecolors="black")
    ax3.scatter([session[0]["hours_per_day"]], [session[0]["learned_tickets"]], marker="*",
                s=340, color="red", edgecolors="black", linewidths=0.8, zorder=5, label="Вы")
    style(ax3, "Тепловая карта: часы vs выученные билеты", "Часы подготовки в день",
          "Выученные билеты", 12)
    ax3.set_xlim(0, 12.5)
    ax3.legend(loc="lower right", fontsize=9)
    cbar = plt.colorbar(sc, ax=ax3, pad=0.02)
    cbar.set_label("Вероятность сдать сессию", fontsize=12)
    cbar.ax.axhline(p_user, color="red", linewidth=2.5)

    plt.subplots_adjust(top=0.83, bottom=0.06, hspace=0.45, wspace=0.25)
    return fig


def parse_args():
    parser = argparse.ArgumentParser(description="Вероятность сдать сессию и графики.")
    parser.add_argument("--params", help='JSON: {"exams": [{"subject": "...", ...}, ...]}')
    parser.add_argument("--input", help="JSON-файл со списком экзаменов")
    parser.add_argument("--n", type=int, default=40, help="сколько вариантов строить")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", help="куда сохранить PNG (по умолчанию viz/report.png)")
    parser.add_argument("--no-show", action="store_true", help="не открывать окно")
    return parser.parse_args()


def main():
    args = parse_args()
    np.random.seed(args.seed)
    try:
        session, source = read_session(args)
        p_user = session_probability(session)
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Ошибка параметров: {exc}")

    for exam in session:
        print(f"  {exam['subject']}: {exam_probability(exam):.1%}")
    hours, learned, probs = variants(session, args.n)
    print(f"{source}: {len(session)} предмет(ов), сессия {p_user:.1%}, "
          f"вариантов {len(probs)}, диапазон {probs.min():.0%}..{probs.max():.0%}")

    plt = pyplot(not args.no_show)
    fig = draw(plt, session, hours, learned, probs, p_user)
    out = Path(args.out) if args.out else Path(__file__).resolve().parent / "report.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    print(f"Сохранено: {out}")
    if not args.no_show:
        plt.show()


if __name__ == "__main__":
    main()
