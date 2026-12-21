# -*- mode: python ; coding: utf-8 -*-
# Phần mềm 6 – Quản lý công việc (onedir). Build: py -3 C:\QuanGia\lam\QuanLyCongViec\bo_cai\build.py
import os
a = Analysis([os.path.join(SPECPATH, 'app.py')], pathex=[SPECPATH], binaries=[],
             datas=[(os.path.join(SPECPATH, 'hinh'), 'hinh'), (os.path.join(SPECPATH, 'ui'), 'ui')],
             hiddenimports=['api', 'cong_viec', 'tu_dong', 'may_chu', 'mcp_server', 'he_thong', 'khay', 'ghi_chu_noi', 'go_cai', 'cap_nhat',
                            'ban_quyen', 'ket_noi_claude', 'bo_nao_chung', 'ai_khac', 'smtplib', 'email.mime.text',
                            'cryptography.hazmat.primitives.asymmetric.ed25519', 'cryptography.hazmat.primitives.serialization'],
             excludes=['numpy', 'pandas', 'matplotlib', 'scipy', 'IPython', 'PIL'],
             noarchive=False, optimize=2)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='QuanLyCongViec', debug=False, strip=False, upx=False, console=False,
          version=os.path.join(SPECPATH, 'version_info.txt'), icon=os.path.join(SPECPATH, 'hinh', 'qlcv.ico'))
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='QuanLyCongViec')
