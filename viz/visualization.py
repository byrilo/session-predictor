import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from model.base_score import SUBJECTS
from simulation.monte_carlo_session import get_exam_probability

for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass

DEFAULTS = {
    "subject": "Математика", "has_debts": False, "hours_per_day": 3.0,
    "missed_lectures": 2, "luck": 5, "total_tickets": 25, "learned_tickets": 15,
}
LABELS = {
    "предмет": "subject", "есть хвосты": "has_debts", "хвосты": "has_debts",
    "часы подготовки": "hours_per_day", "пропущено занятий": "missed_lectures",
    "везучесть": "luck", "выученно билетов": "learned_tickets",
    "выучено билетов": "learned_tickets", "всего билетов": "total_tickets",
}


def read_params(args):
    if args.params:
        return json.loads(args.params), "--params"
    path = Path(args.input) if args.input else next(
        (p for p in (Path("read file.txt"), ROOT / "read file.txt") if p.is_file()), None)
    if path is None:
        return {}, "значения по умолчанию"
    text = path.read_text(encoding="utf-8-sig")
    if text.lstrip().startswith("{"):
        return json.loads(text), str(path)
    raw = {}
    for line in text.splitlines():
        label, _, value = line.partition(":")
        key = LABELS.get(label.strip().lower())
        if key and value.strip():
            raw[key] = value.strip()
    if not raw:
        raise ValueError(f"в файле {path} нет параметров")
    return raw, str(path)


def make_user(raw):
    user = {**DEFAULTS, **{k: v for k, v in raw.items() if v is not None}}
    name = str(user["subject"]).strip().lower()
    user["subject"] = next((s for s in SUBJECTS if s.lower() == name), None)
    if user["subject"] is None:
        raise ValueError(f"неизвестный предмет: {name!r}")
    user["hours_per_day"] = float(str(user["hours_per_day"]).replace(",", "."))
    for key in ("missed_lectures", "luck", "total_tickets", "learned_tickets"):
        user[key] = int(user[key])
    user["learned_tickets"] = min(user["learned_tickets"], user["total_tickets"])
    user["has_debts"] = user["has_debts"] in (True, 1, "1", "true", "да")
    return user


def probability(user, hours, learned):
    rank, exam_type = SUBJECTS[user["subject"]]
    return get_exam_probability({
        "subject": user["subject"], "has_debts": user["has_debts"],
        "hours_per_day": hours, "missed_lectures": user["missed_lectures"],
        "luck": user["luck"], "total_tickets": user["total_tickets"],
        "learned_tickets": learned, "subject_rank": rank, "exam_type": exam_type,
    })


def ensemble(user, count):
    total = user["total_tickets"]
    hours = np.linspace(0, 12, 7)
    learned = np.unique(np.round(np.linspace(0, total, max(2, round(count / 7)))).astype(int))
    hours, learned = (grid.ravel() for grid in np.meshgrid(hours, learned))
    probs = np.array([probability(user, float(h), int(l)) for h, l in zip(hours, learned)])
    return hours, learned.astype(int), probs


def pyplot(show):
    import matplotlib
    if not show:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def star(ax, x, y):
    ax.scatter([x], [y], marker="*", s=340, color="red", edgecolors="black",
               linewidths=0.8, zorder=5, label="Вы")


def style(ax, title, xlabel, ylabel, size=10):
    ax.set_title(title, fontsize=13, pad=10)
    ax.set_xlabel(xlabel, fontsize=size)
    ax.set_ylabel(ylabel, fontsize=size)


