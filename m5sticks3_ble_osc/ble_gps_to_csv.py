"""
M5StickS3-ENV の BLE データ（温度・湿度・気圧）に、
Mac 本体の位置情報（緯度・経度・高度）をくっつけて CSV に保存する。

位置は macOS の CoreLocation（WiFi 測位）から取得。GPS チップではないので
精度は数十m〜（屋内や都市部では誤差大、高度は当てにならないことが多い）。

== 準備 ==
1) 位置取得ツールを入れる:
     brew install corelocationcli
   （うまくいかない場合: brew install --cask corelocationcli）
2) bleak を入れる:
     python3 -m pip install bleak
3) 初回実行時、CoreLocationCLI に対して macOS が位置情報の許可を求めるので
   「許可」する（スクリプトを動かすターミナル.app / iTerm / VS Code 等にも
    システム設定 > プライバシーとセキュリティ > 位置情報 で許可を与える）

実行:  python3 ble_gps_to_csv.py

CSV 列: timestamp, temp_C, hum_pct, pres_hPa, lat, lon, alt_m, h_acc_m
"""

import asyncio
import csv
import subprocess
import threading
from datetime import datetime

from bleak import BleakClient, BleakScanner

DEVICE_NAME = "M5StickS3-ENV"
CHAR_UUID = "beb5483e-36e1-4688-b7f5-ea07361b26a8"

LOC_FORMAT = "%latitude %longitude %altitude %h_accuracy"
LOC_INTERVAL = 5.0   # 位置を取り直す間隔(秒)

# ---- 位置情報（CoreLocationCLI を裏で回して最新値を保持） ----
_latest = {"lat": float("nan"), "lon": float("nan"),
           "alt": float("nan"), "acc": float("nan")}
_lock = threading.Lock()
_stop = threading.Event()
_flag = None          # "--format" / "-format"（最初に通った方を固定）
_warned = False

def _read_location_once():
    global _flag, _warned
    for flag in ([_flag] if _flag else ["--format", "-format"]):
        try:
            out = subprocess.run(["CoreLocationCLI", flag, LOC_FORMAT],
                                  capture_output=True, text=True, timeout=15)
        except FileNotFoundError:
            if not _warned:
                print("[loc] CoreLocationCLI が見つかりません（brew install corelocationcli）。位置は空欄で続行します")
                _warned = True
            return None
        except subprocess.TimeoutExpired:
            return None
        line = out.stdout.strip()
        if out.returncode == 0 and line:
            _flag = flag
            p = line.split()
            try:
                return (float(p[0]), float(p[1]),
                        float(p[2]) if len(p) > 2 else float("nan"),
                        float(p[3]) if len(p) > 3 else float("nan"))
            except (ValueError, IndexError):
                return None
    return None

def _loc_worker():
    while not _stop.is_set():
        fix = _read_location_once()
        if fix:
            with _lock:
                _latest.update(lat=fix[0], lon=fix[1], alt=fix[2], acc=fix[3])
        _stop.wait(LOC_INTERVAL)

# ---- CSV ----
filename = "env_gps_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".csv"
csv_file = open(filename, "w", newline="", encoding="utf-8")
writer = csv.writer(csv_file)
writer.writerow(["timestamp", "temp_C", "hum_pct", "pres_hPa",
                 "lat", "lon", "alt_m", "h_acc_m"])

def _fmt(v, nd):
    return "" if v != v else f"{v:.{nd}f}"   # NaN は空欄

def on_notify(_, data: bytearray):
    try:
        temp, hum, prs = (float(x) for x in data.decode("utf-8").split(","))
    except ValueError:
        return
    with _lock:
        lat, lon, alt, acc = _latest["lat"], _latest["lon"], _latest["alt"], _latest["acc"]

    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    writer.writerow([ts, f"{temp:.1f}", f"{hum:.1f}", f"{prs:.1f}",
                     _fmt(lat, 6), _fmt(lon, 6), _fmt(alt, 1), _fmt(acc, 1)])
    csv_file.flush()
    print(f"{ts}  T={temp:.1f} H={hum:.1f} P={prs:.1f}  "
          f"({_fmt(lat,6) or '--'}, {_fmt(lon,6) or '--'})  alt={_fmt(alt,1) or '--'}m")

async def main():
    threading.Thread(target=_loc_worker, daemon=True).start()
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
        _stop.set()
        csv_file.close()
        print("\nsaved:", filename)