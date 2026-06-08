"""
フォルダ内の env_log_*.csv をすべて読み込み、記録セッションごとに
パネルを分けて横に並べる（セッション間の空白時間を詰める）。
各セッション内は実時刻どおりの形で、幅はセッションの長さに比例。

準備:  pip install pandas matplotlib
実行:  python plot_env_logs_packed.py
"""

import glob
import os

import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

# ====== 設定 ======
FOLDER = "."
PATTERN = "env_log_*.csv"
GAP_MINUTES = 5               # これ以上空いたら別セッションとして切り離す
OUT_PNG = "env_plot_packed.png"
# ==================

files = sorted(glob.glob(os.path.join(FOLDER, PATTERN)))
if not files:
    raise SystemExit(f"CSV が見つかりません: {os.path.join(FOLDER, PATTERN)}")

data = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
data["timestamp"] = pd.to_datetime(data["timestamp"])
data = (data.sort_values("timestamp")
            .drop_duplicates("timestamp")
            .reset_index(drop=True))

# 時間ギャップでセッションに分割
gap = data["timestamp"].diff() > pd.Timedelta(minutes=GAP_MINUTES)
sessions = [g for _, g in data.groupby(gap.cumsum())]
N = len(sessions)

# 各セッションの長さ＝パネル幅の比（1点だけなら最小幅）
def duration_sec(s):
    return max((s["timestamp"].max() - s["timestamp"].min()).total_seconds(), 30.0)
widths = [duration_sec(s) for s in sessions]

specs = [
    ("temp_C",   "Temperature (C)", "tab:red"),
    ("hum_pct",  "Humidity (%)",    "tab:blue"),
    ("pres_hPa", "Pressure (hPa)",  "tab:green"),
]

fig, axes = plt.subplots(
    3, N, figsize=(12, 8), sharey="row", squeeze=False,
    gridspec_kw={"width_ratios": widths, "wspace": 0.07, "hspace": 0.15},
)

for r, (col, label, color) in enumerate(specs):
    for c, s in enumerate(sessions):
        ax = axes[r][c]
        ax.plot(s["timestamp"], s[col], color=color, linewidth=1.0)
        ax.set_xlim(s["timestamp"].min(), s["timestamp"].max())
        ax.grid(True, alpha=0.3)

        loc = mdates.AutoDateLocator(maxticks=5)
        ax.xaxis.set_major_locator(loc)
        ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(loc))

        # 内側の枠線を消して「切れ目」に見せる
        if c != 0:
            ax.spines["left"].set_visible(False)
            ax.tick_params(left=False)
        if c != N - 1:
            ax.spines["right"].set_visible(False)
        if r != 2:
            ax.tick_params(labelbottom=False)
        if c == 0:
            ax.set_ylabel(label)
        if r == 0:
            ax.set_title(s["timestamp"].min().strftime("%m-%d %H:%M"), fontsize=9)

        # 切れ目の斜めマーク
        d = 0.012
        kw = dict(transform=ax.transAxes, color="0.4", clip_on=False, lw=1)
        if c != N - 1:
            ax.plot((1 - d, 1 + d), (-d, d), **kw)
            ax.plot((1 - d, 1 + d), (1 - d, 1 + d), **kw)
        if c != 0:
            ax.plot((-d, d), (-d, d), **kw)
            ax.plot((-d, d), (1 - d, 1 + d), **kw)

for ax in axes[2]:
    for lbl in ax.get_xticklabels():
        lbl.set_rotation(30)
        lbl.set_ha("right")

span = f"{data['timestamp'].min()}  ~  {data['timestamp'].max()}"
fig.suptitle(f"ENV log : {len(files)} files / {len(data)} samples / {N} sessions\n{span}")
fig.tight_layout(rect=(0, 0, 1, 0.96))

fig.savefig(OUT_PNG, dpi=130)
print(f"saved: {OUT_PNG}  ({len(data)} samples, {N} sessions)")
plt.show()
