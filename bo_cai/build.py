# -*- coding: utf-8 -*-
r"""Build Phần mềm Quản lý công việc + bộ cài: py -3 C:\QuanGia\lam\QuanLyCongViec\bo_cai\build.py
Kiểm thử trước (dừng nếu lỗi) -> QuanLyCongViec.exe (onedir) -> payload.zip -> CaiDat_QuanLyCongViec_<pb>.exe (bo_cai\dist)."""
import os
import shutil
import subprocess
import sys
import zipfile

BC = os.path.dirname(os.path.abspath(__file__))
MA = os.path.join(BC, "..", "ma_nguon")
LAM = os.path.join(BC, "_build")


def chay(*a, cwd=None):
    print(">", " ".join(a), flush=True)
    subprocess.run(list(a), cwd=cwd, check=True)


chay(sys.executable, os.path.join(MA, "kiem_tra_qlcv.py"), cwd=MA)
chay(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--distpath", os.path.join(LAM, "dist"),
     "--workpath", os.path.join(LAM, "work_app"), os.path.join(MA, "QuanLyCongViec.spec"))
goc = os.path.join(LAM, "dist", "QuanLyCongViec")
shutil.copytree(os.path.join(BC, "..", "tien_ich_chrome"), os.path.join(goc, "tien_ich_chrome"), dirs_exist_ok=True)
# bản online đi kèm (mỗi tài khoản Claude tự tạo artifact của mình từ đây – dong_bo online_tao)
chay(sys.executable, os.path.join(BC, "..", "ban_online", "nguon", "dung.py"))
shutil.copytree(os.path.join(BC, "..", "ban_online", "xuat"), os.path.join(goc, "ban_online"), dirs_exist_ok=True)
with zipfile.ZipFile(os.path.join(BC, "payload.zip"), "w", zipfile.ZIP_DEFLATED) as z:
    for r, _, fs in os.walk(goc):
        for f in fs:
            z.write(os.path.join(r, f), os.path.relpath(os.path.join(r, f), goc).replace(os.sep, "/"))
print("payload.zip:", os.path.getsize(os.path.join(BC, "payload.zip")) // 1024, "KB")
chay(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--distpath", os.path.join(BC, "dist"),
     "--workpath", os.path.join(LAM, "work_cai"), os.path.join(BC, "CaiDat_QuanLyCongViec.spec"))
print("XONG:", os.path.join(BC, "dist", "CaiDat_QuanLyCongViec_1.0.14.exe"))
