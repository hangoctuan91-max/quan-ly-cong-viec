// Cửa sổ nhỏ của tiện ích: đăng nhập (người dùng tự gõ tên + PIN), xem thông báo, đếm hạn, thêm nhanh việc kèm link trang đang xem.
const $ = id => document.getElementById(id);
const bao = (s, loi) => { $("bao").textContent = s || ""; $("bao").className = loi ? "loi" : ""; };

async function hien() {
  const c = await cai_dat();
  $("may_chu").value = c.may_chu;
  $("ten").value = c.ten;
  $("vao").hidden = !!c.token; $("trong").hidden = !c.token;
  if (!c.token) return;
  $("ai").textContent = c.ten + " · " + c.may_chu.replace(/^https?:\/\//, "");
  try {
    const [h, ds] = await Promise.all([goi("dem_han", {}), goi("ds_thong_bao", {chi_chua_doc: true, n: 8})]);
    $("s-qua").textContent = h.qua_han || 0; $("s-nay").textContent = h.hom_nay || 0; $("s-sap").textContent = h.sap_han || 0;
    $("tb").replaceChildren(...(ds.length ? ds : [{noi_dung: "Không có thông báo mới", luc: ""}]).map(t => {
      const li = document.createElement("li");
      li.textContent = t.noi_dung;
      if (t.luc) { const s = document.createElement("small"); s.textContent = " " + String(t.luc).slice(11, 16); li.append(s); }
      return li;
    }));
  } catch (e) { bao(e.message, 1); if (!(await cai_dat()).token) hien(); }
  const [tab] = await chrome.tabs.query({active: true, currentWindow: true});
  if (tab && !$("v-ten").value) $("v-ten").value = (tab.title || "").slice(0, 120);
}

$("b-vao").onclick = async () => {
  const may_chu = ($("may_chu").value.trim() || MAC_DINH).replace(/\/+$/, "");
  if (!/^http:\/\/(127\.0\.0\.1|localhost):8770$/.test(may_chu)) {   // máy chủ trong LAN: xin quyền đúng địa chỉ đó
    const ok = await chrome.permissions.request({origins: [may_chu + "/*"]}).catch(() => false);
    if (!ok) return bao("Chưa cho phép tiện ích nối tới " + may_chu, 1);
  }
  await chrome.storage.local.set({may_chu});
  try {
    const r = await fetch(may_chu + "/api/dang_nhap", {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({ten: $("ten").value.trim(), pin: $("pin").value})}).then(x => x.json());
    $("pin").value = "";
    if (!r.ok) return bao(r.loi, 1);
    await chrome.storage.local.set({token: r.ket_qua.token, ten: r.ket_qua.nguoi.ten, da_bao: 0});
    bao("Đã đăng nhập");
    chrome.runtime.sendMessage("hoi_ngay");
    hien();
  } catch (e) { bao("Không nối được phần mềm – phần mềm đã mở chưa? (" + e.message + ")", 1); }
};

$("b-them").onclick = async () => {
  const [tab] = await chrome.tabs.query({active: true, currentWindow: true});
  const tieu_de = $("v-ten").value.trim();
  if (!tieu_de) return bao("Nhập tên việc", 1);
  try {
    const v = await goi("tao_viec", {tieu_de, han: $("v-han").value || "", mst: $("v-mst").value.trim(),
      mo_ta: tab && /^https?:/.test(tab.url || "") ? "Từ trang: " + tab.url : ""});
    bao("Đã thêm " + (v.ma || "việc") + ": " + v.tieu_de);
    $("v-ten").value = ""; $("v-mst").value = "";
  } catch (e) { bao(e.message, 1); }
};

$("b-mo").onclick = async () => chrome.tabs.create({url: (await cai_dat()).may_chu + "/"});
$("b-doc").onclick = async () => { try { await goi("doc_thong_bao", {}); chrome.action.setBadgeText({text: ""}); hien(); } catch (e) { bao(e.message, 1); } };
$("b-ra").onclick = async () => { await chrome.storage.local.remove(["token", "da_bao"]); chrome.action.setBadgeText({text: ""}); hien(); };
$("pin").addEventListener("keydown", e => { if (e.key === "Enter") $("b-vao").click(); });
hien();
