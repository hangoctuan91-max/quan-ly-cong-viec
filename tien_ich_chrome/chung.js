// Dùng chung cho popup và nền: gọi API Phần mềm 6 bằng token (máy chủ luôn bắt tiện ích đăng nhập tên + PIN).
const MAC_DINH = "http://127.0.0.1:8770";

async function cai_dat() {
  const o = await chrome.storage.local.get(["may_chu", "token", "ten"]);
  return {may_chu: (o.may_chu || MAC_DINH).replace(/\/+$/, ""), token: o.token || "", ten: o.ten || ""};
}

async function goi(ten, body) {
  const c = await cai_dat();
  const r = await fetch(c.may_chu + "/api/" + ten, {
    method: "POST",
    headers: {"Content-Type": "application/json", "X-Token": c.token},
    body: JSON.stringify(body || {}),
  });
  const d = await r.json().catch(() => ({ok: false, loi: "máy chủ trả lời lạ (HTTP " + r.status + ")"}));
  if (r.status === 401 || (!d.ok && /cần đăng nhập/.test(d.loi || ""))) { await chrome.storage.local.remove("token"); throw new Error("Hết phiên – đăng nhập lại"); }
  if (!d.ok) throw new Error(d.loi || "lỗi");
  return d.ket_qua;
}
