"""
M5StickS3-ENV の BLE データを受けて、OSC(UDP) で Max / Pure Data(plugdata) に中継する。

準備:  pip install bleak python-osc
実行:  python ble_to_osc.py

OSC: 127.0.0.1:8000 へ  /env  <温度> <湿度> <気圧>  を送信。
"""

import asyncio
from bleak import BleakClient, BleakScanner
from pythonosc.udp_client import SimpleUDPClient

DEVICE_NAME = "M5StickS3-ENV"
CHAR_UUID = "beb5483e-36e1-4688-b7f5-ea07361b26a8"

OSC_HOST = "127.0.0.1"   # Max/Pd と同じPCなら 127.0.0.1。別PCならその IP
OSC_PORT = 8000          # Max/Pd 側の受信ポートと合わせる

osc = SimpleUDPClient(OSC_HOST, OSC_PORT)


def on_notify(_, data: bytearray):
    try:
        temp, hum, prs = (float(x) for x in data.decode("utf-8").split(","))
    except ValueError:
        return
    osc.send_message("/env", [temp, hum, prs])
    print(f"-> /env {temp:.1f} {hum:.1f} {prs:.1f}")


async def main():
    print("scanning for", DEVICE_NAME, "...")
    device = await BleakScanner.find_device_by_name(DEVICE_NAME, timeout=10.0)
    if device is None:
        print("device not found.")
        return

    async with BleakClient(device) as client:
        print(f"connected. forwarding OSC to {OSC_HOST}:{OSC_PORT}")
        await client.start_notify(CHAR_UUID, on_notify)
        while client.is_connected:
            await asyncio.sleep(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
