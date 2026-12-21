# -*- coding: utf-8 -*-
"""Keo dán giữa trình duyệt (cau_noi.js) và lõi Quản lý công việc (cong_viec.py, api.py) chạy trong Pyodide trên Claude Artifacts."""
import json
import os

os.environ.setdefault("QLCV_DU_LIEU", "/du_lieu")
os.environ["QLCV_TIEN_TO"] = "on"
os.environ.setdefault("BO_NAO_CHUNG", "/khong_co_nao_chung")   # bản online không có não chung trên máy

import api as A  # noqa: E402
import cong_viec as C  # noqa: E402

C._db()
C.online_khoi_tao()


def _ra(v):
    return json.dumps(v, ensure_ascii=False, default=str, sort_keys=True)


def goi_json(ten, body, nguoi):
    """Mọi tham số là chuỗi JSON (từ cau_noi.js)."""
    try:
        return _ra({"ok": True, "kq": A.goi(json.loads(ten), json.loads(body) or {}, json.loads(nguoi))})
    except Exception as e:  # noqa: BLE001 – trả lỗi cho giao diện như máy chủ web
        return _ra({"ok": False, "loi": str(e), "quyen": isinstance(e, PermissionError)})


def ham_json(ten, *thamso):
    """Gọi thẳng một hàm lõi (đồng bộ, người, tệp…)."""
    try:
        return _ra({"ok": True, "kq": getattr(C, json.loads(ten))(*[json.loads(x) for x in thamso])})
    except Exception as e:  # noqa: BLE001
        return _ra({"ok": False, "loi": str(e)})


def ds_bang():
    return _ra({"bang": C._DB_BANG, "so": list(C._DB_SO)})