def draw(plt, user, hours, learned, probs, p_user):
    fig = plt.figure(figsize=(12, 10))
    fig.suptitle(
        "Прогнозирование успешной сдачи сессии\n"
        f"«{user['subject']}» · ваш прогноз: {p_user:.1%} (рассчитано моделью приложения)",
        fontsize=15, fontweight="bold", y=0.98)
    ax1 = plt.subplot2grid((2, 2), (0, 0))
    ax2 = plt.subplot2grid((2, 2), (0, 1))
    ax3 = plt.subplot2grid((2, 2), (1, 0), colspan=2)

    ax1.hist(probs, bins=int(min(20, max(5, len(probs) // 2))),
             color="skyblue", edgecolor="black", alpha=0.8)
    ax1.axvline(probs.mean(), color="red", linestyle="--", linewidth=2,
                label=f"Средняя = {probs.mean():.2f}")
    ax1.axvline(p_user, color="darkred", linewidth=2.5,
                label=f"Ваш прогноз = {p_user:.2f}")
    style(ax1, "Гистограмма успехов", "Вероятность успеха", "Кол-во профилей")
    ax1.set_xlim(0, 1.02)
    ax1.legend(fontsize=9)
    ax1.grid(axis="y", alpha=0.5)

    ax2.scatter(hours, probs, alpha=0.5, color="teal", s=25, label="Ансамбль модели")
    star(ax2, user["hours_per_day"], p_user)
    style(ax2, "Зависимость вероятности от часов", "Часы подготовки в день", "Вероятность успеха")
    ax2.set_xlim(0, 12.5)
    ax2.set_ylim(0, 1.02)
    ax2.legend(loc="lower right", fontsize=9)
    ax2.grid(alpha=0.5)

    sc = ax3.scatter(hours, learned, c=probs, cmap="RdYlGn", s=60, alpha=0.9,
                     vmin=0, vmax=1, edgecolors="black")
    star(ax3, user["hours_per_day"], user["learned_tickets"])
    style(ax3, "Тепловая карта: Часы подготовки vs Выученные билеты",
          "Часы подготовки в день", "Выученные билеты", 12)
    ax3.set_xlim(0, 12.5)
    ax3.legend(loc="lower right", fontsize=9)
    cbar = plt.colorbar(sc, ax=ax3, pad=0.02)
    cbar.set_label("Вероятность успеха", fontsize=12)
    cbar.ax.axhline(p_user, color="red", linewidth=2.5)

    fig.text(0.5, 0.02,
             f"профилей в ансамбле: {len(probs)}   ·   "
             f"ч/день: {user['hours_per_day']:g}   ·   "
             f"пропущено: {user['missed_lectures']}   ·   "
             f"везучесть: {user['luck']}   ·   "
             f"билеты: {user['learned_tickets']}/{user['total_tickets']}   ·   "
             f"хвосты: {'да' if user['has_debts'] else 'нет'}",
             ha="center", fontsize=9, color="#444444")
    plt.subplots_adjust(top=0.86, bottom=0.10, hspace=0.45, wspace=0.25)
    return fig


def parse_args():
    parser = argparse.ArgumentParser(description="Графики прогноза сдачи сессии.")
    parser.add_argument("--params", help="JSON с параметрами")
    parser.add_argument("--input", help="файл с параметрами (JSON или read file.txt)")
    parser.add_argument("--n", type=int, default=40, help="ориентировочное число профилей")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", help="куда сохранить PNG (по умолчанию viz/report.png)")
    parser.add_argument("--no-show", action="store_true", help="не открывать окно")
    return parser.parse_args()


def main():
    args = parse_args()
    np.random.seed(args.seed)
    try:
        raw, source = read_params(args)
        user = make_user(raw)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Ошибка параметров: {exc}")

    p_user = probability(user, user["hours_per_day"], user["learned_tickets"])
    hours, learned, probs = ensemble(user, args.n)
    print(f"{source}: {user['subject']}, ваш прогноз {p_user:.1%}, "
          f"ансамбль {len(probs)} профилей {probs.min():.0%}..{probs.max():.0%}")

    plt = pyplot(not args.no_show)
    fig = draw(plt, user, hours, learned, probs, p_user)
    out = Path(args.out) if args.out else Path(__file__).resolve().parent / "report.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    print(f"Сохранено: {out}")
    if not args.no_show:
        plt.show()


if __name__ == "__main__":
    main()
