# -*- mode: python ; coding: utf-8 -*-
# Bộ cài một file Phần mềm Quản lý công việc. Build: py -3 C:\QuanGia\lam\QuanLyCongViec\bo_cai\build.py (tạo payload.zip trước)
import os
MA = os.path.join(SPECPATH, '..', 'ma_nguon')
assert os.path.isfile(os.path.join(SPECPATH, 'payload.zip')), 'chưa có payload.zip – chạy build.py'
a = Analysis([os.path.join(SPECPATH, 'cai_dat.py')], pathex=[SPECPATH, MA], binaries=[],
             datas=[(os.path.join(SPECPATH, 'payload.zip'), '.'), (os.path.join(MA, 'hinh'), 'hinh')],
             hiddenimports=['ket_noi_claude', 'go_cai', 'bo_nao_chung', 'he_thong', 'win_truc_tiep'],
             excludes=['numpy', 'pandas', 'PIL', 'matplotlib', 'openpyxl', 'lxml', 'cryptography', 'pymupdf', 'fitz'],
             noarchive=False, optimize=2)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='CaiDat_QuanLyCongViec_1.0.13', debug=False, strip=False,
          upx=False, runtime_tmpdir=None, console=False, version=os.path.join(SPECPATH, 'version_info.txt'),
          icon=os.path.join(MA, 'hinh', 'qlcv.ico'))
