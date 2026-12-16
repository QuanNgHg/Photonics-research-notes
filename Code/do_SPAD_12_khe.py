# -*- coding: utf-8 -*-
"""Do SPAD tai 12 vi tri khe, 30 giay/khe.
Chi ve do thi sau khi do xong. Khong tinh Poisson/histogram.
Can: pip install pyserial matplotlib
"""
from pathlib import Path
from datetime import datetime
import csv
import time
import serial
import matplotlib.pyplot as plt

PORT = "COM5"
BAUD = 115200
GIAY = 30
KHE = [2, 4, 6, 8, 10, 12, 14, 16, 18, 20]
THU_MUC = Path(__file__).resolve().parent / "ket_qua_SPAD"


def do_mot_khe(cong, giay):
    cong.reset_input_buffer()
    bat_dau = time.monotonic()
    cong.write(f"{giay}\n".encode("ascii"))
    cong.flush()

    tong_xung = None
    thoi_gian_s = None
    da_ket_thuc = False
    het_han = bat_dau + giay + 25

    while time.monotonic() < het_han:
        dong = cong.readline().decode("ascii", errors="replace").strip()
        if not dong or dong.startswith("#"):
            continue
        if dong.startswith("ERROR"):
            raise RuntimeError(dong)
        if dong == "END":
            da_ket_thuc = True
            break

        # Firmware don gian: thoi gian tinh bang giay
        if dong.startswith("Thoi gian:"):
            thoi_gian_s = float(dong.split(":", 1)[1])
        elif dong.startswith("Tong xung "):
            tong_xung = int(dong.split()[-1])

        # Firmware cu: TIME tinh bang micro giay
        elif dong.startswith("TIME "):
            thoi_gian_s = int(dong.split()[1]) / 1_000_000
        elif dong.startswith("TONG "):
            tong_xung = int(dong.split()[1])
        # Bo qua Toc do va cac dong histogram cua firmware cu.

    thoi_gian_may = time.monotonic() - bat_dau
    if not da_ket_thuc:
        raise TimeoutError("Arduino khong tra END dung han")
    if tong_xung is None or thoi_gian_s is None:
        raise RuntimeError("Thieu tong xung hoac thoi gian do")
    if tong_xung < 0 or not (0.95 * giay <= thoi_gian_s <= 1.05 * giay):
        raise RuntimeError("So xung hoac thoi gian do khong hop le")
    if thoi_gian_may < 0.9 * giay:
        raise RuntimeError("Arduino tra ket qua qua som")

    toc_do = tong_xung / thoi_gian_s
    return tong_xung, thoi_gian_s, toc_do


def ve_bieu_do(ket_qua, thu_muc):
    x = [dong[0] for dong in ket_qua]
    y = [dong[3] for dong in ket_qua]

    fig, ax = plt.subplots(figsize=(9, 5.5))
    ax.plot(x, y, "o-", linewidth=2, markersize=6)
    ax.set_xticks(KHE)
    ax.set_xlabel("Vị trí vạch khe (chưa hiệu chuẩn mm)")
    ax.set_ylabel("Tốc độ đếm (xung/s)")
    ax.set_title("Tốc độ đếm photon theo độ mở khe")
    ax.set_ylim(bottom=0)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(thu_muc / "bieu_do_hoan_tat.png", dpi=300)
    print(f"Da luu ket qua tai: {thu_muc}")
    plt.show(block=True)


def main():
    # Tao thu muc rieng cho moi lan chay, tranh ghi de du lieu cu.
    thu_muc = THU_MUC / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    thu_muc.mkdir(parents=True, exist_ok=False)
    tep_csv = thu_muc / "do_nhanh.csv"
    ket_qua = []
    print(f"Do {len(KHE)} vi tri khe, {GIAY} giay/khe.")
    print("Chi ve do thi sau khi do xong tat ca cac khe.")

    with tep_csv.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["khe_vach", "tong_xung", "thoi_gian_s", "xung_moi_giay"])
        f.flush()

        with serial.Serial(PORT, BAUD, timeout=0.5) as cong:
            time.sleep(2.2)  # Arduino Uno co the reset khi mo Serial
            for i, khe in enumerate(KHE, 1):
                input(f"[{i}/{len(KHE)}] Dat khe {khe}, bam Enter de do...")
                print(f"Dang do khe {khe} trong {GIAY} giay...")

                tong, tg, toc_do = do_mot_khe(cong, GIAY)
                dong = [khe, tong, tg, toc_do]
                ket_qua.append(dong)
                writer.writerow(dong)
                f.flush()  # Luu ngay sau moi vi tri khe

                print(f"Khe {khe}: {tong} xung | {tg:.6f} s | "
                      f"{toc_do:.2f} xung/s. Da luu, CHUA VE.")

    print("Da do du 12 khe. Dang ve do thi...")
    ve_bieu_do(ket_qua, thu_muc)
if __name__ == "__main__":
    main()
