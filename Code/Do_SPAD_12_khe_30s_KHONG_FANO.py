# -*- coding: utf-8 -*-
"""Do SPAD 12 khe, 30 giay/khe; ve bieu do SAU KHI do xong 12 khe.

Can: pip install pyserial numpy matplotlib
Dung voi firmware PhotonCounter_SPAD_khong_loc_deadtime.ino
(kieu phan hoi: TIME, TONG, WINDOWS, OVERFLOW, KMAX, WINDOW_US, 0..KMAX, END).
Khong thay doi dead time hay xu ly xung cua SPAD.
"""
from pathlib import Path
import math
import time
import serial
import numpy as np
import matplotlib.pyplot as plt

PORT = "COM5"              # Neu Arduino tren COM6, doi thanh "COM6"
BAUD = 115200
GIAY = 30
KHE = [2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24]
THU_MUC = Path(__file__).resolve().parent / "ket_qua_SPAD"


def do_mot_khe(cong, giay):
    cong.reset_input_buffer()
    bat_dau = time.monotonic()
    cong.write(f"{giay}\n".encode("ascii"))
    cong.flush()
    het_han = bat_dau + giay + 25
    thong_tin, cot = {}, {}
    da_ket_thuc = False
    while time.monotonic() < het_han:
        dong = cong.readline().decode("ascii", errors="replace").strip()
        if not dong or dong.startswith("#"):
            continue
        if dong == "END":
            da_ket_thuc = True
            break
        if dong.startswith("ERROR"):
            raise RuntimeError(dong)
        phan = dong.split()
        if len(phan) != 2:
            raise RuntimeError(f"Dong Arduino khong hop le: {dong!r}")
        ten, gia_tri = phan
        if ten.isdigit():
            if int(ten) in cot:
                raise RuntimeError(f"Cot histogram lap lai: {ten}")
            cot[int(ten)] = int(gia_tri)
        else:
            thong_tin[ten] = int(gia_tri)

    thoi_gian_may = time.monotonic() - bat_dau
    if not da_ket_thuc:
        raise TimeoutError("Arduino khong tra END dung han")
    can_co = {"TIME", "TONG", "WINDOWS", "OVERFLOW", "KMAX", "WINDOW_US"}
    if not can_co.issubset(thong_tin):
        raise RuntimeError(f"Firmware chua dung phien ban: thieu {can_co-set(thong_tin)}")
    if sorted(cot) != list(range(thong_tin["KMAX"] + 1)):
        raise RuntimeError("Thieu cot histogram")
    hist = np.array([cot[i] for i in range(thong_tin["KMAX"] + 1)], dtype=np.int64)
    if int(hist.sum()) + thong_tin["OVERFLOW"] != thong_tin["WINDOWS"]:
        raise RuntimeError("Tong so cua so histogram khong khop")
    if thong_tin["TIME"] != thong_tin["WINDOWS"] * thong_tin["WINDOW_US"]:
        raise RuntimeError("TIME/WINDOWS/WINDOW_US khong dong bo")
    if thong_tin["OVERFLOW"] == 0 and int(np.dot(np.arange(len(hist)), hist)) != thong_tin["TONG"]:
        raise RuntimeError("Tong so xung histogram khong khop TONG")
    if thoi_gian_may < 0.9 * giay:
        raise RuntimeError(f"Arduino tra qua som ({thoi_gian_may:.2f} s), khong nhan so lieu")
    return hist, thong_tin, thoi_gian_may


def poisson(k, trung_binh):
    if trung_binh == 0:
        return np.where(k == 0, 1.0, 0.0)
    return np.exp(k * np.log(trung_binh) - trung_binh -
                  np.array([math.lgamma(int(i) + 1) for i in k]))


def luu_so_lieu(ket_qua, histograms, thong_tins):
    THU_MUC.mkdir(exist_ok=True)
    bang = np.asarray(ket_qua, dtype=float)
    np.savetxt(THU_MUC / "do_nhanh.csv", bang, delimiter=",", fmt="%.10g",
               header="khe_vach,xung_moi_giay,xung_moi_phut,so_xung_trung_binh_moi_cua_so,so_cua_so_tran,thoi_gian_may_s",
               comments="")
    np.savez_compressed(
        THU_MUC / "du_lieu_goc.npz",
        khe=bang[:, 0], kq=bang, hists=np.stack(histograms),
        totals=np.array([t["TONG"] for t in thong_tins]),
        times_us=np.array([t["TIME"] for t in thong_tins]),
        windows=np.array([t["WINDOWS"] for t in thong_tins]),
        overflow_windows=np.array([t["OVERFLOW"] for t in thong_tins]),
        window_us=thong_tins[0]["WINDOW_US"],
        kmax=thong_tins[0]["KMAX"], seconds=GIAY)


