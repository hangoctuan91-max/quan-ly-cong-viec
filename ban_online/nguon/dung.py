# -*- coding: utf-8 -*-
"""Dựng bản online (Claude Artifacts) từ ĐÚNG mã của bản cài trên máy: giao diện ui/ + lõi cong_viec.py, api.py.
Kết quả ở ban_online/xuat/ (index.html, cau_noi.js, ui/…, py/*.txt) – đưa lên Artifacts bằng publish_files.
Chạy:  py -3 dung.py"""
import os
import shutil

NGUON = os.path.dirname(os.path.abspath(__file__))
GOC = os.path.dirname(os.path.dirname(NGUON))            # .../QuanLyCongViec
MA = os.path.join(GOC, "ma_nguon")
XUAT = os.path.join(os.path.dirname(NGUON), "xuat")


def chep(a, b):
    os.makedirs(os.path.dirname(b), exist_ok=True)
    shutil.copyfile(a, b)
    return b


def dung():
    ra = [chep(os.path.join(NGUON, "vo.html"), os.path.join(XUAT, "index.html")),
          chep(os.path.join(NGUON, "cau_noi.js"), os.path.join(XUAT, "cau_noi.js"))]
    for t in ("app.js", "app.css", "logo.png", "logo_3ttax.png"):
        ra.append(chep(os.path.join(MA, "ui", t), os.path.join(XUAT, "ui", t)))
    # .txt: trang Artifacts phục vụ tệp theo đuôi; lõi Python nạp bằng fetch rồi chạy trong Pyodide
    for t, nguon in (("cong_viec", MA), ("tu_dong", MA), ("api", MA), ("may_ao", NGUON)):
        ra.append(chep(os.path.join(nguon, t + ".py"), os.path.join(XUAT, "py", t + ".txt")))
    # bộ chạy Python (Pyodide 0.27.7 chính thức, ban_online/pyodide/) nằm ngay trong trang; Artifacts không phục vụ
    # .zip/.whl nên hai loại đó lưu base64 dạng .b64.txt – cau_noi.js giải mã lại khi Pyodide xin tệp gốc
    import base64
    PY = os.path.join(os.path.dirname(NGUON), "pyodide")
    for t in sorted(os.listdir(PY)):
        a = os.path.join(PY, t)
        if t.endswith((".zip", ".whl")):
            b = os.path.join(XUAT, "pyodide", t + ".b64.txt")
            os.makedirs(os.path.dirname(b), exist_ok=True)
            with open(a, "rb") as f, open(b, "w", encoding="ascii") as g:
                g.write(base64.b64encode(f.read()).decode())
            ra.append(b)
        else:
            ra.append(chep(a, os.path.join(XUAT, "pyodide", t)))
    return ra


if __name__ == "__main__":
    for x in dung():
        print(os.path.relpath(x, XUAT), os.path.getsize(x))
