import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

# ── style ──────────────────────────────────────────────────────────────
plt.style.use('seaborn-v0_8-whitegrid')
plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.size': 12,
    'axes.titlesize': 16,
    'axes.titleweight': 'bold',
    'axes.labelsize': 14,
    'xtick.labelsize': 11,
    'ytick.labelsize': 11,
    'legend.fontsize': 10,
    'figure.facecolor': 'white',
})

MARKERS = ['o', 's', '^', 'D', 'v', 'P', 'X']
COLORS = plt.cm.tab10.colors            # 10 distinct colours


def formula(n, d, q):
    if abs(1 - q) < 1e-12:
        return float('nan')
    return (2 * d + n * (1 - (2 * q - 1) ** (d + 1))) / (2 * (d + 1) * (1 - q))


N = [100000, 1000000, 5000000, 10000000]
D = [1, 2, 4, 8, 16, 32, 64]
S = [0.0001, 0.001, 0.005, 0.01, 0.05, 0.1, 0.25, 0.5, 0.75, 0.999]


def make_plots():
    for n in N:
        fig, ax = plt.subplots(figsize=(10, 6))

        for i, d in enumerate(D):
            xs, ys = [], []
            for s in S:
                q = s ** (1.0 / d)
                xs.append(s)
                ys.append(formula(n, d, q))
            ax.plot(
                xs, ys,
                marker=MARKERS[i % len(MARKERS)],
                color=COLORS[i % len(COLORS)],
                markersize=6, linewidth=1.8,
                label=f'd = {d}',
            )

        # baseline
        ax.axhline(
            n, color='crimson', linestyle='--', linewidth=1.4,
            label=f'N = {n:,}  (baseline)',
        )

        ax.set_xscale('log')
        ax.set_yscale('log')
        ax.set_xlabel('s (selectivity)')
        ax.set_ylabel('page fetches')
        ax.set_title(f'Page Fetches vs Selectivity  —  N = {n:,}')

        # grid
        ax.grid(True, which='major', ls='-', lw=0.4, alpha=0.6)
        ax.grid(True, which='minor', ls=':', lw=0.3, alpha=0.4)

        # remove top & right spines
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)

        # legend outside right
        ax.legend(
            loc='upper left', bbox_to_anchor=(1.02, 1),
            borderaxespad=0, frameon=True, fancybox=True,
            shadow=True, framealpha=0.9,
        )

        filename = f'pyramid_N_{n}.png'
        fig.savefig(filename, dpi=300, bbox_inches='tight')
        plt.close(fig)
        print(f'Plot saved to {filename}')


if __name__ == '__main__':
    make_plots()