def ve_bieu_do(ket_qua, histograms, thong_tins):
    bang = np.asarray(ket_qua, dtype=float)
    fig, ax = plt.subplots(1, 2, figsize=(13.5, 5.2))

    # Bieu do 1: toc do dem (du lieu thuc nghiem)
    ax[0].plot(bang[:, 0], bang[:, 1], "o-", linewidth=2)
    ax[0].set_xticks(KHE)
    ax[0].set_xlabel("Vi tri vach khe (chua hieu chuan mm)")
    ax[0].set_ylabel("Xung TTL ghi nhan / giay")
    ax[0].set_title("Toc do dem theo khe")
    ax[0].grid(alpha=0.25)

    # Bieu do 2: histogram tai khe 24 va duong Poisson ly thuyet
    hist, tt = histograms[-1], thong_tins[-1]
    if tt["OVERFLOW"] != 0 or hist.sum() == 0:
        ax[1].text(0.5, 0.5, "Histogram chua du de so sanh Poisson\n(co cua so tran hoac khong co du lieu)",
                   ha="center", va="center", transform=ax[1].transAxes)
    else:
        k = np.arange(len(hist))
        trung_binh = float(np.dot(k, hist) / hist.sum())
        ax[1].bar(k, hist / hist.sum(), alpha=0.65, label="Thuc nghiem")
        ax[1].plot(k, poisson(k, trung_binh), "o-", ms=3, label="Poisson ly thuyet")
        ax[1].legend()
    ax[1].set_xlabel(f"So xung / cua so {tt['WINDOW_US']/1000:g} ms")
    ax[1].set_ylabel("Xac suat")
    ax[1].set_title(f"Phan bo tai khe {KHE[-1]}")
    ax[1].grid(alpha=0.25, axis="y")
    fig.suptitle(f"HOAN TAT: {len(KHE)}/{len(KHE)} khe, {GIAY} giay/khe")
    fig.tight_layout()
    fig.savefig(THU_MUC / "bieu_do_hoan_tat.png", dpi=200, bbox_inches="tight")

    # Luu histogram rieng cho tung khe; khong mo tung cua so
    for i, (khe, h, info) in enumerate(zip(KHE, histograms, thong_tins), 1):
        if info["OVERFLOW"] or h.sum() == 0:
            print(f"Khe {khe}: khong ve so sanh Poisson vi histogram tran/thieu")
            continue
        k = np.arange(len(h))
        mu = float(np.dot(k, h) / h.sum())
        f, a = plt.subplots(figsize=(7, 4.5))
        a.bar(k, h / h.sum(), alpha=0.65, label="Thuc nghiem")
        a.plot(k, poisson(k, mu), "o-", ms=3, label="Poisson ly thuyet")
        a.set_xlabel(f"So xung / cua so {info['WINDOW_US']/1000:g} ms")
        a.set_ylabel("Xac suat")
        a.set_title(f"Khe {khe}: so xung trung binh = {mu:.3f}")
        a.legend()
        f.tight_layout()
        f.savefig(THU_MUC / f"poisson_khe_{i:02d}.png", dpi=160)
        plt.close(f)

    print(f"Da luu so lieu va do thi tai: {THU_MUC}")
    plt.show(block=True)


def main():
    THU_MUC.mkdir(parents=True, exist_ok=True)
    print(f"Do {len(KHE)} khe, {GIAY} giay/khe; CHI VE KHI DO XONG 12 KHE.")
    print("Khong thay doi dead time cua SPAD.")
    print(f"Ket qua se luu tai: {THU_MUC}")
    ket_qua, histograms, thong_tins = [], [], []

    with serial.Serial(PORT, BAUD, timeout=0.5) as cong:
        time.sleep(2.2)  # Arduino Uno co the reset khi mo serial
        for i, khe in enumerate(KHE, 1):
            input(f"[{i}/{len(KHE)}] Dat khe {khe}, bam Enter de do {GIAY} giay...")
            print(f"Dang do khe {khe}...")
            hist, tt, thoi_gian_may = do_mot_khe(cong, GIAY)
            toc_do = tt["TONG"] / (tt["TIME"] / 1_000_000)
            trung_binh = (float(np.dot(np.arange(len(hist)), hist) / hist.sum())
                          if tt["OVERFLOW"] == 0 and hist.sum() > 0 else float("nan"))
            ket_qua.append([khe, toc_do, toc_do * 60, trung_binh,
                            tt["OVERFLOW"], thoi_gian_may])
            histograms.append(hist)
            thong_tins.append(tt)
            luu_so_lieu(ket_qua, histograms, thong_tins)
            print(f"Xong khe {khe}: {toc_do:.1f} xung/giay | "
                  f"{tt['TONG']} xung | {thoi_gian_may:.2f} s | "
                  f"tran={tt['OVERFLOW']}. Da luu, CHUA VE.")

    print("Da do du 12 khe. Dang ve va mo bieu do...")
    ve_bieu_do(ket_qua, histograms, thong_tins)


if __name__ == "__main__":
    main()
