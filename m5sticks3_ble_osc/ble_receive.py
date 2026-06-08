"""
M5StickS3-ENV から BLE で温度・湿度・気圧を受け取る最小スクリプト。

準備:  pip install bleak
実行:  python ble_receive.py
"""

import asyncio
from bleak import BleakClient, BleakScanner

DEVICE_NAME = "M5StickS3-ENV"
CHAR_UUID = "beb5483e-36e1-4688-b7f5-ea07361b26a8"


def on_notify(_, data: bytearray):
    # data は "27.6,57.5,1013.2" のような文字列
    try:
        temp, hum, prs = (float(x) for x in data.decode("utf-8").split(","))
        print(f"temp={temp:6.1f} C   hum={hum:6.1f} %   prs={prs:8.1f} hPa")
    except ValueError:
        pass  # たまに欠けたパケットが来ても無視


async def main():
    print("scanning for", DEVICE_NAME, "...")
    device = await BleakScanner.find_device_by_name(DEVICE_NAME, timeout=10.0)
    if device is None:
        print("device not found. M5 の電源と BLE: adv... 表示を確認してください")
        return

    async with BleakClient(device) as client:
        print("connected")
        await client.start_notify(CHAR_UUID, on_notify)
        # 受信し続ける（Ctrl-C で終了）
        while client.is_connected:
            await asyncio.sleep(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
