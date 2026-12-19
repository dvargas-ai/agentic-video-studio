"""Gráficas de las fases 6 y 7 → docs/img/ (necesita matplotlib: pip install -e ".[analysis]")."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .config import DATA
from .stats import OUT, WIDE_H, load, sample

IMG = DATA.parent / "docs" / "img"
BLUE, GRAY, INK, INK2, GRID = "#257de0", "#a3a3a3", "#191919", "#666666", "#e7e7e7"
GROUPS = ((True, "«Si te pasa…» / «Cuando…»", BLUE), (False, "Otros formatos", GRAY))


def _axes(ax, title):
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", color=INK, pad=12)
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}".replace(",", ".")))
    ax.minorticks_off()
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=INK2, length=0, labelsize=9)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)


def retention(p, out: Path) -> None:
    yt = sample(p, "youtube_shorts", WIDE_H)
    fig, ax = plt.subplots(figsize=(8.4, 4.8), dpi=150)
    _axes(ax, "YouTube: cuanta más gente se queda a mirar, más vistas")
    for flag, label, c in GROUPS:
        g = yt[yt["situation"] == flag]
        ax.scatter(g["yt_stayed_pct"], g["views"], s=62, color=c, edgecolor="white", lw=1.2, label=label, zorder=3)
    ax.set_xlabel("Se quedó a mirar en vez de deslizar (%)", color=INK2, fontsize=10)
    ax.set_ylabel("Vistas (escala logarítmica)", color=INK2, fontsize=10)
    ax.legend(frameon=False, loc="upper left", fontsize=9, labelcolor=INK)
    fig.text(0.01, 0.01, f"{len(yt)} videos con 4 días o más (U2_EP007–EP045). Correlación, no causa.", fontsize=8, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out / "fase6_retencion.png")
    plt.close(fig)


def networks(p, out: Path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(10.5, 4.8), dpi=150, sharey=True)
    rng = np.random.default_rng(0)
    for ax, (plat, name) in zip(axes, (("youtube_shorts", "YouTube"), ("instagram", "Instagram"), ("tiktok", "TikTok"))):
        s = sample(p, plat, WIDE_H)
        _axes(ax, name)
        for i, (flag, _, c) in enumerate(GROUPS):
            v = s.loc[s["situation"] == flag, "views"]
            ax.scatter(i + rng.uniform(-0.16, 0.16, len(v)), v, s=40, color=c, edgecolor="white", lw=1, zorder=3)
            m = v.median()
            ax.plot([i - 0.3, i + 0.3], [m, m], color=INK, lw=2, zorder=4)
            ax.text(i + 0.33, m, f"{m:,.0f}".replace(",", "."), va="center", fontsize=9, color=INK, fontweight="bold")
        ax.set_xticks([0, 1], ["«Si te pasa…»\n«Cuando…»", "Otros\nformatos"], color=INK)
        ax.set_xlim(-0.5, 1.75)
    axes[0].set_ylabel("Vistas (escala logarítmica)", color=INK2, fontsize=10)
    fig.text(0.01, 0.01, "Un punto por video, con 4 días o más. Raya: mediana.", fontsize=8, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out / "fase6_redes.png")
    plt.close(fig)


def backtest(out: Path) -> None:
    """Predicho frente a real en la validación temporal, con la banda de «el doble o la mitad»."""
    b = pd.read_csv(OUT / "model_backtest.csv")
    b = b[b["model"] == "ridge_simple"]
    fig, ax = plt.subplots(figsize=(6.8, 6), dpi=150)
    _axes(ax, "Lo que dijo el modelo y lo que pasó (YouTube)")
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(ax.yaxis.get_major_formatter())
    ax.minorticks_off()
    lim = np.array([10, 60_000])
    ax.fill_between(lim, lim / 2, lim * 2, color=GRID, lw=0, zorder=1)
    ax.plot(lim, lim, color=INK2, lw=1.2, zorder=2)
    ax.scatter(10 ** b["log_pred"], 10 ** b["log_views"], s=62, color=BLUE, edgecolor="white", lw=1.2, zorder=3)
    ax.set_xlim(*lim), ax.set_ylim(*lim)
    ax.text(14, 15, "acierto exacto", rotation=45, fontsize=8, color=INK2, va="bottom", rotation_mode="anchor")
    ax.set_xlabel("Vistas predichas (escala logarítmica)", color=INK2, fontsize=10)
    ax.set_ylabel("Vistas reales (escala logarítmica)", color=INK2, fontsize=10)
    fig.text(0.01, 0.01, f"{len(b)} videos de las tandas 3 a 7, predichos solo con tandas anteriores. Banda: entre la mitad y el doble.",
             fontsize=8, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out / "fase7_validacion.png")
    plt.close(fig)


def build(out: Path = IMG) -> list[str]:
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    _, p = load()
    retention(p, out)
    networks(p, out)
    backtest(out)
    return ["fase6_retencion.png", "fase6_redes.png", "fase7_validacion.png"]


if __name__ == "__main__":
    print(build())
