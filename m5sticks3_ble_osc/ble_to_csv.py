"""
M5StickS3-ENV の BLE データを、タイムスタンプ付きで CSV に保存する。

準備:  pip install bleak
実行:  python ble_to_csv.py

実行するたびに env_log_YYYYMMDD_HHMMSS.csv を新規作成し、
1行ずつ追記していく（Ctrl-C で終了）。
CSV 列: timestamp, temp_C, hum_pct, pres_hPa
"""

import asyncio
import csv
from datetime import datetime

from bleak import BleakClient, BleakScanner

DEVICE_NAME = "M5StickS3-ENV"
CHAR_UUID = "beb5483e-36e1-4688-b7f5-ea07361b26a8"

# 実行開始時刻をファイル名にする（上書き防止）
filename = "env_log_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".csv"
csv_file = open(filename, "w", newline="", encoding="utf-8")
writer = csv.writer(csv_file)
writer.writerow(["timestamp", "temp_C", "hum_pct", "pres_hPa"])  # ヘッダ行


def on_notify(_, data: bytearray):
    try:
        temp, hum, prs = (float(x) for x in data.decode("utf-8").split(","))
    except ValueError:
        return  # 欠けたパケットは無視

    # 1秒以下も分かるようにミリ秒まで記録
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    writer.writerow([ts, f"{temp:.1f}", f"{hum:.1f}", f"{prs:.1f}"])
    csv_file.flush()  # 途中で止めてもそこまで保存されるように毎回書き出す
    print(f"{ts}  temp={temp:.1f}  hum={hum:.1f}  prs={prs:.1f}")


async def main():
    print("scanning for", DEVICE_NAME, "...")
    device = await BleakScanner.find_device_by_name(DEVICE_NAME, timeout=10.0)
    if device is None:
        print("device not found.")
        return

    async with BleakClient(device) as client:
        print(f"connected. saving to {filename}")
        await client.start_notify(CHAR_UUID, on_notify)
        while client.is_connected:
            await asyncio.sleep(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
    finally:
        csv_file.close()
        print("\nsaved:", filename)
