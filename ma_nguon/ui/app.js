/* Quản lý công việc – giao diện web (máy chủ, máy khác trong LAN, điện thoại). Không thư viện ngoài. */
"use strict";
const $ = (s, g = document) => g.querySelector(s), $$ = (s, g = document) => [...g.querySelectorAll(s)];
const S = {toi: null, nguoi: [], bang: [], tt: {}, hen: [], tb_cuoi: 0, bd: {}};
const TOKEN = () => localStorage.getItem("qlcv_tk") || "";
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const MAU_ND = ["#2563eb", "#7c3aed", "#db2777", "#ea580c", "#059669", "#0891b2", "#4f46e5", "#b45309"];
const mau = s => MAU_ND[[...String(s || "")].reduce((a, c) => a + c.charCodeAt(0), 0) % MAU_ND.length];
const viet_tat = t => String(t || "?").trim().split(/\s+/).slice(-2).map(x => x[0]).join("").toUpperCase();
const TINH_HAN = {qua_han: ["Quá hạn", "do"], hom_nay: ["Hôm nay", "cam"], sap_han: ["Sắp hạn", "cam"], sap_den_han: ["≤ 7 ngày", "xanh"],
  con_han: ["Còn hạn", ""], chua_nhap_han: ["Chưa nhập hạn", ""], xong: ["Xong", "luc"]};
const LOC = [["tat_ca", "Tất cả"], ["hom_nay", "Hôm nay"], ["sap_han", "Sắp hạn (3 ngày)"], ["sap_den_han", "Sắp đến hạn (7 ngày)"],
  ["qua_han", "Quá hạn"], ["chua_nhap_han", "Chưa nhập hạn"], ["can_theo_doi", "Cần theo dõi lại"]];
const UU = {thap: "Thấp", vua: "Vừa", cao: "Cao", gap: "Gấp"};
const MAU_GC = ["#fff7b1", "#ffd8e1", "#d7f5d7", "#d6ecff", "#eadcff", "#ffe2c2", "#eeeeee"];
const LOAI_GC = {ghi_chu: "Ghi chú", khach: "Cần báo khách", ai: "AI ghi", bat_thuong: "Bất thường", theo_doi: "Theo dõi công ty"};

const ON = () => window.QLCV_ONLINE;   // bản online (Claude Artifacts) cắm lõi Python chạy trong trình duyệt vào đây
// tên gợi nhớ (chỉ mình thấy) thay cho tên thật ở mọi chỗ hiện "ten_tu" / người giao / chat riêng
function doi_ten(x, sau = 0) {
  if (!x || typeof x !== "object" || sau > 4 || !S.bd || !Object.keys(S.bd).length) return x;
  if (Array.isArray(x)) { x.forEach(y => doi_ten(y, sau + 1)); return x; }
  if (x.tu && "ten_tu" in x && S.bd[x.tu]) x.ten_tu = S.bd[x.tu];
  if (x.nguoi_giao && "ten_nguoi_giao" in x && S.bd[x.nguoi_giao]) x.ten_nguoi_giao = S.bd[x.nguoi_giao];
  if (Array.isArray(x.thanh_vien) && "ten" in x && "loai" in x) {
    const khac = x.loai === "rieng" ? x.thanh_vien.find(i => i !== (S.toi || {}).id) : null, t = S.bd[x.id] || (khac && S.bd[khac]);
    if (t) { x.ten_goc = x.ten_goc || x.ten; x.ten = t; }
  }
  for (const k in x) if (x[k] && typeof x[k] === "object") doi_ten(x[k], sau + 1);
  return x;
}
async function api(ten, body = {}) {
  if (ON()) return doi_ten(await ON().api(ten, body));
  const r = await fetch("/api/" + ten, {method: "POST", headers: {"Content-Type": "application/json", "X-Token": TOKEN()}, body: JSON.stringify(body)});
  const d = await r.json().catch(() => ({ok: false, loi: "máy chủ không trả lời"}));
  if (r.status === 401) { hien_dang_nhap(); throw new Error(d.loi || "cần đăng nhập"); }
  if (!d.ok) throw new Error(d.loi || "lỗi");
  return doi_ten(d.ket_qua);
}
async function tai_len(file) {
  if (ON()) return ON().tai_len(file);
  const r = await fetch("/api/tai_len?ten=" + encodeURIComponent(file.name), {method: "POST", headers: {"X-Token": TOKEN()}, body: file});
  const d = await r.json(); if (!d.ok) throw new Error(d.loi); return d.ket_qua;
}
const link_tep = (t, xem) => ON() ? ON().link_tep(t, xem) : `/tep/${t.id}?tk=${encodeURIComponent(TOKEN())}${xem ? "&xem=1" : ""}`;
// hộp hỏi ngay trong trang (Artifacts chặn confirm / prompt của trình duyệt): await hoi("…") -> true/false; await hoi("…", "mặc định") -> chữ / null
function hoi(cau, mac_dinh) {
  return new Promise(xong => {
    const d = document.createElement("div"); d.className = "hoi-nen";
    d.innerHTML = `<form class="hoi-hop"><p></p>${mac_dinh !== undefined ? '<input name="o" autocomplete="off">' : ""}<div class="hang"><span class="gian"></span>
      <button type="button" class="nut" data-k="0">Hủy</button><button class="nut chinh" type="submit">${mac_dinh !== undefined ? "OK" : "Đồng ý"}</button></div></form>`;
    $("p", d).textContent = cau; document.body.append(d);
    const o = $("input", d); if (o) { o.value = mac_dinh || ""; o.focus(); o.select(); } else $("[type=submit]", d).focus();
    const het = v => { d.remove(); xong(v); };
    $("[data-k]", d).onclick = () => het(mac_dinh !== undefined ? null : false);
    $("form", d).onsubmit = e => { e.preventDefault(); het(mac_dinh !== undefined ? o.value : true); };
    d.onkeydown = e => { if (e.key === "Escape") { e.stopPropagation(); het(mac_dinh !== undefined ? null : false); } };
  });
}
// báo ra ngoài: cửa sổ thông báo của hệ điều hành (bản cài / ứng dụng) – trong trang thì hiện ô báo nhanh
function bao_he_thong(chu) {
  if (ON() && ON().bao_he_thong) return ON().bao_he_thong(chu);
  if ("Notification" in window && Notification.permission === "granted" && document.hidden) new Notification("Quản lý công việc", {body: chu, icon: "/ui/logo.png"});
  else bao("🔔 " + chu);
}
const CAM_XUC = ["👍", "❤️", "😂", "😮", "😢", "😡"];
// dải cảm xúc dưới tin nhắn / bình luận; loai = "tin" | "bl"
function ve_cx(loai, id, cx) {
  cx = cx || {};
  const co = Object.entries(cx).filter(([, ds]) => ds.length);
  return `<div class="cx" data-cx-${loai}="${id}">${co.map(([k, ds]) => `<button class="cx-dem ${ds.includes(S.toi.id) ? "cua-toi" : ""}" data-b="${k}" title="${esc(ds.map(ten_nd).join(", "))}">${k} ${ds.length}</button>`).join("")}
    <span class="cx-chon"><button class="cx-mo" title="Thả cảm xúc">${co.length ? "＋" : "👍 Thích"}</button><span class="cx-ds">${CAM_XUC.map(k => `<button data-b="${k}">${k}</button>`).join("")}</span></span></div>`;
}
function gan_cx(goc, sau) {
  $$("[data-cx-tin],[data-cx-bl]", goc).forEach(d => $$("[data-b]", d).forEach(b => b.onclick = async e => {
    e.preventDefault(); e.stopPropagation();
    const kq = await lam(() => api("tha_cam_xuc", d.dataset.cxTin ? {tin_id: +d.dataset.cxTin, bieu_tuong: b.dataset.b} : {binh_luan_id: +d.dataset.cxBl, bieu_tuong: b.dataset.b}));
    d.outerHTML = ve_cx(d.dataset.cxTin ? "tin" : "bl", d.dataset.cxTin || d.dataset.cxBl, kq.cam_xuc); gan_cx(goc, sau); if (sau) sau();
  }));
}
async function dat_ten_goi_nho(doi_tuong, ten_that) {
  const t = await hoi(`Tên gợi nhớ cho "${ten_that}" (chỉ bạn thấy; để trống = dùng tên thật)`, S.bd[doi_tuong] || "");
  if (t === null) return false;
  await lam(() => api("dat_biet_danh", {doi_tuong, ten: t.trim()}), t.trim() ? "Đã đặt tên gợi nhớ" : "Đã dùng lại tên thật");
  S.bd = await api("ds_biet_danh").catch(() => S.bd); return true;
}
function bao(chu, loi) { const d = document.createElement("div"); d.textContent = chu; if (loi) d.className = "loi"; $("#bao-nhanh").append(d); setTimeout(() => d.remove(), loi ? 6000 : 3000); }
async function lam(f, xong) { try { const k = await f(); if (xong) bao(xong); return k; } catch (e) { bao(e.message, 1); throw e; } }
const ngay_vn = s => s ? s.slice(0, 10).split("-").reverse().join("/") + (s.length > 10 ? " " + s.slice(11, 16) : "") : "";
const iso = d => new Date(d.getTime() - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10);
const hom_nay = () => iso(new Date());
const ten_nd = id => (S.bd || {})[id] || (S.nguoi.find(n => n.id === id) || {}).ten || id || "";
function anh(id, ten, nho) { ten = ten || ten_nd(id); return `<span class="anh-dd" style="background:${mau(id || ten)}${nho ? ";width:22px;height:22px;font-size:10px" : ""}" title="${esc(ten)}">${esc(viet_tat(ten))}</span>`; }
function chon_nd(ten, chon = [], nhieu = true) {   // bạn bè đã kết bạn xếp lên đầu
  const ban = new Set(S.ban || []), ds = [...S.nguoi].sort((a, b) => (ban.has(b.id) - ban.has(a.id)));
  return `<select name="${ten}" ${nhieu ? "multiple size=5" : ""}>${nhieu ? "" : '<option value="">—</option>'}${ds
    .map(n => `<option value="${n.id}" ${chon.includes(n.id) ? "selected" : ""}>${esc(ten_nd(n.id) || n.ten)}${n.loai === "ai" ? " 🤖" : ""}${ban.has(n.id) ? " · bạn bè" : ""}</option>`).join("")}</select>`;
}
/* ---------------- trưởng nhóm / phó nhóm (thẻ việc và nhóm chat) ---------------- */
const la_qt = (dt, tao) => !!dt && (S.toi.vai_tro === "quan_tri" || S.toi.id === dt.truong || (dt.pho || []).includes(S.toi.id) || (!dt.truong && S.toi.id === tao));
const huy_hieu_qt = (dt, id) => !dt ? "" : id === dt.truong ? ' <span class="nhan qt-truong" title="Trưởng nhóm">👑 Trưởng nhóm</span>'
  : (dt.pho || []).includes(id) ? ' <span class="nhan qt-pho" title="Phó nhóm">⭐ Phó nhóm</span>' : (dt.cam_chat || []).includes(id) ? ' <span class="nhan" title="Bị hạn chế gửi tin">🔇 hạn chế</span>' : "";
// o: {tieu_de, dt (thẻ / nhóm), tao (người tạo), tv: [id], goi: (thamso) => Promise, sau, them_html, khi_mo}
function hop_quyen(o) {
  const dt = o.dt, qt = la_qt(dt, o.tao), truong_hoac_tao = S.toi.vai_tro === "quan_tri" || S.toi.id === dt.truong || (!dt.truong && S.toi.id === o.tao);
  const duoc_them = !dt.chi_qt_them || qt;
  modal(`<h3>${esc(o.tieu_de)}</h3>
    <p class="mo nho">${dt.truong ? `Trưởng nhóm: <b>${esc(ten_nd(dt.truong))}</b>` : `Chưa bổ nhiệm trưởng nhóm – người tạo (${esc(ten_nd(o.tao) || "")}) giữ quyền quản trị`}
      · ${dt.chi_qt_them ? "chỉ trưởng / phó nhóm được thêm thành viên" : "mọi người được thêm thành viên"}</p>
    <div class="cot">${o.tv.map(id => `<div class="hang tv-dong">${anh(id)} <span class="gian">${esc(ten_nd(id))}${huy_hieu_qt(dt, id)}</span>
      ${truong_hoac_tao && id !== dt.truong ? `<button class="nut nho" data-q="truong" data-id="${id}" title="Bổ nhiệm trưởng nhóm">👑</button>` : ""}
      ${qt && id !== dt.truong ? `<button class="nut nho" data-q="pho" data-id="${id}" title="${(dt.pho || []).includes(id) ? "Bỏ phó nhóm" : "Bổ nhiệm phó nhóm"}">${(dt.pho || []).includes(id) ? "☆ bỏ phó" : "⭐ phó"}</button>` : ""}
      ${qt && id !== S.toi.id && id !== dt.truong ? `<button class="nut nho" data-q="cam" data-id="${id}">${(dt.cam_chat || []).includes(id) ? "🔊 bỏ hạn chế" : "🔇 hạn chế"}</button>
        <button class="nut nho" data-q="bot" data-id="${id}" title="Mời ra khỏi nhóm">🚪</button>` : ""}
      ${id === S.toi.id && id !== dt.truong ? `<button class="nut nho" data-q="roi" data-id="${id}">Rời</button>` : ""}
      ${o.them_dong ? o.them_dong(id) : ""}</div>`).join("")}</div>
    ${qt ? `<div style="margin-top:8px">${o_chon("chi_qt", "Chỉ trưởng / phó nhóm được thêm thành viên", dt.chi_qt_them)}</div>` : ""}
    ${duoc_them ? `<label style="margin-top:10px">Thêm thành viên (bạn bè, nhân viên)${chon_nd("them", [])}</label><button class="nut chinh" id="q-them">Thêm</button>`
      : '<p class="mo nho">Chỉ trưởng / phó nhóm thêm được thành viên.</p>'}`, m => {
    const chay = async (ts, chu) => { await lam(() => o.goi(ts), chu); dong_modal(); if (o.sau) o.sau(); };
    $$("[data-q]", m).forEach(b => b.onclick = async () => {
      const id = b.dataset.id, q = b.dataset.q;
      if (q === "truong") { if (await hoi(`Bổ nhiệm ${ten_nd(id)} làm trưởng nhóm? Trưởng nhóm có toàn quyền quản trị.`)) chay({truong: id}, "Đã bổ nhiệm trưởng nhóm"); }
      else if (q === "pho") { const p = dt.pho || []; chay({pho: p.includes(id) ? p.filter(x => x !== id) : [...p, id]}, "Đã cập nhật phó nhóm"); }
      else if (q === "cam") chay((dt.cam_chat || []).includes(id) ? {bo_cam: [id]} : {cam: [id]}, "Đã cập nhật");
      else if (q === "bot" || q === "roi") { if (await hoi(q === "roi" ? "Rời khỏi nhóm này?" : `Mời ${ten_nd(id)} ra khỏi nhóm?`)) chay({bot: [id]}, "Đã cập nhật"); }
    });
    const ck = $("[name=chi_qt]", m); if (ck) ck.onchange = () => chay({chi_qt_them: ck.checked}, "Đã đổi quyền thêm thành viên");
    const bt = $("#q-them", m); if (bt) bt.onclick = () => { const ds = gia_tri_chon($("[name=them]", m)); if (ds.length) chay({them: ds}, "Đã thêm"); };
    if (o.khi_mo) o.khi_mo(m);
  });
}
const gia_tri_chon = el => [...el.selectedOptions].map(o => o.value).filter(Boolean);
const tach_nhan = s => s.split(",").map(x => x.trim()).filter(Boolean);
const o_chon = (ten, chu, co) => `<label class="hang" style="flex-direction:row;color:var(--chu)"><input type="checkbox" name="${ten}" ${co ? "checked" : ""}> ${chu}</label>`;
function modal(html, mo) { $(".modal-hop").classList.remove("rong"); $("#modal-than").innerHTML = html; $("#modal").classList.remove("an"); if (mo) mo($("#modal-than")); goi_y_mst($("#modal-than")); }
// mọi ô MST gõ tay: gợi ý từ danh sách công ty (Quản gia / não chung + công ty khai ở đây), hiện tên công ty bên dưới;
// có ô "ten" cạnh (Công ty mới) mà còn trống thì tự điền tên
let DS_CT_GOI_Y = null;
function goi_y_mst(goc) {
  const o = $$("input[name=mst]:not([list]), input#g-mst:not([list])", goc).filter(x => !x.readOnly);
  if (!o.length) return;
  (DS_CT_GOI_Y ? Promise.resolve(DS_CT_GOI_Y) : api("ds_cong_ty").then(d => (DS_CT_GOI_Y = d))).then(d => {
    let dl = document.getElementById("dl-mst-chung");
    if (!dl) { dl = document.createElement("datalist"); dl.id = "dl-mst-chung"; document.body.appendChild(dl); }
    dl.innerHTML = d.map(c => `<option value="${esc(c.mst)}">${esc(c.ten || "")}</option>`).join("");
    o.forEach(x => {
      x.setAttribute("list", "dl-mst-chung"); x.setAttribute("autocomplete", "off");
      const goi = document.createElement("small"); goi.className = "mo"; x.insertAdjacentElement("afterend", goi);
      const ten = x.closest(".cot")?.querySelector("input[name=ten]");
      const hien = () => { const c = d.find(c => c.mst === x.value.trim()); goi.textContent = c ? (c.ten || "") : "";
        if (c && c.ten && ten && !ten.value.trim()) ten.value = c.ten; };
      x.addEventListener("input", hien); hien();
    });
  }).catch(() => {});
}
// hộp hỏi Có / Không của phần mềm (confirm() của trình duyệt bị chặn ở bản online) – lớp riêng, không đè hộp đang mở
function hoi(chu) {
  return new Promise(xong => {
    const l = document.createElement("div");
    l.style.cssText = "position:fixed;inset:0;z-index:9999;background:rgba(0,0,0,.45);display:flex;align-items:center;justify-content:center";
    l.innerHTML = '<div class="the" style="max-width:440px;margin:16px;background:#fff;color:#222"><p style="white-space:pre-line;margin:0 0 14px"></p>'
      + '<div class="hang" style="justify-content:flex-end;gap:8px"><button class="nut" data-k="0">Không</button><button class="nut nguy" data-k="1">Đồng ý</button></div></div>';
    l.querySelector("p").textContent = chu;
    l.onclick = e => { const k = e.target.dataset && e.target.dataset.k; if (k == null && e.target !== l) return; l.remove(); xong(k === "1"); };
    document.body.append(l); l.querySelector("[data-k='0']").focus();
  });
}
function dong_modal() { $("#modal").classList.add("an"); $("#modal-than").innerHTML = ""; $(".modal-hop").classList.remove("rong"); }
const tai_lai = () => (S.tai_lai ? S.tai_lai() : dieu_huong());

/* ---------------- trang ---------------- */
const TRANG = {
  tong_quan: ["📊", "Tổng quan", tr_tong_quan], nho_viec: ["🗒️", "Nhớ việc hằng ngày", tr_nho_viec], chat: ["💬", "Chat", tr_chat],
  bang: ["🗂️", "Bảng việc", tr_bang], lich: ["📅", "Lịch & nhắc việc", tr_lich], ghi_chu: ["📝", "Ghi chú", tr_ghi_chu],
  cong_ty: ["🏢", "Công ty", tr_cong_ty], han_nop: ["⏰", "Hạn nộp & giao hàng loạt", tr_han_nop], bao_cao: ["📈", "Báo cáo", tr_bao_cao],
  quy_trinh: ["🔁", "Quy trình mẫu", tr_quy_trinh], muc_tieu: ["🎯", "Mục tiêu (OKR)", tr_muc_tieu], tim_file: ["🔎", "Tìm file", tr_tim_file],
  thung_rac: ["🗑️", "Thùng rác", tr_thung_rac], cau_hinh: ["⚙️", "Cấu hình", tr_cau_hinh], huong_dan: ["📖", "Hướng dẫn", tr_huong_dan]};
const NHOM_MENU = [["Làm việc", ["tong_quan", "nho_viec", "chat", "bang", "lich", "ghi_chu"]],
  ["Quản lý", ["cong_ty", "han_nop", "bao_cao", "quy_trinh", "muc_tieu"]], ["Khác", ["tim_file", "thung_rac", "cau_hinh", "huong_dan"]]];
const TAB_DUOI = ["tong_quan", "bang", "chat", "lich", "ghi_chu"];

function ve_menu() {
  $("#menu").innerHTML = NHOM_MENU.map(([t, ds]) => `<div class="nhom">${t}</div>` + ds.map(k =>
    `<a href="#${k}" data-k="${k}"><span>${TRANG[k][0]}</span>${TRANG[k][1]}</a>`).join("")).join("");
  $("#tab-duoi").innerHTML = TAB_DUOI.map(k => `<a href="#${k}" data-k="${k}"><span>${TRANG[k][0]}</span>${TRANG[k][1].split(" ")[0]}</a>`).join("");
}
function dieu_huong() {
  const [k, ...thamso] = (location.hash.slice(1) || "tong_quan").split("/");
  if (k === "viec" && thamso[0]) { history.replaceState(null, "", "#nho_viec"); dieu_huong(); mo_viec(decodeURIComponent(thamso[0])); return; }
  const t = TRANG[k] || TRANG.tong_quan;
  $$("#menu a, #tab-duoi a").forEach(a => a.classList.toggle("dang", a.dataset.k === k));
  $("#tieu-de-trang").textContent = t[1]; document.title = t[1] + " – Quản lý công việc";
  document.body.classList.remove("mo-menu"); S.hen.forEach(clearInterval); S.hen = []; S.tai_lai = null;
  $("#trang").innerHTML = '<div class="trong">Đang tải…</div>'; $("#trang").classList.remove("trang-bang"); $("#trang").style.background = "";
  t[2]($("#trang"), thamso.map(decodeURIComponent)).catch(e => { $("#trang").innerHTML = `<div class="trong loi">${esc(e.message)}</div>`; });
}

/* ---------- tổng quan ---------- */
async function tr_tong_quan(el) {
  const d = await api("tong_quan", {});
  const h = d.dem_han_cua_toi || d.dem_han || {};
  el.innerHTML = `<div class="luoi" style="grid-template-columns:repeat(auto-fill,minmax(150px,1fr))">
    ${[["qua_han", "Quá hạn", "do"], ["hom_nay", "Hôm nay", "cam"], ["sap_han", "Sắp hạn (3 ngày)", "cam"], ["sap_den_han", "Trong 7 ngày", ""],
      ["chua_nhap_han", "Chưa nhập hạn", ""], ["tat_ca", "Việc của tôi đang mở", "luc"]].map(([k, t, c]) =>
      `<div class="o-so ${c}" data-loc="${k}"><div class="mo nho">${t}</div><div class="so-lon">${h[k] || 0}</div></div>`).join("")}</div>
  <div class="luoi luoi2" style="margin-top:14px">
    <div class="the"><h3>📌 Việc của tôi</h3>${bang_viec_gon(d.viec_cua_toi)}</div>
    <div class="cot">
      <div class="the"><h3>📅 Hôm nay</h3>${(d.lich_hom_nay || []).length ? d.lich_hom_nay.map(x => `<div class="hang" style="padding:3px 0">
        <span class="nhan" style="background:${x.mau || "#64748b"};color:#fff">${x.ca_ngay ? "Cả ngày" : (x.bat_dau || "").slice(11, 16)}</span>${esc(x.tieu_de)}</div>`).join("")
        : '<div class="mo">Không có lịch hẹn hôm nay</div>'}</div>
      <div class="the"><h3>⚠️ Bất thường AI ghi</h3>${(d.bat_thuong || []).length ? d.bat_thuong.map(g => `<div style="padding:4px 0;border-bottom:1px solid #f1f1f1">
        <b>${esc(g.tieu_de || "")}</b> ${g.mst ? `<a href="#cong_ty/${g.mst}" class="nhan">${g.mst}</a>` : ""}<div class="nho">${esc((g.noi_dung || "").slice(0, 200))}</div>
        <small class="mo">${esc(g.ten_tu || "")} · ${ngay_vn(g.tao_luc)}</small></div>`).join("") : '<div class="mo">Chưa có điều bất thường</div>'}</div>
    </div></div>`;
  $$(".o-so", el).forEach(o => o.onclick = () => { localStorage.setItem("qlcv_loc", o.dataset.loc); localStorage.setItem("qlcv_cua_toi", "1"); location.hash = "bang"; });
  gan_mo_viec(el);
}
function nhan_han(v) { const [t, c] = TINH_HAN[v.tinh_han] || ["", ""]; return t ? `<span class="nhan ${c}">${t}${v.han ? " · " + ngay_vn(v.han) : ""}</span>` : ""; }
function bang_viec_gon(ds) {
  if (!ds || !ds.length) return '<div class="mo">Không có việc</div>';
  return `<table class="bang-ds"><tbody>${ds.map(v => `<tr data-viec="${v.id}" style="cursor:pointer"><td><span class="mo nho">${v.ma}</span> ${esc(v.tieu_de)}
    ${v.cong_ty || v.mst ? `<div class="mo nho">${esc(v.cong_ty || v.mst)}</div>` : ""}</td><td>${nhan_han(v)}</td></tr>`).join("")}</tbody></table>`;
}
function gan_mo_viec(el) { $$("[data-viec]", el).forEach(r => r.onclick = e => { e.stopPropagation(); mo_viec(r.dataset.viec); }); }

/* ---------- nhớ việc hằng ngày ---------- */
async function tr_nho_viec(el) {
  const f = JSON.parse(localStorage.getItem("qlcv_nv") || "{}");
  el.innerHTML = `<div class="hang" style="margin-bottom:12px">
    <label>Người làm${chon_nd("nguoi_lam", f.nguoi_lam ? [f.nguoi_lam] : [], false)}</label>
    <label>Từ ngày<input type="date" name="tu_ngay" value="${f.tu_ngay || iso(new Date(Date.now() - 30 * 864e5))}"></label>
    <label>Đến ngày<input type="date" name="den_ngay" value="${f.den_ngay || ""}"></label>
    <label>Nhãn<select name="nhan"><option value="">Tất cả</option>${(S.tt.nhan || []).map(n => `<option ${f.nhan === n ? "selected" : ""}>${n}</option>`).join("")}</select></label>
    <label class="gian">Tìm<input name="tu_khoa" value="${esc(f.tu_khoa || "")}" placeholder="việc, công ty, MST, mã"></label>
    <button class="nut chinh" id="nv-them" style="align-self:flex-end">＋ Ghi việc</button></div><div id="nv-ds"></div>`;
  const tai = async () => {
    const q = {}; $$("select,input", el).forEach(i => { if (i.name && i.value) q[i.name] = i.value; });
    localStorage.setItem("qlcv_nv", JSON.stringify(q));
    const ds = await api("nho_viec", q);
    const hn = hom_nay(), hq = iso(new Date(Date.now() - 864e5));
    $("#nv-ds").innerHTML = ds.length ? ds.map(g => `<div class="the" style="margin-bottom:12px"><h3>${g.ngay === hn ? "Hôm nay" : g.ngay === hq ? "Hôm qua" : ngay_vn(g.ngay)}
      <span class="mo nho">${g.viec.length} việc</span></h3><table class="bang-ds"><thead><tr><th>Mã</th><th>Việc</th><th class="an-dt">Khách hàng</th>
      <th class="an-dt">Người làm</th><th>Hạn / trạng thái</th></tr></thead><tbody>${g.viec.map(v => `<tr data-viec="${v.id}" style="cursor:pointer">
      <td class="mo nho">${v.ma}</td><td>${esc(v.tieu_de)}<div>${(v.nhan || []).map(n => `<span class="nhan">${esc(n)}</span>`).join("")}</div></td>
      <td class="an-dt">${esc(v.cong_ty || v.mst || "")}</td><td class="an-dt">${esc((v.ten_nguoi_lam || []).join(", "))}</td><td>${nhan_han(v)}</td></tr>`).join("")}</tbody></table></div>`).join("")
      : '<div class="trong">Không có việc trong khoảng này</div>';
    gan_mo_viec(el);
  };
  $$("select,input", el).forEach(i => i.onchange = tai);
  $("#nv-them").onclick = () => sua_viec_moi({bang_id: "chung"}, tai);
  S.tai_lai = tai;
  await tai();
}

/* ---------- bảng việc ---------- */
async function tr_bang(el, [bid]) {
  S.bang = await api("ds_bang");
  const b = S.bang.find(x => x.id === (bid || localStorage.getItem("qlcv_bang"))) || S.bang[0];
  localStorage.setItem("qlcv_bang", b.id);
  let loc = localStorage.getItem("qlcv_loc") || "tat_ca", che_do = localStorage.getItem("qlcv_cd") || "kanban";
  let cua_toi = localStorage.getItem("qlcv_cua_toi") === "1";
  el.innerHTML = `<div class="hang" style="margin-bottom:10px"><select id="b-chon">${S.bang.map(x => `<option value="${x.id}" ${x.id === b.id ? "selected" : ""}>${esc(x.ten)} (${x.so_viec ?? ""})</option>`).join("")}</select>
    <div class="chips" id="b-cd">${[["kanban", "Kanban"], ["ds", "Danh sách"]].map(([k, t]) => `<span class="chip ${k === che_do ? "dang" : ""}" data-cd="${k}">${t}</span>`).join("")}
      <a class="chip" href="#quy_trinh">Quy trình</a><a class="chip" href="#muc_tieu">OKRs</a><a class="chip" href="#han_nop">Giao việc hàng loạt</a></div>
    <label class="hang" style="flex-direction:row;font-size:13px;color:var(--chu)"><input type="checkbox" id="b-toi" ${cua_toi ? "checked" : ""}> Việc của tôi</label>
    <input id="b-tim" placeholder="Tìm trong bảng" class="gian" style="max-width:260px">
    <button class="nut chinh" id="b-them">＋ Việc mới</button><button class="nut" id="b-sua-bang">Sửa bảng / cột</button><button class="nut" id="b-bang-moi">＋ Bảng</button>${S.toi.vai_tro === "quan_tri" ? '<button class="nut" id="b-trello">⇪ Nhập từ Trello</button>' : ""}</div>
    <div class="chips" id="b-loc" style="margin-bottom:10px"></div><div id="b-than"></div>`;
  const phu_nen = () => { el.classList.toggle("trang-bang", che_do === "kanban"); el.style.cssText = che_do === "kanban" ? nen_bang(b) : ""; };
  phu_nen();
  const tai = async () => {
    const q = {bang_id: b.id, tu_khoa: $("#b-tim").value || undefined, nguoi_lam: cua_toi ? S.toi.id : undefined};
    const [ds, dem] = await Promise.all([api("ds_viec", {...q, loc}), api("dem_han", {bang_id: b.id, nguoi_lam: q.nguoi_lam})]);
    $("#b-loc").innerHTML = LOC.map(([k, t]) => `<span class="chip ${k === loc ? "dang" : ""}" data-loc="${k}">${t} <b>${dem[k] ?? 0}</b></span>`).join("");
    $$("#b-loc .chip").forEach(c => c.onclick = () => { loc = c.dataset.loc; localStorage.setItem("qlcv_loc", loc); tai(); });
    if (che_do === "kanban") ve_kanban(b, ds, tai); else ve_ds(b, ds);
  };
  $("#b-chon").onchange = e => { location.hash = "bang/" + e.target.value; };
  $$("#b-cd [data-cd]").forEach(c => c.onclick = () => { che_do = c.dataset.cd; localStorage.setItem("qlcv_cd", che_do); phu_nen();
    $$("#b-cd [data-cd]").forEach(x => x.classList.toggle("dang", x === c)); tai(); });
  $("#b-toi").onchange = e => { cua_toi = e.target.checked; localStorage.setItem("qlcv_cua_toi", cua_toi ? "1" : ""); tai(); };
  let hen; $("#b-tim").oninput = () => { clearTimeout(hen); hen = setTimeout(tai, 300); };
  $("#b-them").onclick = () => sua_viec_moi({bang_id: b.id}, tai);
  $("#b-sua-bang").onclick = () => sua_bang(b);
  $("#b-bang-moi").onclick = () => sua_bang(null);
  const bt = $("#b-trello"); if (bt) bt.onclick = () => nhap_trello(b);
  S.tai_lai = tai;
  await tai();
}
const MAU_NHAN = ["#61bd4f", "#f2d600", "#ff9f1a", "#eb5a46", "#c377e0", "#0079bf", "#00c2e0", "#51e898", "#ff78cb", "#344563"];
const CHU_NHAN_TOI = new Set(["#f2d600", "#51e898"]);
const mau_nhan = n => { let h = 0; for (const c of String(n)) h = (h * 31 + c.charCodeAt(0)) >>> 0; return MAU_NHAN[h % MAU_NHAN.length]; };
const NEN_MAC_DINH = "#0079bf";
function the_viec(v) {
  const ck = v.checklist || [], toi = S.toi.id;
  const bia = v.anh_bia ? (v.tep || []).find(t => t.id === v.anh_bia) : null;
  return `<div class="the-viec ${v.tinh_han}" draggable="true" data-id="${v.id}">${bia ? `<img class="bia" src="${link_tep(bia, 1)}" alt="">` : ""}
    ${(v.nhan || []).length ? `<div class="nhan-the">${v.nhan.map(n => { const m = mau_nhan(n); return `<span style="background:${m};color:${CHU_NHAN_TOI.has(m) ? "#172b4d" : "#fff"}">${esc(n)}</span>`; }).join("")}</div>` : ""}
    <div class="td">${v.uu_tien === "gap" ? "🔥 " : v.uu_tien === "cao" ? "⬆️ " : ""}${esc(v.tieu_de)}</div>
    <div class="ma">${v.ma}${v.cong_ty || v.mst ? " · " + esc(v.cong_ty || v.mst) : ""}</div>
    <div class="chan">${(v.theo_doi || []).includes(toi) ? '<span title="Bạn đang theo dõi">👁</span>' : ""}${nhan_han(v)}
      ${ck.length ? `<span>☑ ${ck.filter(c => c.xong).length}/${ck.length}</span>` : ""}${v.so_binh_luan ? `<span>💬 ${v.so_binh_luan}</span>` : ""}
      ${(v.tep || []).length ? `<span>📎 ${v.tep.length}</span>` : ""}${v.so_binh_chon ? `<span>👍 ${v.so_binh_chon}</span>` : ""}
      <span class="gian"></span><span class="chong-anh">${(v.nguoi_lam || []).map(id => anh(id, null, 1)).join("")}</span></div>
    ${ck.length ? `<div class="thanh-tien"><i style="width:${v.tien_do || 0}%"></i></div>` : ""}</div>`;
}
function nen_bang(b) {
  const n = b.nen || "";
  return !n ? `background:${NEN_MAC_DINH}` : n.startsWith("#") || n.includes("gradient") ? `background:${n}` : `background:url('/tep/${n}?xem=1&tk=${encodeURIComponent(TOKEN())}') center/cover`;
}
function ve_kanban(b, ds, tai) {
  const th = $("#b-than");
  th.innerHTML = `<div class="kanban" style="${nen_bang(b)}">${b.cot.map(c => { const vs = ds.filter(v => v.cot === c.id);
    return `<div class="cot-k" data-cot="${c.id}"><header><span class="cham" style="background:${c.mau || "#64748b"}"></span><span class="gian">${esc(c.ten)}</span><span class="so">${vs.length}</span></header>
      <div class="ds">${vs.map(the_viec).join("")}</div>
      <div class="them-nhanh an" data-cot="${c.id}"><textarea placeholder="Nhập tiêu đề cho thẻ này…" rows="2"></textarea>
        <div class="hang"><button class="nut chinh nho" data-luu>Thêm thẻ</button><button class="nut nho" data-huy>✕</button><span class="gian"></span>
        <a href="#" data-chi-tiet class="nho">Chi tiết…</a></div></div>
      <button class="them" data-cot="${c.id}">＋ Thêm thẻ</button></div>`; }).join("")}
    <div class="cot-k cot-moi"><button class="them" id="them-ds">＋ Thêm danh sách khác</button></div></div>`;
  $$(".the-viec", th).forEach(t => {
    t.onclick = () => mo_viec(t.dataset.id);
    t.ondragstart = e => { e.dataTransfer.setData("text/plain", t.dataset.id); t.classList.add("dang-keo"); };
    t.ondragend = () => t.classList.remove("dang-keo");
  });
  $$(".cot-k[data-cot]", th).forEach(c => {
    c.ondragover = e => { e.preventDefault(); c.classList.add("keo-vao"); };
    c.ondragleave = () => c.classList.remove("keo-vao");
    c.ondrop = async e => { e.preventDefault(); c.classList.remove("keo-vao");
      const id = e.dataTransfer.getData("text/plain"); await lam(() => api("sua_viec", {vid: id, cot: c.dataset.cot})); tai(); };
  });
  $$(".them[data-cot]", th).forEach(x => x.onclick = () => {
    const o = x.previousElementSibling, ta = $("textarea", o); x.classList.add("an"); o.classList.remove("an"); ta.focus();
    const dong = () => { o.classList.add("an"); x.classList.remove("an"); ta.value = ""; };
    const luu = async () => { const td = ta.value.trim(); if (!td) return dong();
      await lam(() => api("tao_viec", {tieu_de: td, bang_id: b.id, cot: x.dataset.cot})); ta.value = ""; tai(); };
    $("[data-luu]", o).onclick = luu; $("[data-huy]", o).onclick = dong;
    $("[data-chi-tiet]", o).onclick = e => { e.preventDefault(); dong(); sua_viec_moi({bang_id: b.id, cot: x.dataset.cot}, tai); };
    ta.onkeydown = e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); luu(); } if (e.key === "Escape") dong(); };
  });
  $("#them-ds").onclick = async () => { const ten = await hoi("Tên danh sách mới", ""); if (!ten) return;
    const nb = await lam(() => api("them_cot", {bang_id: b.id, ten}), "Đã thêm danh sách"); b.cot = nb.cot; tai(); };
}
function ve_ds(b, ds) {
  const ten_cot = id => (b.cot.find(c => c.id === id) || {}).ten || id;
  $("#b-than").innerHTML = ds.length ? `<div class="the" style="padding:0;overflow:auto"><table class="bang-ds"><thead><tr><th>Mã</th><th>Việc</th><th class="an-dt">Công ty</th><th class="an-dt">Người làm</th>
    <th>Trạng thái</th><th>Hạn</th><th class="an-dt">Tiến độ</th></tr></thead><tbody>${ds.map(v => `<tr data-viec="${v.id}" style="cursor:pointer"><td class="mo nho">${v.ma}</td>
    <td>${esc(v.tieu_de)}</td><td class="an-dt">${esc(v.cong_ty || v.mst || "")}</td><td class="an-dt">${esc((v.ten_nguoi_lam || []).join(", "))}</td><td>${esc(ten_cot(v.cot))}</td>
    <td>${nhan_han(v)}</td><td class="an-dt">${v.tien_do || 0}%</td></tr>`).join("")}</tbody></table></div>` : '<div class="trong">Không có việc</div>';
  gan_mo_viec($("#b-than"));
}
function sua_bang(b) {
  const cot = b ? b.cot : [{id: "chua_lam", ten: "Cần làm"}, {id: "dang_lam", ten: "Đang làm"}, {id: "xong", ten: "Đã xong"}];
  const NEN = ["", "#0079bf", "#d29034", "#519839", "#b04632", "#89609e", "#cd5a91", "#4bbf6b", "#00aecc", "#838c91"];
  modal(`<h3>${b ? "Sửa bảng" : "Bảng mới"}</h3><div class="cot"><label>Tên bảng<input name="ten" value="${esc(b ? b.ten : "")}"></label>
    <label>Mô tả<input name="mo_ta" value="${esc(b ? b.mo_ta || "" : "")}"></label>
    <label>Các danh sách (mỗi dòng: mã | tên | màu) – danh sách "xong" là cột hoàn thành<textarea name="cot" rows="7">${cot.map(c => `${c.id} | ${c.ten} | ${c.mau || ""}`).join("\n")}</textarea></label>
    ${b ? `<div><div class="mo nho">Nền bảng</div><div class="hang">${NEN.map(n => `<span data-nen="${esc(n)}" title="${n ? "" : "không nền"}" style="width:34px;height:24px;border-radius:6px;cursor:pointer;border:2px solid ${(b.nen || "") === n ? "#111" : "#ddd"};background:${n || "#f4f6f9"}"></span>`).join("")}
      <label class="nut nho">🖼 Ảnh nền…<input type="file" accept="image/*" id="nen-anh" hidden></label></div></div>` : ""}
    <div class="hang"><button class="nut chinh" id="luu">Lưu</button></div></div>`, m => {
    $$("[data-nen]", m).forEach(x => x.onclick = async () => { await lam(() => api("dat_nen_bang", {bang_id: b.id, nen: x.dataset.nen}), "Đã đổi nền"); dong_modal(); dieu_huong(); });
    const na = $("#nen-anh", m); if (na) na.onchange = async () => { const t = await lam(() => tai_len(na.files[0])); await api("dat_nen_bang", {bang_id: b.id, nen: t.id}); bao("Đã đặt ảnh nền"); dong_modal(); dieu_huong(); };
    $("#luu", m).onclick = async () => {
      const cs = $("[name=cot]", m).value.split("\n").map(x => x.split("|").map(s => s.trim())).filter(x => x[0]).map(([id, ten, mau]) => ({id, ten: ten || id, mau: mau || ""}));
      const r = await lam(() => api("luu_bang", {id: b ? b.id : undefined, ten: $("[name=ten]", m).value, mo_ta: $("[name=mo_ta]", m).value, cot: cs}), "Đã lưu bảng");
      dong_modal(); location.hash = "bang/" + r.id; dieu_huong();
    };
  });
}
function nhap_trello(b) {
  modal(`<h3>Nhập bảng từ Trello</h3><p class="mo">Trên Trello: mở bảng → Menu (…) → <b>In, xuất và chia sẻ</b> → <b>Xuất dưới dạng JSON</b> → lưu file. Chọn file đó ở đây.</p>
    <div class="cot"><input type="file" accept=".json,application/json" id="tl-tep">
    <label>Nhập vào<select id="tl-bang"><option value="">Bảng mới (giữ nguyên các danh sách của Trello)</option>${S.bang.map(x => `<option value="${x.id}" ${b && x.id === b.id ? "" : ""}>${esc(x.ten)}</option>`).join("")}</select></label>
    ${o_chon("tl_dong", "Nhập cả thẻ đã lưu trữ", false)}
    <div class="hang"><button class="nut" id="tl-thu">Xem trước</button><button class="nut chinh" id="tl-nhap">Nhập</button></div><div id="tl-kq"></div></div>`, m => {
    let du = null;
    $("#tl-tep", m).onchange = async e => { du = await e.target.files[0].text(); $("#tl-kq", m).textContent = ""; };
    const chay = async thu => {
      if (!du) return bao("Chọn file JSON trước", 1);
      const r = await lam(() => api("nhap_trello", {du_lieu: du, bang_id: $("#tl-bang", m).value || null, chay_thu: thu, ca_the_dong: $("[name=tl_dong]", m).checked}));
      $("#tl-kq", m).innerHTML = `<p><b>${esc(r.bang)}</b>: ${r.so_danh_sach} danh sách, ${r.so_the} thẻ – ${thu ? "sẽ nhập" : "đã nhập"} <b>${thu ? r.se_nhap : r.da_nhap}</b>
        ${r.bo_qua_da_nhap ? `(bỏ qua ${r.bo_qua_da_nhap} thẻ đã nhập trước)` : ""}, ${r.so_binh_luan} bình luận.<br>Thành viên: ${r.thanh_vien.map(esc).join(", ") || "—"}</p>`;
      if (!thu) { bao("Đã nhập từ Trello"); setTimeout(() => { dong_modal(); location.hash = "bang/" + r.bang_id; dieu_huong(); }, 1200); }
    };
    $("#tl-thu", m).onclick = () => chay(true); $("#tl-nhap", m).onclick = () => chay(false);
  });
}
async function sua_viec_moi(mac_dinh, sau) {
  const [qt, ct] = await Promise.all([api("ds_quy_trinh"), api("ds_cong_ty")]);
  modal(`<h3>Việc mới</h3><div class="cot"><label>Tiêu đề<input name="tieu_de" required></label>
    <div class="luoi luoi2">${o_cong_ty(mac_dinh.mst, mac_dinh.cong_ty)}
    <label>Hạn<input type="date" name="han"></label><label>Người làm${chon_nd("nguoi_lam", mac_dinh.nguoi_lam || [S.toi.id])}</label>
    <div class="cot"><label>Ưu tiên<select name="uu_tien">${Object.entries(UU).map(([k, t]) => `<option value="${k}" ${k === "vua" ? "selected" : ""}>${t}</option>`).join("")}</select></label>
    <label>Lặp lại<select name="lap_lai"><option value="">Không</option><option value="ngay">Hằng ngày</option><option value="tuan">Hằng tuần</option><option value="thang">Hằng tháng</option>
    <option value="quy">Hằng quý</option><option value="nam">Hằng năm</option></select></label>
    <label>Quy trình mẫu (checklist)<select name="quy_trinh_id"><option value="">—</option>${qt.map(q => `<option value="${q.id}">${esc(q.ten)}</option>`).join("")}</select></label></div></div>
    <label>Nhãn (cách nhau dấu phẩy)<input name="nhan" placeholder="${(S.tt.nhan || []).slice(0, 5).join(", ")}"></label>
    <label>Mô tả<textarea name="mo_ta" rows="3"></textarea></label><button class="nut chinh" id="luu">Tạo việc</button></div>
    <datalist id="dl-ct">${ct.map(c => `<option value="${c.mst}">${esc(c.ten || "")}</option>`).join("")}</datalist>`, m => {
    gan_cong_ty(m, ct);
    $("[name=tieu_de]", m).focus();
    $("#luu", m).onclick = async () => {
      const v = n => $(`[name=${n}]`, m);
      const d = {bang_id: mac_dinh.bang_id || "chung", cot: mac_dinh.cot, tieu_de: v("tieu_de").value, mst: v("mst").value.trim(), cong_ty: v("cong_ty").value.trim(),
        han: v("han").value, nguoi_lam: gia_tri_chon(v("nguoi_lam")), uu_tien: v("uu_tien").value, lap_lai: v("lap_lai").value,
        quy_trinh_id: v("quy_trinh_id").value || undefined, mo_ta: v("mo_ta").value, nhan: tach_nhan(v("nhan").value)};
      await lam(() => api("tao_viec", d), "Đã tạo việc"); dong_modal(); sau && sau();
    };
  });
}
/* ---------------- chụp ảnh: khung chat, cửa sổ phần mềm, toàn màn hình ---------------- */
// vẽ một phần trang thành ảnh PNG (không cần thư viện ngoài: chép kiểu dáng từng phần tử vào SVG foreignObject)
async function chup_dom(el) {
  const r = el.getBoundingClientRect(), w = Math.ceil(r.width), h = Math.ceil(r.height);
  const ban = el.cloneNode(true), goc = [el, ...el.querySelectorAll("*")], sao = [ban, ...ban.querySelectorAll("*")];
  goc.forEach((s, i) => {
    const d = sao[i], cs = getComputedStyle(s); let t = "";
    for (const p of cs) t += `${p}:${cs.getPropertyValue(p)};`;
    d.setAttribute("style", t); d.removeAttribute("id");
    if (s.tagName === "IMG") { try { const c = document.createElement("canvas"); c.width = s.naturalWidth || 1; c.height = s.naturalHeight || 1;
      c.getContext("2d").drawImage(s, 0, 0); d.setAttribute("src", c.toDataURL()); } catch (e) { d.removeAttribute("src"); } }
    if (/^(INPUT|TEXTAREA)$/.test(s.tagName)) { d.setAttribute("value", s.value); if (s.tagName === "TEXTAREA") d.textContent = s.value; }
    if (/^(SCRIPT|IFRAME|VIDEO|CANVAS)$/.test(s.tagName)) d.replaceWith(document.createElement("span"));
    if (s.scrollTop > 0 && s.firstElementChild) {   // khung đang cuộn (vd danh sách tin): giữ đúng đoạn đang thấy
      const c0 = sao[goc.indexOf(s.firstElementChild)]; if (c0) c0.style.marginTop = `${parseFloat(getComputedStyle(s.firstElementChild).marginTop) - s.scrollTop}px`;
    }
  });
  ban.style.margin = "0"; ban.style.position = "static"; ban.style.width = w + "px"; ban.style.height = h + "px"; ban.style.overflow = "hidden";
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}"><foreignObject x="0" y="0" width="100%" height="100%">${new XMLSerializer().serializeToString(ban)}</foreignObject></svg>`;
  const anh = new Image(); anh.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg); await anh.decode();
  const k = Math.min(2, devicePixelRatio || 1), c = document.createElement("canvas"); c.width = w * k; c.height = h * k;
  const g = c.getContext("2d"); g.fillStyle = getComputedStyle(document.body).backgroundColor || "#fff"; g.fillRect(0, 0, c.width, c.height);
  g.scale(k, k); g.drawImage(anh, 0, 0);
  return new Promise((ok, loi) => c.toBlob(b => b ? ok(b) : loi(new Error("không tạo được ảnh")), "image/png"));
}
async function chup_man_trinh_duyet() {   // trình duyệt trên máy tính: người dùng chọn màn hình / cửa sổ muốn chụp
  const st = await navigator.mediaDevices.getDisplayMedia({video: true, audio: false});
  try { const v = document.createElement("video"); v.srcObject = st; v.muted = true; await v.play(); await new Promise(r => setTimeout(r, 300));
    const c = document.createElement("canvas"); c.width = v.videoWidth; c.height = v.videoHeight; c.getContext("2d").drawImage(v, 0, 0);
    return await new Promise(ok => c.toBlob(ok, "image/png")); } finally { st.getTracks().forEach(t => t.stop()); }
}
// kieu: chat | app | man; dich: {nhom_id, ten_nhom, sau} – không có nhom_id thì cho chọn nhóm để gửi
async function chup_anh(kieu, dich = {}) {
  const gio = new Date(), ten = `${{chat: "Chup_khung_chat", app: "Chup_phan_mem", man: "Chup_man_hinh"}[kieu]}_${iso(gio).replace(/-/g, "")}_${String(gio.getHours()).padStart(2, "0")}${String(gio.getMinutes()).padStart(2, "0")}${String(gio.getSeconds()).padStart(2, "0")}.png`;
  dong_modal(); $("#hop-tb").classList.add("an"); await new Promise(r => requestAnimationFrame(() => setTimeout(r, 120)));
  let blob = null, tep_san = null;
  try {
    if (kieu === "chat") blob = await chup_dom($(".khung-tin") || $("#trang"));
    else if (kieu === "app") blob = await chup_dom($("#khung"));
    else if (S.toi.dia_phuong && !ON()) tep_san = await api("chup_man_hinh");       // máy cài phần mềm: chụp thẳng mọi màn hình
    else if (navigator.mediaDevices && navigator.mediaDevices.getDisplayMedia) blob = await chup_man_trinh_duyet();
    else return bao("Thiết bị này không cho trang web chụp màn hình – dùng nút chụp màn hình của máy (điện thoại: nút nguồn + giảm âm lượng) rồi Gửi file", 1);
  } catch (e) { return bao("Không chụp được: " + e.message, 1); }
  const xem = tep_san ? link_tep(tep_san, 1) : URL.createObjectURL(blob);
  const ds = dich.nhom_id ? [] : await api("ds_nhom").catch(() => []);
  modal(`<h3>📸 ${esc(ten)}</h3><img class="anh-chup" src="${xem}" alt="Ảnh vừa chụp">
    <label>Lời nhắn kèm ảnh<input id="ch-nd" placeholder="(không bắt buộc)"></label>
    ${dich.nhom_id ? `<p class="mo nho">Gửi vào: <b>${esc(dich.ten_nhom || "")}</b></p>` : `<label>Gửi vào<select id="ch-nhom">${ds.map(g => `<option value="${esc(g.id)}">${esc(g.ten)}</option>`).join("")}</select></label>`}
    <div class="hang" style="margin-top:10px"><button class="nut chinh" id="ch-gui">Gửi vào chat</button>${blob && !ON() ? `<a class="nut" id="ch-luu" href="${xem}" download="${esc(ten)}">⬇ Lưu ảnh</a>` : ""}
    <span class="gian"></span><button class="nut" id="ch-lai">Chụp lại</button></div>`, m => {
    $("#ch-lai", m).onclick = () => chup_anh(kieu, dich);
    $("#ch-gui", m).onclick = async () => {
      const nid = dich.nhom_id || $("#ch-nhom", m).value; if (!nid) return bao("Chọn nhóm chat", 1);
      const t = tep_san || await lam(() => tai_len(new File([blob], ten, {type: "image/png"})));
      await lam(() => api("gui", {nhom_id: nid, noi_dung: $("#ch-nd", m).value.trim(), tep: [t.id]}), "Đã gửi ảnh vào chat");
      dong_modal(); if (dich.sau) dich.sau(); else location.hash = "chat/" + nid;
    };
  });
}
// tệp trong chat: máy chủ chỉ giữ 48 giờ để tải về; tải về thì lưu thẳng trên máy và chỉ mở từ bản đã tải
function ve_tep_chat(f, nhom_id) {
  const icon = /\.zip$/i.test(f.ten) ? "📁" : /\.(png|jpe?g|gif|webp|bmp)$/i.test(f.ten) ? "🖼" : "📎";
  const kb = `${((f.kich_thuoc || 0) / 1024).toFixed(0)} KB`;
  const con = f.con_giay > 0 ? (f.con_giay >= 3600 ? `còn ${Math.floor(f.con_giay / 3600)} giờ` : `còn ${Math.max(1, Math.floor(f.con_giay / 60))} phút`) : "";
  if (f.da_tai) return `<div class="tep-dk tep-chat da-tai">${icon} ${esc(f.ten)} <span class="mo">${kb}</span>
    ${f.tren_may ? `<button class="nut nho" data-mo-tep="${esc(f.id)}">📂 Mở</button><button class="nut nho" data-mo-tm="${esc(f.id)}" title="Mở thư mục chứa tệp">Thư mục</button>`
      : `<span class="mo nho">✓ đã tải về máy (thư mục Tải xuống)</span>`}</div>`;
  if (f.het) return `<div class="tep-dk tep-chat het">${icon} ${esc(f.ten)} <span class="mo nho">⌛ đã hết hạn tải (quá 48 giờ)</span></div>`;
  return `<div class="tep-dk tep-chat">${icon} ${esc(f.ten)} <span class="mo">${kb}</span>
    <button class="nut nho chinh" data-tai-tep="${esc(f.id)}" data-nhom="${esc(nhom_id || "")}" data-ten="${esc(f.ten)}" data-url="${esc(f.url || "")}">⬇ Tải về máy</button>
    <span class="mo nho">${con}</span></div>`;
}
function gan_tep_chat(k, xong) {
  $$("[data-tai-tep]", k).forEach(b => b.onclick = async () => {
    const id = b.dataset.taiTep;
    if (S.toi.dia_phuong && !ON()) {   // chính máy cài phần mềm: lưu thẳng vào Tài liệu\QuanLyCongViec\Tep_chat\<nhóm>, rồi mở
      const r = await lam(() => api("tai_ve_may", {tep_id: id, nhom_id: b.dataset.nhom}), "Đã lưu về máy");
      if (r) { await api("mo_tep_may", {tep_id: id}).catch(() => {}); xong(); }
      return;
    }
    if (ON() && ON().tai_ve) {   // bản online cài thành ứng dụng: lưu thẳng vào máy rồi mở
      const t = {id, ten: b.dataset.ten, url: b.dataset.url || ""};
      const p = t.url ? await ON().tai_ve(id, b.dataset.ten, link_tep(t)).catch(e => (bao("Không lưu được: " + e.message, 1), null)) : false;
      if (p) { bao("Đã lưu về máy: " + p); await api("danh_dau_da_tai", {tep_id: id}).catch(() => {}); return xong(); }
    }
    const a = document.createElement("a"); a.href = link_tep({id, ten: b.dataset.ten, url: b.dataset.url || ""}); if (!ON()) a.download = b.dataset.ten; a.target = "_blank"; a.rel = "noopener";
    document.body.append(a); a.click(); a.remove();
    await api("danh_dau_da_tai", {tep_id: id}).catch(() => {}); xong();
  });
  $$("[data-mo-tep]", k).forEach(b => b.onclick = () => lam(() => api("mo_tep_may", {tep_id: b.dataset.moTep})));
  $$("[data-mo-tm]", k).forEach(b => b.onclick = () => lam(() => api("mo_tep_may", {tep_id: b.dataset.moTm, thu_muc: true})));
}
// hai ô riêng: Tên công ty + Mã số thuế; chọn / gõ ô này thì tự điền ô kia theo danh sách công ty
function o_cong_ty(mst, ten) {
  return `<label>Tên công ty<input name="cong_ty" list="dl-ten-ct" value="${esc(ten || "")}" placeholder="Tên công ty"></label>
    <label>Mã số thuế (MST)<input name="mst" list="dl-mst-ct" value="${esc(mst || "")}" placeholder="MST" inputmode="numeric"></label>
    <datalist id="dl-ten-ct"></datalist><datalist id="dl-mst-ct"></datalist>`;
}
function gan_cong_ty(m, ds) {
  const t = $("[name=cong_ty]", m), so = $("[name=mst]", m); if (!t || !so) return;
  const ve = d => { $("#dl-ten-ct", m).innerHTML = d.map(c => `<option value="${esc(c.ten || "")}">${esc(c.mst)}</option>`).join("");
    $("#dl-mst-ct", m).innerHTML = d.map(c => `<option value="${esc(c.mst)}">${esc(c.ten || "")}</option>`).join(""); };
  const gan = d => { ve(d);
    so.addEventListener("input", () => { const c = d.find(c => c.mst === so.value.trim()); if (c && c.ten) t.value = c.ten; });
    t.addEventListener("input", () => { const c = d.find(c => (c.ten || "").toLowerCase() === t.value.trim().toLowerCase()); if (c) so.value = c.mst; }); };
  if (ds) gan(ds); else api("ds_cong_ty").then(gan).catch(() => {});
}
// chia sẻ một thẻ việc vào nhóm chat / chat riêng
async function chia_se_the(v) {
  const ds = await api("ds_nhom");
  modal(`<h3>💬 Chia sẻ thẻ ${esc(v.ma)} vào chat</h3><p class="mo nho">${esc(v.tieu_de)}</p>
    <label>Lời nhắn (không bắt buộc)<input id="cs-nd" placeholder="Nhờ mọi người xem / nhận việc này…"></label>
    <div class="cot" style="margin-top:8px">${ds.map(g => `<button class="nut" data-g="${g.id}" style="text-align:left;display:flex;gap:8px;align-items:center">${anh(g.id, g.ten)} ${esc(g.ten)}
      <span class="mo nho">${g.loai === "rieng" ? "chat riêng" : "nhóm"}</span></button>`).join("") || '<div class="trong">Chưa có cuộc trò chuyện</div>'}</div>`, m => {
    $$("[data-g]", m).forEach(b => b.onclick = async () => {
      await lam(() => api("gui", {nhom_id: b.dataset.g, noi_dung: $("#cs-nd", m).value.trim(), chia_se_viec: v.id}), "Đã chia sẻ thẻ vào chat");
      dong_modal(); location.hash = "chat/" + b.dataset.g; });
  });
}
// ngày lặp lại tiếp theo của thẻ (từ hạn hiện tại)
function lap_tiep(han, lap) {
  if (!han || !lap) return "";
  const d = new Date(han.replace(" ", "T").slice(0, 16) + (han.length > 10 ? "" : "T17:00")); if (isNaN(d)) return "";
  const them = {ngay: () => d.setDate(d.getDate() + 1), tuan: () => d.setDate(d.getDate() + 7), thang: () => d.setMonth(d.getMonth() + 1),
    quy: () => d.setMonth(d.getMonth() + 3), nam: () => d.setFullYear(d.getFullYear() + 1)}[lap]; if (!them) return ""; them();
  const h = n => String(n).padStart(2, "0");
  return `${h(d.getHours())}:${h(d.getMinutes())} ${d.getDate()} thg ${d.getMonth() + 1}, ${d.getFullYear()}`;
}
const TEN_PM_TD = {ai: "🤖 AI tự làm", "ketnoi-ketoan": "Kết nối Kế toán", "bang-luong": "Bảng lương", "phan-tich-rui-ro": "Phân tích rủi ro", "xoa-thong-tin": "Xóa thông tin", "quan-gia": "Quản gia"};
const TT_TD = {ai_dang_lam: "🤖 AI đang làm", cho: "chờ đến hẹn", cho_duyet: "⚠ chờ người duyệt", dang_chay: "⏳ đang chạy", xong: "✅ đã chạy", loi: "❌ lỗi"};
function o_tu_dong(v) {
  const t = v.tu_dong || {};
  if (!t.phan_mem) return `<div class="mo nho">Đến hẹn, giao thẻ cho AI (Claude / ChatGPT / Antigravity) tự đọc và tự chọn phần mềm, MCP để làm – hoặc ra lệnh thẳng cho Kết nối Kế toán / Bảng lương / Phân tích rủi ro….
    Công cụ xem – kiểm tra – phân tích tự chạy; công cụ ghi – gửi (MISA, hóa đơn, phiếu lương, tờ khai) chờ bạn duyệt.</div>
    <button class="nut nho" id="td-dat">＋ Đặt lệnh tự động</button><div id="td-form" class="an"></div>`;
  return `<div class="hang"><span class="nhan xanh">${esc(TEN_PM_TD[t.phan_mem] || t.phan_mem)} → ${esc(t.cong_cu)}</span><span class="nhan">${t.muc === "can_duyet" ? "cần duyệt" : "tự chạy"}</span>
    <span class="nhan">${TT_TD[t.trang_thai] || t.trang_thai || ""}</span></div>
    <div class="mo nho">Chạy lúc: ${esc(t.gio || "theo hạn của thẻ" + (v.han ? (v.han.length > 10 ? "" : " (08:00)") : " – thẻ chưa có hạn"))}
      · tham số ${esc(JSON.stringify(t.tham_so || {}))}${t.ly_do ? " · " + esc(t.ly_do) : ""}${t.chay_luc ? " · lần chạy cuối " + ngay_vn(t.chay_luc) : ""}</div>
    ${t.ket_qua ? `<div class="bong-bl" style="max-height:120px;overflow:auto">${esc(t.ket_qua)}</div>` : ""}
    <div class="hang" style="margin-top:4px">${t.muc === "can_duyet" ? '<button class="nut nho chinh" id="td-duyet">✔ Duyệt chạy</button>' : '<button class="nut nho" id="td-chay">▶ Chạy ngay</button>'}
      <button class="nut nho" id="td-dat">✎ Sửa</button><button class="nut nho nguy" id="td-go">Gỡ lệnh</button></div><div id="td-form" class="an"></div>`;
}
function gan_tu_dong(v, m, lai) {
  const t = v.tu_dong || {}, f = $("#td-form", m);
  const nut = (id, fn) => { const b = $(id, m); if (b) b.onclick = fn; };
  nut("#td-go", async () => { await lam(() => api("dat_tu_dong", {vid: v.id, phan_mem: ""}), "Đã gỡ lệnh tự động"); lai(); });
  const da_gui = ON() ? "Đã gửi yêu cầu – máy cài phần mềm sẽ chạy trong ~1 phút, kết quả ghi vào thẻ" : null;
  nut("#td-chay", async () => { await lam(() => api("chay_tu_dong", {vid: v.id}), da_gui || "Đang chạy – kết quả sẽ ghi vào thẻ"); setTimeout(lai, 1500); });
  nut("#td-duyet", async () => { if (!await hoi(`Duyệt chạy ${t.phan_mem} → ${t.cong_cu}?\nLệnh này có thể ghi / gửi dữ liệu thật.`)) return;
    await lam(() => api("chay_tu_dong", {vid: v.id, duyet: true}), da_gui || "Đã duyệt – đang chạy"); setTimeout(lai, 1500); });
  nut("#td-dat", async () => {
    const ds = await lam(() => api("cong_cu_tu_dong"));
    if (!ds.length) { bao("Chưa có phần mềm nào khai vào bộ não chung (cài và mở các phần mềm kia một lần)", 1); return; }
    f.classList.remove("an");
    f.innerHTML = `<div class="luoi luoi2" style="margin-top:6px"><label>Phần mềm<select id="td-pm">${ds.map(p => `<option value="${p.ten}" ${p.ten === t.phan_mem ? "selected" : ""}>${esc(p.ten_hien)}</option>`).join("")}</select></label>
      <label>Công cụ<select id="td-cc"></select></label>
      <label>Chạy lúc (bỏ trống = theo hạn thẻ)<input type="datetime-local" id="td-gio" value="${(t.gio || "").replace(" ", "T")}"></label>
      <label>Tham số (JSON)<textarea id="td-ts" rows="2">${esc(JSON.stringify(t.tham_so || {}))}</textarea></label></div>
      <div class="mo nho" id="td-mt"></div><button class="nut nho chinh" id="td-luu">Lưu lệnh</button>`;
    const ve = () => { const p = ds.find(x => x.ten === $("#td-pm", f).value);
      $("#td-cc", f).innerHTML = p.cong_cu.map(c => `<option value="${c.ten}" ${c.ten === t.cong_cu ? "selected" : ""}>${esc(c.ten_hien || c.ten)} ${p.ten === "ai" ? (c.co_cai ? "· đã cài" : c.co_cai === false ? "· chưa cài" : "") : c.muc === "tu_chay" ? "· tự chạy" : "· cần duyệt"}</option>`).join("");
      $("#td-cc", f).closest("label").firstChild.textContent = p.ten === "ai" ? "AI làm việc" : "Công cụ";
      $("#td-ts", f).placeholder = p.ten === "ai" ? '{"yeu_cau": "dặn thêm AI (không bắt buộc)"}' : "";
      mt(); };
    const mt = () => { const p = ds.find(x => x.ten === $("#td-pm", f).value), c = p.cong_cu.find(x => x.ten === $("#td-cc", f).value); $("#td-mt", f).textContent = c ? c.mo_ta : ""; };
    $("#td-pm", f).onchange = ve; $("#td-cc", f).onchange = mt; ve();
    $("#td-luu", f).onclick = async () => { let ts; try { ts = JSON.parse($("#td-ts", f).value || "{}"); } catch { bao("Tham số không phải JSON hợp lệ", 1); return; }
      await lam(() => api("dat_tu_dong", {vid: v.id, phan_mem: $("#td-pm", f).value, cong_cu: $("#td-cc", f).value, tham_so: ts,
        gio: $("#td-gio", f).value.replace("T", " ")}), "Đã đặt lệnh tự động"); lai(); };
  });
}
async function mo_viec(id) {
  const v = await api("viec", {vid: id});
  if (!S.bang.length) S.bang = await api("ds_bang");
  const bb = S.bang.find(x => x.id === v.bang_id) || S.bang[0], toi = S.toi.id;
  const td = (v.theo_doi || []).includes(toi), bc = (v.binh_chon || []).includes(toi);
  const chi_tiet = localStorage.getItem("qlcv_hien_ct") !== "0";
  const hd = (v.binh_luan || []).slice().reverse().filter(x => chi_tiet || x.loai !== "trang_thai");
  const han_dt = (v.han || "").replace(" ", "T").slice(0, 16), co_gio = (v.han || "").length > 10;
  modal(`<div class="the-mo"><div class="trai">
    <div class="hang"><select name="cot" class="chon-cot">${bb.cot.map(c => `<option value="${c.id}" ${c.id === v.cot ? "selected" : ""}>${esc(c.ten)}</option>`).join("")}</select>
      <span class="mo nho">${v.ma} · ${esc(bb.ten)}</span></div>
    <div class="hang" style="align-items:flex-start;margin:6px 0"><input type="checkbox" id="xong-nhanh" title="Đánh dấu xong" ${v.cot === "xong" ? "checked" : ""} style="width:20px;height:20px;margin-top:8px">
      <textarea name="tieu_de" rows="1" class="tieu-de-the">${esc(v.tieu_de)}</textarea></div>
    <div class="hang nut-the"><button class="nut nho" id="b-nhan">🏷 Nhãn</button><button class="nut nho" id="b-ck">☑ Việc cần làm</button>
      <label class="nut nho">📎 Đính kèm<input type="file" id="b-tep" multiple hidden></label><button class="nut nho" id="b-nhac">⏰ Đặt nhắc</button>
      <button class="nut nho ${td ? "chinh" : ""}" id="b-td">👁 ${td ? "Đang theo dõi" : "Theo dõi"}</button><button class="nut nho ${bc ? "chinh" : ""}" id="b-bc">👍 Bình chọn${v.so_binh_chon ? " " + v.so_binh_chon : ""}</button>
      <button class="nut nho" id="b-chia">💬 Chia sẻ vào chat</button><button class="nut nho" id="b-sc">⧉ Sao chép</button><button class="nut nho nguy" id="xoa">🗑 Xóa</button></div>
    <div class="luoi luoi2" style="margin-top:8px"><div><div class="mo nho">Thành viên${v.truong ? ` · 👑 ${esc(ten_nd(v.truong))}` : ""}${(v.pho || []).length ? ` · ⭐ ${(v.pho || []).map(x => esc(ten_nd(x))).join(", ")}` : ""}</div><div class="hang">${(v.nguoi_lam || []).map(x => `<span class="hang" style="gap:0">${anh(x)}${!v.chi_qt_them || la_qt(v, v.nguoi_giao)
        ? `<button class="nut-icon tv-bo" data-id="${esc(x)}" title="Bỏ ${esc(ten_nd(x))} khỏi thẻ">✕</button>` : ""}</span>`).join("")}
      ${!v.chi_qt_them || la_qt(v, v.nguoi_giao) ? '<button class="nut-icon" id="b-tv" title="Thêm người vào thẻ">＋</button>' : ""}<button class="nut nho" id="b-quyen" title="Trưởng nhóm, phó nhóm, quyền thêm thành viên, hạn chế bình luận">👑 Quyền</button></div><div id="tv-chon" class="an hang"><select id="tv-them">${S.nguoi.filter(n => !(v.nguoi_lam || []).includes(n.id))
      .map(n => `<option value="${esc(n.id)}">${esc(ten_nd(n.id) || n.ten)}${n.loai === "ai" ? " 🤖" : ""}</option>`).join("")}</select>
      <button class="nut nho chinh" id="tv-ok">Thêm</button></div></div>
      <div><div class="mo nho">Ngày hết hạn</div><div class="hang"><input type="datetime-local" name="han" value="${co_gio ? han_dt : han_dt ? han_dt + "T17:00" : ""}">${nhan_han(v)}</div></div>
      ${o_cong_ty(v.mst, v.cong_ty)}
      <label>Ưu tiên<select name="uu_tien">${Object.entries(UU).map(([k, t]) => `<option value="${k}" ${k === v.uu_tien ? "selected" : ""}>${t}</option>`).join("")}</select></label>
      <div class="an" id="nhan-o"><label>Nhãn (cách nhau dấu phẩy)<input name="nhan" value="${esc((v.nhan || []).join(", "))}"></label></div>
      <div><div class="mo nho">Cập nhật lần cuối</div><span class="nhan">${ngay_vn(v.sua_luc)}</span>${v.ten_nguoi_giao ? ` <span class="mo nho">giao bởi ${esc(v.ten_nguoi_giao)}</span>` : ""}</div></div>
    ${(v.nhan || []).length ? `<div style="margin-top:6px">${v.nhan.map(n => `<span class="nhan xanh">${esc(n)}</span>`).join("")}</div>` : ""}
    <h4 style="margin:12px 0 4px">☰ Mô tả</h4><textarea name="mo_ta" rows="3" placeholder="Thêm mô tả chi tiết hơn…" style="width:100%">${esc(v.mo_ta || "")}</textarea>
    <h4 style="margin:12px 0 4px">☑ Việc cần làm <span class="mo nho">${v.tien_do || 0}%</span></h4>${(v.checklist || []).length ? `<div class="thanh-tien" style="margin-bottom:4px"><i style="width:${v.tien_do || 0}%"></i></div>` : ""}
    <div id="ck">${(v.checklist || []).map((c, i) => `<div class="ck"><input type="checkbox" data-i="${i}" ${c.xong ? "checked" : ""}><span class="gian">${esc(c.ten)}</span><a href="#" data-xck="${i}" class="mo">✕</a></div>`).join("")}</div>
    <div class="hang"><input id="ck-moi" placeholder="Thêm một mục" class="gian"><button class="nut nho" id="ck-them">Thêm</button></div>
    ${(v.tep || []).length ? `<h4 style="margin:12px 0 4px">📎 Đính kèm</h4>${v.tep.map(t => `<div class="hang"><a class="tep-dk gian" href="${link_tep(t)}">📎 ${esc(t.ten)}</a>
      ${/\.(png|jpe?g|gif|webp)$/i.test(t.ten) ? `<a href="#" data-bia="${t.id}" class="nho">${v.anh_bia === t.id ? "bỏ ảnh bìa" : "làm ảnh bìa"}</a>` : ""}<a href="#" data-go="${t.id}" class="nho mo">gỡ</a></div>`).join("")}` : ""}
    <div class="luoi luoi2" style="margin-top:10px"><label>Lặp lại<select name="lap_lai">${[["", "Không lặp"], ["ngay", "Hằng ngày"], ["tuan", "Hằng tuần"], ["thang", "Hằng tháng"], ["quy", "Hằng quý"], ["nam", "Hằng năm"]]
      .map(([k, t]) => `<option value="${k}" ${k === (v.lap_lai || "") ? "selected" : ""}>${t}</option>`).join("")}</select></label>
      <div><div class="mo nho">Lần lặp lại tiếp theo</div><span class="nhan" id="lap-tiep">${lap_tiep(v.han, v.lap_lai) || "—"}</span></div></div>
    <h4 style="margin:12px 0 4px">🤖 Tự động khi đến hẹn</h4><div id="tu-dong">${o_tu_dong(v)}</div>
    <div class="hang" style="margin-top:12px"><button class="nut chinh" id="luu">Lưu</button></div>
  </div><div class="phai"><div class="hang"><b class="gian">💬 Nhận xét và hoạt động</b><button class="nut nho" id="b-ct">${chi_tiet ? "Ẩn chi tiết" : "Hiện chi tiết"}</button></div>
    <div class="cot" style="margin:8px 0"><textarea id="bl-nd" rows="2" placeholder="Viết bình luận / báo cáo… (@Tên để nhắc)"></textarea>
    <div class="hang"><select id="bl-loai"><option value="binh_luan">Bình luận</option><option value="bao_cao">Báo cáo tiến độ</option><option value="phan_hoi">Phản hồi</option></select>
    <label class="nut nho">📎<input type="file" id="bl-tep" multiple hidden></label><span class="gian"></span><button class="nut chinh nho" id="bl-gui">Gửi</button></div></div>
    <div id="bl">${hd.map(x => x.loai === "trang_thai" ? `<div class="hoat-dong">${anh(x.tu, x.ten_tu, 1)}<div><b>${esc(x.ten_tu || "Hệ thống")}</b> ${esc(x.noi_dung)}<div class="mo nho">${ngay_vn(x.luc)}</div></div></div>`
      : `<div class="binh-luan ${x.loai}"><div class="hang">${anh(x.tu, x.ten_tu, 1)}<b>${esc(x.ten_tu || "")}</b>${x.loai === "bao_cao" ? '<span class="nhan luc">báo cáo</span>' : x.loai === "phan_hoi" ? '<span class="nhan tim">phản hồi</span>' : ""}
        <small class="mo">${ngay_vn(x.luc)}</small></div><div class="bong-bl">${esc(x.noi_dung)}</div>${(x.tep || []).map(t => `<a class="tep-dk" href="${link_tep(t)}">📎 ${esc(t.ten)}</a>`).join("")}${ve_cx("bl", x.id, x.cam_xuc)}</div>`).join("") || '<div class="mo">Chưa có</div>'}</div>
  </div></div>`, m => {
    $(".modal-hop").classList.add("rong");
    const ck = v.checklist || [], g = n => $(`[name=${n}]`, m), lai = () => { mo_viec(v.id); tai_lai(); };
    const sua = async (d, chu) => { await lam(() => api("sua_viec", {vid: v.id, ...d}), chu); lai(); };
    g("cot").onchange = () => sua({cot: g("cot").value}, "Đã chuyển");
    $("#xong-nhanh", m).onchange = e => sua({cot: e.target.checked ? "xong" : bb.cot[0].id}, e.target.checked ? "Đã xong" : "Mở lại");
    $$("#ck input", m).forEach(c => c.onchange = async () => { ck[+c.dataset.i].xong = c.checked; await sua({checklist: ck}); });
    $$("[data-xck]", m).forEach(a => a.onclick = e => { e.preventDefault(); ck.splice(+a.dataset.xck, 1); sua({checklist: ck}); });
    const them_ck = () => { const t = $("#ck-moi", m).value.trim(); if (t) { ck.push({ten: t, xong: false}); sua({checklist: ck}); } };
    gan_tu_dong(v, m, lai);
    $("#ck-them", m).onclick = them_ck; $("#ck-moi", m).onkeydown = e => { if (e.key === "Enter") them_ck(); };
    $("#b-ck", m).onclick = () => $("#ck-moi", m).focus();
    $("#b-nhan", m).onclick = () => { $("#nhan-o", m).classList.toggle("an"); g("nhan").focus(); };
    const btv = $("#b-tv", m); if (btv) btv.onclick = () => $("#tv-chon", m).classList.toggle("an");
    const doi_tv = async (ds_moi, chu) => { await lam(() => api("sua_viec", {vid: v.id, nguoi_lam: ds_moi}), chu); mo_viec(v.id); tai_lai(); };
    $("#tv-ok", m).onclick = () => { const x = $("#tv-them", m).value; if (x) doi_tv([...new Set([...(v.nguoi_lam || []), x])], "Đã thêm " + ten_nd(x)); };
    m.querySelectorAll(".tv-bo").forEach(b => b.onclick = async () => { if (!await hoi(`Bỏ ${ten_nd(b.dataset.id)} khỏi thẻ ${v.ma}?`)) return;
      doi_tv((v.nguoi_lam || []).filter(x => x !== b.dataset.id), "Đã bỏ " + ten_nd(b.dataset.id)); });
    $("#b-quyen", m).onclick = () => hop_quyen({tieu_de: `Thành viên & quyền: ${v.ma} ${v.tieu_de}`, dt: v, tao: v.nguoi_giao, tv: v.nguoi_lam || [],
      goi: ts => { const nl = v.nguoi_lam || [];
        if (ts.them) return api("sua_viec", {vid: v.id, nguoi_lam: [...new Set([...nl, ...ts.them])]});
        if (ts.bot) return api("sua_viec", {vid: v.id, nguoi_lam: nl.filter(x => !ts.bot.includes(x))});
        return api("sua_viec", {vid: v.id, ...ts}); },
      sau: () => mo_viec(v.id)});
    $("#b-td", m).onclick = async () => { await lam(() => api("theo_doi_viec", {vid: v.id, bat: !td}), td ? "Đã bỏ theo dõi" : "Đang theo dõi – bạn sẽ nhận thông báo mọi thay đổi"); lai(); };
    $("#b-bc", m).onclick = async () => { await lam(() => api("binh_chon_viec", {vid: v.id})); lai(); };
    $("#b-sc", m).onclick = async () => { const ten = await hoi("Tên thẻ bản sao", v.tieu_de); if (ten === null) return;
      const r = await lam(() => api("sao_chep_viec", {vid: v.id, tieu_de: ten}), "Đã sao chép thẻ"); tai_lai(); mo_viec(r.id); };
    $("#b-tep", m).onchange = async e => { const ids = []; for (const f of e.target.files) ids.push((await lam(() => tai_len(f))).id);
      await lam(() => api("dinh_kem", {vid: v.id, tep: ids}), "Đã đính kèm"); lai(); };
    $$("[data-bia]", m).forEach(a => a.onclick = async e => { e.preventDefault(); await api("dinh_kem", {vid: v.id, tep: [], anh_bia: v.anh_bia === a.dataset.bia ? "" : a.dataset.bia}); lai(); });
    $$("[data-go]", m).forEach(a => a.onclick = async e => { e.preventDefault(); await api("dinh_kem", {vid: v.id, tep: [], bo: a.dataset.go}); lai(); });
    gan_cx($("#bl", m));
    g("lap_lai").onchange = () => { $("#lap-tiep", m).textContent = lap_tiep(g("han").value.replace("T", " "), g("lap_lai").value) || "—"; };
    gan_cong_ty(m);
    $("#b-chia", m).onclick = () => chia_se_the(v);
    $("#b-ct", m).onclick = () => { localStorage.setItem("qlcv_hien_ct", chi_tiet ? "0" : "1"); mo_viec(v.id); };
    $("#luu", m).onclick = async () => {
      await lam(() => api("sua_viec", {vid: v.id, tieu_de: g("tieu_de").value.trim(), han: g("han").value, uu_tien: g("uu_tien").value,
        mst: g("mst").value.trim(), cong_ty: g("cong_ty").value.trim(), nhan: tach_nhan(g("nhan").value), mo_ta: g("mo_ta").value,
        lap_lai: g("lap_lai").value}), "Đã lưu");
      dong_modal(); tai_lai();
    };
    $("#xoa", m).onclick = async () => { if (!await hoi("Chuyển thẻ này vào thùng rác?")) return; await lam(() => api("xoa_viec", {vid: v.id}), "Đã chuyển vào thùng rác"); dong_modal(); tai_lai(); };
    $("#b-nhac", m).onclick = () => sua_su_kien({tieu_de: `${v.ma} ${v.tieu_de}`, viec_id: v.id, mst: v.mst, bat_dau: (v.han || hom_nay()).slice(0, 10) + "T08:00", nguoi: v.nguoi_lam});
    $("#bl-gui", m).onclick = async () => {
      const tep = []; for (const f of $("#bl-tep", m).files) tep.push((await lam(() => tai_len(f))).id);
      await lam(() => api("binh_luan", {vid: v.id, noi_dung: $("#bl-nd", m).value, loai: $("#bl-loai", m).value, tep}), "Đã gửi"); lai();
    };
  });
}

/* ---------- chat ---------- */
async function hop_bang_tin(nhom, khi_doi) {
  const d = await api("bang_tin", {nhom_id: nhom.id});
  const THE = [["ghim", "📌 Tin ghim", d.ghim.length], ["ghi_chu", "📝 Ghi chú", d.ghi_chu.length], ["binh_chon", "📊 Bình chọn", d.binh_chon.length],
    ["hen", "⏰ Nhắc hẹn", d.hen.length], ["viec", "✅ Việc đã giao", d.viec.length], ["tep", "📎 File & ảnh", d.tep.length]];
  let dang = localStorage.getItem("qlcv_bt") || "ghim";
  const trong = t => `<div class="trong">${t}</div>`;
  const ve = m => {
    $$(".chip", m).forEach(c => c.classList.toggle("dang", c.dataset.t === dang));
    const k = $("#bt-nd", m);
    if (dang === "ghim") k.innerHTML = d.ghim.map(t => `<div class="dong-bt"><div class="gian"><b>${esc(t.ten_tu || "")}</b> <span class="mo nho">${ngay_vn(t.luc)}</span>
        <div>${esc(t.ghi_chu ? "📝 " + (t.ghi_chu.tieu_de || t.ghi_chu.noi_dung || "") : t.binh_chon ? "📊 " + t.binh_chon.cau_hoi : t.noi_dung || (t.tep || []).map(f => "📎 " + f.ten).join(", "))}</div></div>
        <button class="nut nho" data-bo-ghim="${t.id}">Bỏ ghim</button></div>`).join("") || trong("Chưa ghim tin nào – bấm “ghim” dưới tin nhắn để đưa lên bảng tin");
    if (dang === "ghi_chu") k.innerHTML = `<div class="luoi-gc">${d.ghi_chu.map(g => `<div class="giay" style="background:${g.mau || "#fff8d6"}"><h4>${esc(g.tieu_de || "")}</h4>
        <div class="nd">${esc(g.noi_dung || "")}</div><small class="mo">${esc(ten_nd(g.tu) || "")} · ${ngay_vn(g.sua_luc || g.tao_luc)}</small></div>`).join("")}</div>`
        + (d.ghi_chu.length ? "" : trong("Chưa có ghi chú – menu ⋯ → Tạo ghi chú"));
    if (dang === "binh_chon") k.innerHTML = d.binh_chon.map(t => { const b = t.binh_chon, max = Math.max(1, ...b.lua_chon.map(x => x.so));
        return `<div class="the-bc"><b>📊 ${esc(b.cau_hoi)}</b><div class="nho mo">${esc(t.ten_tu || "")} · ${b.so_nguoi} người chọn${b.het_han ? " · đã kết thúc" : ""}</div>
        ${b.lua_chon.map(x => `<div class="lc" title="${esc(x.ten_nguoi.join(", "))}"><span class="gian">${esc(x.ten)}</span><b>${x.so}</b><i style="width:${x.so / max * 100}%"></i></div>`).join("")}</div>`; }).join("")
        || trong("Chưa có bình chọn – menu ⋯ → Tạo bình chọn");
    if (dang === "hen") k.innerHTML = d.hen.map(s => `<div class="dong-bt"><div class="gian"><b>⏰ ${esc(s.tieu_de)}</b><div class="nho mo">${ngay_vn(s.bat_dau)}${s.lap_lai ? " · lặp " + esc(s.lap_lai) : ""}
        · nhắc ${(s.nguoi || []).map(ten_nd).join(", ")}</div></div>${s.bat_dau >= iso(new Date()) ? '<span class="nhan">sắp tới</span>' : '<span class="mo nho">đã qua</span>'}</div>`).join("")
        || trong("Chưa có lịch hẹn – nút ⏰ Hẹn nhắc");
    if (dang === "viec") k.innerHTML = d.viec.map(v => `<div class="dong-bt" data-viec="${v.id}" style="cursor:pointer"><div class="gian"><b>${esc(v.ma || "")}</b> ${esc(v.tieu_de)}
        <div class="nho mo">${(v.nguoi_lam || []).map(ten_nd).join(", ")}${v.han ? " · hạn " + ngay_vn(v.han) : ""}</div></div><span class="nhan">${esc(v.cot || "")}</span></div>`).join("")
        || trong("Chưa giao việc nào trong cuộc trò chuyện này");
    if (dang === "tep") k.innerHTML = `<div class="luoi-tep">${d.tep.map(f => /\.(png|jpe?g|gif|webp|bmp)$/i.test(f.ten)
        ? `<a class="o-anh" href="${link_tep(f, 1)}" target="_blank"><img src="${link_tep(f, 1)}" alt="${esc(f.ten)}"></a>`
        : `<a class="dong-bt" href="${link_tep(f)}">${/\.zip$/i.test(f.ten) ? "📁" : "📎"} <span class="gian">${esc(f.ten)}<div class="nho mo">${esc(f.ten_tu || "")} · ${ngay_vn(f.luc)}</div></span>
          <span class="mo nho">${((f.kich_thuoc || 0) / 1024).toFixed(0)} KB</span></a>`).join("")}</div>` + (d.tep.length ? "" : trong("Chưa có file"));
    $$("[data-bo-ghim]", k).forEach(b => b.onclick = async () => { await lam(() => api("ghim_tin", {tin_id: +b.dataset.boGhim, bat: false}));
      d.ghim = d.ghim.filter(t => t.id !== +b.dataset.boGhim); ve(m); if (khi_doi) khi_doi(); });
    $$("[data-viec]", k).forEach(x => x.onclick = () => { dong_modal(); mo_viec(x.dataset.viec); });
  };
  modal(`<h3>📋 Bảng tin – ${esc(nhom.ten)}</h3><div class="chips">${THE.map(([k, t, n]) => `<span class="chip" data-t="${k}">${t} <b>${n}</b></span>`).join("")}</div>
    <div id="bt-nd" style="margin-top:12px;max-height:62vh;overflow:auto"></div>`, m => {
    $(".modal-hop").classList.add("rong");
    $$(".chip", m).forEach(c => c.onclick = () => { dang = c.dataset.t; localStorage.setItem("qlcv_bt", dang); ve(m); });
    ve(m);
  });
}

async function hop_ban_be() {
  const ve = async m => {
    const d = await api("ds_ban_be", {});
    const dong = (x, nut) => `<div class="hang dong-ban">${anh(x.id, x.ten)}<div class="gian"><b>${esc(x.ten)}</b> ${x.loai === "ai" ? "🤖" : ""}
      <div class="nho mo">${esc(x.email || "")}${x.loi_nhan ? " · " + esc(x.loi_nhan) : ""}</div></div>${nut}</div>`;
    $("#bb-ds", m).innerHTML = (d.loi_moi_den.length ? `<h4>Lời mời kết bạn (${d.loi_moi_den.length})</h4>` + d.loi_moi_den.map(x => dong(x,
        `<button class="nut nho chinh" data-dong-y="${x.id}">Đồng ý</button><button class="nut nho" data-tu-choi="${x.id}">Từ chối</button>`)).join("") : "")
      + (d.da_moi.length ? `<h4>Đã gửi lời mời</h4>` + d.da_moi.map(x => dong(x, `<button class="nut nho" data-tu-choi="${x.id}">Hủy lời mời</button>`)).join("") : "")
      + `<h4>Bạn bè (${d.ban.length})</h4>` + (d.ban.map(x => dong(x, `<button class="nut nho" data-chat="${x.id}">💬 Chat</button><button class="nut nho" data-tu-choi="${x.id}" title="Hủy kết bạn">✕</button>`)).join("")
        || '<div class="trong">Chưa có bạn – tìm bằng email ở trên</div>');
    $$("[data-dong-y]", m).forEach(b => b.onclick = async () => { await lam(() => api("chap_nhan_ket_ban", {nguoi_moi: b.dataset.dongY}), "Đã là bạn bè"); ve(m); });
    $$("[data-tu-choi]", m).forEach(b => b.onclick = async () => { await lam(() => api("tu_choi_ket_ban", {nguoi_moi: b.dataset.tuChoi})); ve(m); });
    $$("[data-chat]", m).forEach(b => b.onclick = async () => { const g = await lam(() => api("tao_nhom", {ten: "", thanh_vien: [b.dataset.chat], loai: "rieng"}));
      dong_modal(); location.hash = "chat/" + g.id; });
  };
  const ve_lan = async m => {
    if ($("#modal").classList.contains("an") || !$("#bb-lan", m)) return;
    const ds = await api("lan_ds", {}).catch(() => null);
    const o = $("#bb-lan", m);
    if (!o || !ds) return;
    const nut = x => ({chua: `<button class="nut nho chinh" data-lan-moi="${x.ma}">🤝 Làm việc cùng</button>`,
      moi_den: `<button class="nut nho chinh" data-lan-dong-y="${x.ma}">Đồng ý</button><button class="nut nho" data-lan-ngat="${x.ma}">Từ chối</button>`,
      cho: `<i>Chờ máy kia đồng ý</i> <button class="nut nho" data-lan-ngat="${x.ma}">Hủy</button>`,
      ok: `<i>${x.truc_tuyen ? (x.loi ? "⚠ chưa nối được" : "✔ Đang làm việc cùng") : "Máy kia đang tắt"}</i> <button class="nut nho" data-lan-ngat="${x.ma}" title="Ngừng làm việc cùng">✕</button>`})[x.trang_thai] || "";
    o.innerHTML = `<h4>📡 Máy cùng mạng Wi-Fi / LAN (${ds.length})</h4>` + (ds.map(x => `<div class="hang dong-ban"><div class="gian"><b>${esc(x.ten || "Máy " + x.ip)}</b>
      <div class="nho mo">${esc(x.email || "")} · ${esc(x.ip)}${x.loi && x.trang_thai === "ok" ? " · " + esc(x.loi) : ""}</div></div>${nut(x)}</div>`).join("")
      || '<div class="trong nho">Chưa thấy máy nào – máy kia cần mở Quản lý công việc (bản 1.0.15 trở lên), cùng Wi-Fi. Lần đầu Windows hỏi tường lửa: bấm Cho phép (Allow).</div>');
    $$("[data-lan-moi]", o).forEach(b => b.onclick = async () => { await lam(() => api("lan_moi", {ma: b.dataset.lanMoi}), "Đã gửi – chờ máy kia bấm Đồng ý"); ve_lan(m); });
    $$("[data-lan-dong-y]", o).forEach(b => b.onclick = async () => { await lam(() => api("lan_dong_y", {ma: b.dataset.lanDongY}), "Đã đồng ý – hai máy bắt đầu làm việc cùng"); ve_lan(m); });
    $$("[data-lan-ngat]", o).forEach(b => b.onclick = async () => { await lam(() => api("lan_ngat", {ma: b.dataset.lanNgat})); ve_lan(m); });
    setTimeout(() => ve_lan(m), 4000);
  };
  modal(`<h3>👥 Bạn bè</h3><div class="cot"><div id="bb-lan"></div><div class="hang"><input name="email" type="email" class="gian" placeholder="Tìm bằng email (người dùng hoặc nick Claude)">
    <button class="nut chinh" id="bb-tim">Tìm</button></div><div id="bb-kq"></div>
    <div class="nho mo">Email của bạn: <b>${esc(S.toi.email || "chưa đặt")}</b> – đặt ở Cấu hình → Tài khoản để người khác tìm thấy bạn. Nick Claude tự đặt email qua MCP (ban_be dat_email).</div>
    <div id="bb-ds"><div class="trong">Đang tải…</div></div></div>`, m => {
    const tim = async () => {
      const r = await lam(() => api("tim_theo_email", {email: $("[name=email]", m).value}));
      $("#bb-kq", m).innerHTML = r.tim_thay.length ? r.tim_thay.map(x => `<div class="hang dong-ban">${anh(x.id, x.ten)}<div class="gian"><b>${esc(x.ten)}</b>
        ${x.loai === "ai" ? "🤖 nick AI" : ""}<div class="nho mo">${esc(x.email)}</div></div>${{chinh_ban: "<i>Là bạn</i>", ban: "<i>Đã là bạn bè</i>",
          da_moi: "<i>Đã gửi lời mời</i>", moi_ban: `<button class="nut nho chinh" data-dong-y="${x.id}">Đồng ý kết bạn</button>`}[x.quan_he]
          || `<button class="nut nho chinh" data-moi="${x.id}">＋ Kết bạn</button>`}</div>`).join("") : `<div class="trong">${esc(r.goi_y)}</div>`;
      $$("[data-moi]", m).forEach(b => b.onclick = async () => { const ln = await hoi("Lời nhắn kèm (không bắt buộc)", "");
        if (ln === null) return; await lam(() => api("moi_ket_ban", {den: b.dataset.moi, loi_nhan: ln}), "Đã gửi lời mời kết bạn"); tim(); ve(m); });
      $$("#bb-kq [data-dong-y]", m).forEach(b => b.onclick = async () => { await lam(() => api("chap_nhan_ket_ban", {nguoi_moi: b.dataset.dongY}), "Đã là bạn bè"); tim(); ve(m); });
    };
    $("#bb-tim", m).onclick = tim; $("[name=email]", m).onkeydown = e => { if (e.key === "Enter") tim(); };
    ve(m); if (!ON()) ve_lan(m);
  });
}

async function tr_chat(el, [nid]) {
  el.innerHTML = `<div class="chat ${nid ? "dang-chat" : ""}"><div class="ds-nhom"><div class="dau-ds"><input id="c-tim" placeholder="Tìm nhóm / người" class="gian">
    <button class="nut nho" id="c-ban" title="Bạn bè – kết bạn qua email">👥</button><button class="nut nho" id="c-rieng" title="Chat riêng">＋ Riêng</button><button class="nut nho" id="c-nhom">＋ Nhóm</button></div><div class="cuon" id="c-ds"></div></div>
    <div class="khung-tin"><div class="dau-tin"><button class="nut-icon nut-lui" id="c-lui">←</button><b id="c-ten" class="gian">Chọn một cuộc trò chuyện</b>
    <button class="nut nho an" id="c-bt" title="Bảng tin: tin ghim, ghi chú, bình chọn, lịch hẹn, việc, file">📋 Bảng tin</button><button class="nut nho an" id="c-dat-ten" title="Đặt tên gợi nhớ (chỉ bạn thấy)">✏ Tên</button><button class="nut nho an" id="c-tv">Thành viên</button></div><div id="c-ghim" class="thanh-ghim an"></div><div class="tin-ds" id="c-tin"></div>
    <div class="go an" id="c-go"><div id="c-tep-chon" class="mo nho"></div><div id="c-giao" class="an luoi luoi3">
      <label>Việc giao<input name="tieu_de" placeholder="Tiêu đề (bỏ trống = nội dung tin)"></label><label>Người làm${chon_nd("nguoi_lam", [])}</label>
      <label>Hạn<input type="datetime-local" name="han"></label></div>
    <div id="c-hen" class="an luoi luoi3"><label>Hẹn lúc<input type="datetime-local" name="bat_dau"></label>
      <label>Nhắc trước (phút)<input name="nhac_truoc" value="15, 0"></label>
      <label>Lặp lại<select name="lap_lai"><option value="">Không</option><option value="ngay">Hằng ngày</option><option value="ngay_lam_viec">Ngày làm việc</option>
        <option value="tuan">Hằng tuần</option><option value="thang">Hằng tháng</option><option value="quy">Hằng quý</option><option value="nam">Hằng năm</option></select></label>
      <label>Nhắc ai (bỏ trống = cả cuộc trò chuyện)${chon_nd("nguoi", [])}</label><div class="cot">${o_chon("hen_email", "Gửi cả email nhắc", false)}</div></div>
    <textarea id="c-nd" placeholder="Nhập tin nhắn… (@Tên để nhắc, Enter gửi, Shift+Enter xuống dòng)"></textarea>
    <div class="hang"><label class="nut nho" style="flex-direction:row;color:var(--chu)">📎 Gửi file<input type="file" id="c-tep" multiple hidden></label>
      <label class="nut nho" style="flex-direction:row;color:var(--chu)">📁 Gửi thư mục<input type="file" id="c-thu-muc" webkitdirectory directory multiple hidden></label>
      <button class="nut nho" id="c-bat-giao">✅ Giao việc</button><button class="nut nho" id="c-bat-hen">⏰ Hẹn nhắc</button>
      <span class="menu-them"><button class="nut nho" id="c-them" title="Thêm">⋯</button><div class="menu-noi an" id="c-menu">
        <a data-m="binh_chon">📊 Tạo bình chọn</a><a data-m="hen">⏰ Tạo nhắc hẹn</a><a data-m="ghi_chu">📝 Tạo ghi chú</a><a data-m="chia_the">📌 Chia sẻ thẻ việc có sẵn</a>
        <a data-m="chup_chat">📸 Chụp khung chat</a><a data-m="chup_app">🪟 Chụp phần mềm</a><a data-m="chup_man">🖥 Chụp màn hình</a></div></span><span class="gian"></span><button class="nut chinh" id="c-gui">Gửi</button></div></div></div></div>`;
  let ds = [], nhom = null, cuoi = 0, giao = false, hen = false;
  const ve_ds = () => {
    const q = $("#c-tim").value.toLowerCase();
    $("#c-ds").innerHTML = ds.filter(g => !q || g.ten.toLowerCase().includes(q)).map(g => `<div class="nhom-o ${nhom && nhom.id === g.id ? "dang" : ""}" data-id="${g.id}">
      ${anh(g.id, g.ten)}<div class="gian"><div class="hang"><b class="gian" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(g.ten)}</b>
      ${g.chua_doc ? `<span class="huy-hieu" style="position:static">${g.chua_doc}</span>` : ""}</div>
      <div class="cuoi">${g.cuoi ? esc((g.cuoi.ten_tu || "") + ": " + (g.cuoi.noi_dung || "")) : (g.loai === "rieng" ? "Chat riêng" : "Nhóm")}</div></div></div>`).join("") || '<div class="trong">Chưa có</div>';
    $$(".nhom-o", el).forEach(o => o.onclick = () => { location.hash = "chat/" + o.dataset.id; });
  };
  const tai_ds = async () => { ds = await api("ds_nhom"); ve_ds(); };
  const ve_tin = t => {
    if (t.loai === "he_thong") return `<div class="tin he_thong">${esc(t.noi_dung)} · ${ngay_vn(t.luc).slice(11)}</div>`;
    const toi = t.tu === S.toi.id;
    return `<div class="tin ${toi ? "cua-toi" : ""}">${toi ? "" : anh(t.tu, t.ten_tu)}<div>${toi ? "" : `<div class="ten">${esc(t.ten_tu || "")}</div>`}
      <div class="bong">${t.binh_chon || t.ghi_chu || !t.noi_dung ? "" : `<div class="chu-tin">${esc(t.noi_dung).replace(/@([\p{L}\d_\-]+)/gu, '<b style="color:var(--xanh)">@$1</b>')}</div>`}
      ${(t.tep || []).map(f => ve_tep_chat(f, t.nhom_id)).join("")}
      ${t.viec ? `<div class="the-giao" data-viec="${t.viec.id}">✅ <b>${t.viec.ma}</b> ${esc(t.viec.tieu_de)}<div class="nho mo">${(t.viec.nguoi_lam || []).map(ten_nd).join(", ")}
        ${t.viec.han ? " · hạn " + ngay_vn(t.viec.han) : ""}</div></div>` : ""}
      ${t.binh_chon ? ve_bc(t) : ""}
      ${t.ghi_chu ? `<div class="the-giao the-gc">📝 <b>${esc(t.ghi_chu.tieu_de || "Ghi chú")}</b>${t.ghi_chu.da_xoa ? " <span class='nhan'>đã xóa</span>" : ""}
        <div style="white-space:pre-wrap;margin-top:4px">${esc(t.ghi_chu.noi_dung || "")}</div></div>` : ""}
      ${t.su_kien ? `<div class="the-giao the-hen" data-sk="${t.su_kien.id}">⏰ <b>${esc(t.su_kien.tieu_de)}</b>${t.su_kien.da_xoa ? " <span class='nhan'>đã hủy</span>" : ""}
        <div class="nho mo">${ngay_vn(t.su_kien.bat_dau)}${t.su_kien.lap_lai ? " · lặp" : ""} · nhắc ${(t.su_kien.nguoi || []).map(ten_nd).join(", ")}</div></div>` : ""}</div>
      ${t.thu_hoi ? "" : ve_cx("tin", t.id, t.cam_xuc)}
      <div class="gio">${ngay_vn(t.luc).slice(11)} · <a href="#" data-ghim="${t.id}" data-bat="${t.ghim ? 0 : 1}">${t.ghim ? "bỏ ghim" : "ghim"}</a>${t.thu_hoi_duoc ? ` · <a href="#" data-thu-hoi="${t.id}" title="Thu hồi được trong 24 giờ sau khi gửi">thu hồi</a>` : ""}${!toi && !t.thu_hoi && nhom && nhom.loai !== "rieng" && la_qt(nhom, nhom.tao_boi) ? ` · <a href="#" data-xoa-tin="${t.id}" title="Trưởng / phó nhóm xóa tin này">xóa</a>` : ""}</div></div></div>`;
  };
  const ve_bc = t => {
    const b = t.binh_chon, max = Math.max(1, ...b.lua_chon.map(x => x.so));
    return `<div class="the-bc" data-bc="${t.id}"><b>📊 ${esc(b.cau_hoi)}</b><div class="nho mo">${b.nhieu ? "Chọn nhiều" : "Chọn một"} · ${b.so_nguoi} người đã chọn
      ${b.han ? " · hạn " + ngay_vn(b.han) : ""}${b.het_han ? " · <b>đã kết thúc</b>" : ""}</div>
      ${b.lua_chon.map((x, i) => `<label class="lc ${x.phieu.includes(S.toi.id) ? "da-chon" : ""}" title="${esc(x.ten_nguoi.join(", "))}">
        <input type="${b.nhieu ? "checkbox" : "radio"}" name="bc${t.id}" value="${i}" ${x.phieu.includes(S.toi.id) ? "checked" : ""} ${b.het_han ? "disabled" : ""}>
        <span class="gian">${esc(x.ten)}</span><b>${x.so}</b><i style="width:${x.so / max * 100}%"></i></label>`).join("")}
      ${b.het_han ? "" : `<div class="hang">${b.them ? `<a href="#" data-them-lc="${t.id}">＋ Thêm lựa chọn</a>` : ""}<span class="gian"></span>
        ${t.tu === S.toi.id ? `<a href="#" data-khoa-bc="${t.id}">Kết thúc bình chọn</a>` : ""}</div>`}</div>`;
  };
  const ve_ghim = async () => {
    const g = await api("ds_ghim", {nhom_id: nhom.id}), k = $("#c-ghim");
    k.classList.toggle("an", !g.length); if (!g.length) return;
    const dong = t => `<div class="dong-ghim" data-id="${t.id}">${t.ghi_chu ? "📝" : t.binh_chon ? "📊" : "📌"} <b>${esc(t.ten_tu || "")}:</b>
      <span class="gian">${esc(t.ghi_chu ? (t.ghi_chu.tieu_de || t.ghi_chu.noi_dung || "") : t.noi_dung || "")}</span></div>`;
    k.innerHTML = `<div class="hang">${dong(g[0])}${g.length > 1 ? `<button class="nut nho" id="c-ghim-them">+${g.length - 1} ghim ▾</button>` : ""}</div>
      <div class="an" id="c-ghim-ds">${g.slice(1).map(dong).join("")}</div>`;
    if (g.length > 1) $("#c-ghim-them").onclick = () => $("#c-ghim-ds").classList.toggle("an");
    $$(".dong-ghim", k).forEach(d => d.onclick = () => { const x = $(`[data-ghim="${d.dataset.id}"]`); if (x) x.closest(".tin").scrollIntoView({block: "center"}); });
  };
  const tai_tin = async (moi) => {
    if (!nhom) return;
    const ts = await api("doc_tin", {nhom_id: nhom.id, sau_id: moi ? cuoi : 0, n: 80});
    if (!ts.length && moi) return;
    const k = $("#c-tin"), o_day = k.scrollHeight - k.scrollTop - k.clientHeight < 60;
    if (!moi) { k.innerHTML = ""; k.dataset.ngay = ""; }
    let ngay = k.dataset.ngay || "";
    for (const t of ts) { const n = (t.luc || "").slice(0, 10); if (n !== ngay) { k.insertAdjacentHTML("beforeend", `<div class="tin he_thong"><b>${n === hom_nay() ? "Hôm nay" : ngay_vn(n)}</b></div>`); ngay = n; }
      k.insertAdjacentHTML("beforeend", ve_tin(t)); cuoi = Math.max(cuoi, t.id); }
    k.dataset.ngay = ngay;
    if (!moi || o_day) k.scrollTop = k.scrollHeight;
    gan_mo_viec(k);
    $$("[data-sk]", k).forEach(x => x.onclick = () => { location.hash = "lich"; });
    const lam_lai = async r => { const cu = $(`[data-bc="${r.id}"]`, k); if (cu) cu.outerHTML = ve_bc(r); gan(k); };
    const gan = k => {
      $$("[data-bc] input", k).forEach(i => i.onchange = async () => { const the = i.closest("[data-bc]");
        const chon = $$("input:checked", the).map(x => +x.value);
        lam_lai(await lam(() => api("bo_phieu", {tin_id: +the.dataset.bc, chon}))); });
      $$("[data-them-lc]", k).forEach(a => a.onclick = async e => { e.preventDefault(); const v = await hoi("Lựa chọn mới", ""); if (!v) return;
        lam_lai(await lam(() => api("bo_phieu", {tin_id: +a.dataset.themLc, them_lua_chon: v}))); });
      $$("[data-khoa-bc]", k).forEach(a => a.onclick = async e => { e.preventDefault(); if (!await hoi("Kết thúc bình chọn? Không ai chọn thêm được nữa.")) return;
        lam_lai(await lam(() => api("khoa_binh_chon", {tin_id: +a.dataset.khoaBc}))); });
      $$("[data-ghim]", k).forEach(a => a.onclick = async e => { e.preventDefault();
        await lam(() => api("ghim_tin", {tin_id: +a.dataset.ghim, bat: a.dataset.bat === "1"})); cuoi = 0; await tai_tin(false); });
    };
    gan(k); ve_ghim(); gan_cx(k);
    $$("[data-thu-hoi]", k).forEach(a => a.onclick = async e => { e.preventDefault(); await lam(() => api("thu_hoi", {tin_id: +a.dataset.thuHoi})); cuoi = 0; tai_tin(false); });
    gan_tep_chat(k, () => { cuoi = 0; tai_tin(false); });
    $$("[data-xoa-tin]", k).forEach(a => a.onclick = async e => { e.preventDefault();
      if (!await hoi("Xóa tin nhắn này cho cả nhóm?")) return;
      await lam(() => api("xoa_tin", {tin_id: +a.dataset.xoaTin}), "Đã xóa tin"); cuoi = 0; tai_tin(false); });
  };
  await tai_ds();
  if (nid) {
    nhom = ds.find(g => g.id === nid);
    if (nhom) {
      $("#c-ten").textContent = nhom.ten; $("#c-go").classList.remove("an"); $("#c-dat-ten").classList.remove("an"); $("#c-bt").classList.remove("an"); $("#c-tv").classList.toggle("an", nhom.loai === "rieng");
      await tai_tin(false); ve_ds(); $("#c-nd").focus();
    }
  }
  $("#c-tim").oninput = ve_ds;
  $("#c-lui").onclick = () => { location.hash = "chat"; };
  $("#c-bat-hen").onclick = () => { hen = !hen; $("#c-hen").classList.toggle("an", !hen); $("#c-bat-hen").classList.toggle("chinh", hen);
    const bd = $("#c-hen [name=bat_dau]"); if (hen && !bd.value) { const d = new Date(Date.now() + 36e5); bd.value = iso(d) + "T" + String(d.getHours()).padStart(2, "0") + ":00"; } };
  $("#c-bat-giao").onclick = () => { giao = !giao; $("#c-giao").classList.toggle("an", !giao); $("#c-bat-giao").classList.toggle("chinh", giao); };
  const ve_chon = () => { const tm = [...$("#c-thu-muc").files], ten_tm = tm.length ? tm[0].webkitRelativePath.split("/")[0] : "";
    $("#c-tep-chon").textContent = [...$("#c-tep").files].map(f => "📎 " + f.name).concat(tm.length ? [`📁 ${ten_tm} (${tm.length} tệp)`] : []).join("  "); };
  $("#c-tep").onchange = ve_chon; $("#c-thu-muc").onchange = ve_chon;
  const gui = async () => {
    if (!nhom) return;
    const nd = $("#c-nd").value.trim(), files = [...$("#c-tep").files], tm = [...$("#c-thu-muc").files];
    if (!nd && !files.length && !tm.length && !giao && !hen) return;
    if (hen && !$("#c-hen [name=bat_dau]").value) return bao("Chọn giờ hẹn", 1);
    const tep = []; for (const f of files) tep.push((await lam(() => tai_len(f))).id);
    if (tm.length) {
      const ten_tm = tm[0].webkitRelativePath.split("/")[0] || "thu_muc", le = [];
      for (let i = 0; i < tm.length; i++) { $("#c-tep-chon").textContent = `Đang tải thư mục ${ten_tm}: ${i + 1}/${tm.length}…`;
        le.push({id: (await lam(() => tai_len(tm[i]))).id, duong: tm[i].webkitRelativePath}); }
      tep.push((await lam(() => api("nen_thu_muc", {tep: le, ten: ten_tm}))).id);
    }
    const b = {nhom_id: nhom.id, noi_dung: nd, tep};
    if (giao) b.giao_viec = {tieu_de: $("#c-giao [name=tieu_de]").value || undefined, nguoi_lam: gia_tri_chon($("#c-giao [name=nguoi_lam]")),
      han: $("#c-giao [name=han]").value || undefined, bang_id: "chung"};
    if (hen) b.hen_nhac = {tieu_de: nd || undefined, bat_dau: $("#c-hen [name=bat_dau]").value, lap_lai: $("#c-hen [name=lap_lai]").value,
      nhac_truoc: $("#c-hen [name=nhac_truoc]").value.split(",").map(x => parseInt(x)).filter(x => !isNaN(x)),
      nguoi: gia_tri_chon($("#c-hen [name=nguoi]")), email: $("#c-hen [name=hen_email]").checked};
    await lam(() => api("gui", b), hen ? "Đã đặt lịch hẹn – đến giờ phần mềm nhắc ngay trong cuộc trò chuyện" : undefined);
    $("#c-nd").value = ""; $("#c-tep").value = ""; $("#c-thu-muc").value = ""; $("#c-tep-chon").textContent = "";
    if (giao) $("#c-bat-giao").click();
    if (hen) $("#c-bat-hen").click();
    await tai_tin(true);
  };
  $("#c-gui").onclick = gui;
  $("#c-them").onclick = e => { e.stopPropagation(); $("#c-menu").classList.toggle("an"); };
  document.addEventListener("click", () => { const m = $("#c-menu"); if (m) m.classList.add("an"); });
  $$("#c-menu a").forEach(a => a.onclick = () => {
    $("#c-menu").classList.add("an");
    if (a.dataset.m === "hen") { if (!hen) $("#c-bat-hen").click(); $("#c-nd").focus(); return; }
    if (/^chup_/.test(a.dataset.m)) {
      if (!nhom) return bao("Chọn một cuộc trò chuyện trước");
      const kieu = a.dataset.m.slice(5);
      return chup_anh(kieu, {nhom_id: nhom.id, ten_nhom: nhom.ten, sau: () => { cuoi = 0; tai_tin(false); }});
    }
    if (a.dataset.m === "chia_the") {
      if (!nhom) return bao("Chọn một cuộc trò chuyện trước");
      api("ds_viec", {}).then(vs => modal(`<h3>📌 Chia sẻ thẻ việc vào "${esc(nhom.ten)}"</h3>
        <input id="ct-tim" placeholder="Tìm theo tên thẻ, mã CV…, công ty, MST"><div class="cot" id="ct-ds" style="margin-top:8px;max-height:55vh;overflow:auto"></div>`, m => {
        const ve = () => { const q = $("#ct-tim", m).value.toLowerCase();
          $("#ct-ds", m).innerHTML = vs.filter(v => !q || [v.ma, v.tieu_de, v.cong_ty, v.mst].some(x => (x || "").toLowerCase().includes(q))).slice(0, 80)
            .map(v => `<button class="nut" data-v="${esc(v.id)}" style="text-align:left"><b>${esc(v.ma)}</b> ${esc(v.tieu_de)}
              <span class="mo nho">${esc([v.cong_ty, v.mst].filter(Boolean).join(" · "))}</span></button>`).join("") || '<div class="trong">Không có thẻ</div>';
          $$("[data-v]", m).forEach(b => b.onclick = async () => {
            await lam(() => api("gui", {nhom_id: nhom.id, noi_dung: $("#c-nd").value.trim(), chia_se_viec: b.dataset.v}), "Đã chia sẻ thẻ");
            $("#c-nd").value = ""; dong_modal(); }); };
        $("#ct-tim", m).oninput = ve; ve(); $("#ct-tim", m).focus(); }));
      return;
    }
    if (a.dataset.m === "binh_chon") return modal(`<h3>📊 Tạo bình chọn</h3><div class="cot"><label>Câu hỏi<input name="cau_hoi" placeholder="Đặt câu hỏi bình chọn"></label>
      <div id="bc-lc" class="cot"><input placeholder="Lựa chọn 1"><input placeholder="Lựa chọn 2"></div><a href="#" id="bc-them">＋ Thêm lựa chọn</a>
      ${o_chon("nhieu", "Cho chọn nhiều phương án", false)}${o_chon("them", "Cho mọi người thêm lựa chọn", true)}
      <label>Hạn bình chọn (không bắt buộc)<input type="datetime-local" name="han"></label>
      <div class="hang"><span class="gian"></span><button class="nut chinh" id="bc-tao">Tạo bình chọn</button></div></div>`, m => {
      $("#bc-them", m).onclick = e => { e.preventDefault(); const n = $$("#bc-lc input", m).length + 1; $("#bc-lc", m).insertAdjacentHTML("beforeend", `<input placeholder="Lựa chọn ${n}">`); };
      $("#bc-tao", m).onclick = async () => {
        const bc = {cau_hoi: $("[name=cau_hoi]", m).value.trim(), lua_chon: $$("#bc-lc input", m).map(i => i.value.trim()).filter(Boolean),
          nhieu: $("[name=nhieu]", m).checked, them: $("[name=them]", m).checked, han: $("[name=han]", m).value || undefined};
        if (!bc.cau_hoi || bc.lua_chon.length < 2) return bao("Cần câu hỏi và ít nhất 2 lựa chọn", 1);
        await lam(() => api("gui", {nhom_id: nhom.id, noi_dung: "", binh_chon: bc}), "Đã tạo bình chọn"); dong_modal(); await tai_tin(true); };
    });
    if (a.dataset.m === "ghi_chu") return modal(`<h3>📝 Ghi chú của cuộc trò chuyện</h3><div class="cot"><label>Tiêu đề<input name="tieu_de"></label>
      <label>Nội dung<textarea name="noi_dung" rows="6" placeholder="Ghi chú sẽ ghim ở đầu cuộc trò chuyện, ai trong nhóm cũng xem được (có cả ở mục Ghi chú)"></textarea></label>
      <div class="hang"><span class="gian"></span><button class="nut chinh" id="gc-tao">Tạo ghi chú</button></div></div>`, m => {
      $("#gc-tao", m).onclick = async () => { const g = {tieu_de: $("[name=tieu_de]", m).value.trim(), noi_dung: $("[name=noi_dung]", m).value.trim()};
        if (!g.noi_dung && !g.tieu_de) return bao("Nhập nội dung ghi chú", 1);
        await lam(() => api("gui", {nhom_id: nhom.id, noi_dung: "", ghi_chu: g}), "Đã tạo ghi chú"); dong_modal(); await tai_tin(true); };
    });
  });
  $("#c-ban").onclick = () => hop_ban_be();
  $("#c-bt").onclick = () => hop_bang_tin(nhom, async () => { cuoi = 0; await tai_tin(false); });
  $("#c-nd").onkeydown = e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); gui(); } };
  $("#c-rieng").onclick = () => modal(`<h3>Chat riêng với</h3><div class="cot">${S.nguoi.filter(n => n.id !== S.toi.id).map(n =>
    `<button class="nut" data-n="${n.id}" style="text-align:left;display:flex;gap:8px;align-items:center">${anh(n.id)} ${esc(ten_nd(n.id))} ${n.loai === "ai" ? "🤖 AI" : ""}</button>`).join("")}</div>`, m => {
    $$("[data-n]", m).forEach(b => b.onclick = async () => { const g = await lam(() => api("tao_nhom", {ten: "", thanh_vien: [b.dataset.n], loai: "rieng"})); dong_modal(); location.hash = "chat/" + g.id; });
  });
  $("#c-nhom").onclick = () => modal(`<h3>Nhóm mới</h3><div class="cot"><label>Tên nhóm<input name="ten"></label><label>Thành viên (cả nick AI – nhóm nói chuyện với các nick Claude khác)${chon_nd("tv", [])}</label>
    <label>Gắn công ty (MST – không bắt buộc)<input name="mst"></label><button class="nut chinh" id="tao">Tạo nhóm</button></div>`, m => {
    $("#tao", m).onclick = async () => { const g = await lam(() => api("tao_nhom", {ten: $("[name=ten]", m).value, thanh_vien: gia_tri_chon($("[name=tv]", m)), mst: $("[name=mst]", m).value}));
      dong_modal(); location.hash = "chat/" + g.id; };
  });
  $("#c-tv").onclick = () => {
    if (!nhom) return;
    if ((nhom.thanh_vien || []).includes("*")) return modal(`<h3>Thành viên: ${esc(nhom.ten)}</h3><p>Mọi người dùng của phần mềm</p>`);
    hop_quyen({tieu_de: `Thành viên & quyền: ${nhom.ten}`, dt: nhom, tao: nhom.tao_boi, tv: nhom.thanh_vien || [],
      goi: ts => api("sua_nhom", {nhom_id: nhom.id, ...ts}), sau: () => dieu_huong(),
      them_dong: id => id !== S.toi.id ? `<a href="#" data-dt="${id}" class="nho">✏ tên gợi nhớ</a>` : "",
      khi_mo: m => $$("[data-dt]", m).forEach(a => a.onclick = async e => { e.preventDefault(); const id = a.dataset.dt;
        if (await dat_ten_goi_nho(id, (S.nguoi.find(n => n.id === id) || {}).ten || id)) { dong_modal(); dieu_huong(); } })});
  };
  $("#c-dat-ten").onclick = async () => { if (!nhom) return;
    const khac = nhom.loai === "rieng" ? (nhom.thanh_vien || []).find(i => i !== S.toi.id) : null;
    if (await dat_ten_goi_nho(khac || nhom.id, nhom.ten_goc || nhom.ten)) dieu_huong(); };
  // tin cũ vừa đổi (người khác thả cảm xúc, thu hồi): vẽ lại đúng dòng
  let moc_cx = "";
  const cap_nhat_cx = async () => {
    if (!nhom) return; const tr = moc_cx; moc_cx = new Date(Date.now() - 4000 - new Date().getTimezoneOffset() * 6e4).toISOString().slice(0, 19).replace("T", " ");
    for (const x of await api("cap_nhat_tin", {nhom_id: nhom.id, tu_luc: tr || moc_cx})) {
      const d = $(`[data-cx-tin="${x.id}"]`, el); if (d && !x.thu_hoi) { d.outerHTML = ve_cx("tin", x.id, x.cam_xuc); gan_cx($("#c-tin")); }
      if (x.thu_hoi && d) { cuoi = 0; await tai_tin(false); return; }
    }
  };
  S.hen.push(setInterval(() => { tai_tin(true).catch(() => {}); }, 2000), setInterval(() => { tai_ds().catch(() => {}); }, 6000),
    setInterval(() => { cap_nhat_cx().catch(() => {}); }, 3000));
}

/* ---------- lịch ---------- */
async function tr_lich(el, [thang]) {
  const d0 = thang ? new Date(thang + "-01T00:00") : new Date(new Date().getFullYear(), new Date().getMonth(), 1);
  const y = d0.getFullYear(), mth = d0.getMonth();
  const dau = new Date(y, mth, 1 - ((new Date(y, mth, 1).getDay() + 6) % 7)), cuoi = new Date(dau.getTime() + 41 * 864e5);
  const ds = await api("lich", {tu_ngay: iso(dau), den_ngay: iso(cuoi)});
  const ke = k => { const x = new Date(y, mth + k, 1); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}`; };
  el.innerHTML = `<div class="hang" style="margin-bottom:10px"><a class="nut" href="#lich/${ke(-1)}">‹</a><h3 style="margin:0">Tháng ${mth + 1}/${y}</h3><a class="nut" href="#lich/${ke(1)}">›</a>
    <a class="nut" href="#lich">Hôm nay</a><span class="gian"></span><span class="nhan" style="background:#f59e0b;color:#fff">hạn việc</span><span class="nhan" style="background:#a16207;color:#fff">ghi chú</span>
    <button class="nut chinh" id="l-moi">＋ Lịch hẹn / nhắc việc</button></div>
    <div class="lich">${["T2", "T3", "T4", "T5", "T6", "T7", "CN"].map(t => `<div class="thu">${t}</div>`).join("")}
    ${Array.from({length: 42}, (_, i) => { const d = new Date(dau.getTime() + i * 864e5), k = iso(d); const muc = ds.filter(x => (x.bat_dau || "").slice(0, 10) === k);
      return `<div class="ngay ${d.getMonth() !== mth ? "khac" : ""} ${k === hom_nay() ? "hn" : ""}" data-ngay="${k}"><span class="so">${d.getDate()}</span>
      ${muc.slice(0, 4).map(x => `<div class="muc" data-loai="${x.loai}" data-id="${x.id}" style="background:${x.mau || "#2563eb"}">${x.ca_ngay ? "" : (x.bat_dau || "").slice(11, 16) + " "}${esc(x.tieu_de)}</div>`).join("")}
      ${muc.length > 4 ? `<div class="mo nho">+${muc.length - 4}</div>` : ""}</div>`; }).join("")}</div>
    <div class="the" style="margin-top:12px"><h3>Sắp tới</h3>${ds.filter(x => (x.bat_dau || "").slice(0, 10) >= hom_nay()).slice(0, 15).map(x => `<div class="hang" style="padding:3px 0">
      <span class="nhan" style="background:${x.mau || "#2563eb"};color:#fff">${ngay_vn(x.bat_dau)}</span>${esc(x.tieu_de)}${x.lap_lai ? ' <span class="nhan">lặp</span>' : ""}</div>`).join("") || '<div class="mo">Không có</div>'}</div>`;
  $("#l-moi").onclick = () => sua_su_kien({bat_dau: hom_nay() + "T09:00"});
  $$(".ngay", el).forEach(n => n.onclick = () => sua_su_kien({bat_dau: n.dataset.ngay + "T09:00"}));
  $$(".muc", el).forEach(m => m.onclick = e => { e.stopPropagation();
    if (m.dataset.loai === "han_viec") return mo_viec(m.dataset.id);
    if (m.dataset.loai === "ghi_chu") { location.hash = "ghi_chu"; return; }
    sua_su_kien(ds.find(z => z.id === m.dataset.id) || {}, true);
  });
}
function sua_su_kien(x, co) {
  modal(`<h3>${co ? "Lịch hẹn" : "Lịch hẹn / nhắc việc mới"}</h3><div class="cot"><label>Tiêu đề<input name="tieu_de" value="${esc(x.tieu_de || "")}"></label>
    <div class="luoi luoi2"><label>Bắt đầu<input type="datetime-local" name="bat_dau" value="${(x.bat_dau || "").replace(" ", "T").slice(0, 16)}"></label>
    <label>Kết thúc<input type="datetime-local" name="ket_thuc" value="${(x.ket_thuc || "").replace(" ", "T").slice(0, 16)}"></label>
    <label>Lặp lại<select name="lap_lai">${[["", "Không"], ["ngay", "Hằng ngày"], ["ngay_lam_viec", "Ngày làm việc (T2–T6)"], ["tuan", "Hằng tuần"], ["thang", "Hằng tháng"],
      ["quy", "Hằng quý"], ["nam", "Hằng năm"]].map(([k, t]) => `<option value="${k}" ${(x.lap_lai || "") === k ? "selected" : ""}>${t}</option>`).join("")}</select></label>
    <label>Nhắc trước (phút, cách nhau dấu phẩy)<input name="nhac_truoc" value="${(x.nhac_truoc || [15]).join(", ")}"></label>
    <label>Người được nhắc (cả nick AI)${chon_nd("nguoi", x.nguoi || [S.toi.id])}</label>
    <div class="cot"><label>Công ty (MST)<input name="mst" value="${esc(x.mst || "")}"></label>${o_chon("email", "Gửi email nhắc", x.email)}</div></div>
    <label>Ghi chú<textarea name="mo_ta" rows="2">${esc(x.mo_ta || "")}</textarea></label>
    <div class="hang"><button class="nut chinh" id="luu">Lưu</button>${co ? '<button class="nut nguy" id="xoa">Xóa</button>' : ""}</div></div>`, m => {
    $("#luu", m).onclick = async () => {
      const g = n => $(`[name=${n}]`, m);
      await lam(() => api("tao_su_kien", {id: co ? x.id : undefined, tieu_de: g("tieu_de").value, bat_dau: g("bat_dau").value, ket_thuc: g("ket_thuc").value,
        lap_lai: g("lap_lai").value, nhac_truoc: g("nhac_truoc").value.split(",").map(s => parseInt(s)).filter(n => !isNaN(n)), nguoi: gia_tri_chon(g("nguoi")),
        mst: g("mst").value, email: g("email").checked, mo_ta: g("mo_ta").value, viec_id: x.viec_id || ""}), "Đã lưu lịch hẹn");
      dong_modal(); if (location.hash.startsWith("#lich")) dieu_huong();
    };
    const xo = $("#xoa", m); if (xo) xo.onclick = async () => { await lam(() => api("xoa_su_kien", {id: x.id}), "Đã xóa"); dong_modal(); dieu_huong(); };
  });
}

/* ---------- ghi chú ---------- */
async function tr_ghi_chu(el) {
  let loai = localStorage.getItem("qlcv_gc_loai") || "";
  el.innerHTML = `<div class="hang" style="margin-bottom:12px"><div class="chips" id="g-loai">${[["", "Tất cả"], ["ghi_chu", "Của người"], ["ai", "AI ghi (hạch toán, bài học)"],
    ["khach", "📣 Cần báo khách"], ["bat_thuong", "Bất thường"], ["theo_doi", "Theo dõi công ty"]].map(([k, t]) => `<span class="chip ${k === loai ? "dang" : ""}" data-l="${k}">${t}</span>`).join("")}</div>
    <input id="g-tim" placeholder="Tìm ghi chú" style="max-width:220px"><input id="g-mst" placeholder="MST" style="max-width:130px">
    <span class="gian"></span><button class="nut" id="g-dong-bo" title="Đọc nhật ký AI hạch toán + bài học ở bộ não chung">↻ Lấy ghi chú AI</button>
    <button class="nut chinh" id="g-moi">＋ Ghi chú</button></div><div class="luoi-gc" id="g-ds"></div>`;
  goi_y_mst(el);
  const tai = async () => {
    const ds = await api("ds_ghi_chu", {loai: loai || undefined, tu_khoa: $("#g-tim").value || undefined, mst: $("#g-mst").value || undefined});
    $("#g-ds").innerHTML = ds.map(g => `<div class="giay ${g.xong ? "xong" : ""}" style="background:${g.mau}" data-id="${g.id}"><h4>${g.loai === "bat_thuong" ? "⚠️ " : g.loai === "khach" ? "" : g.loai === "ai" ? "🤖 " : ""}${esc(g.tieu_de || "")}</h4>
      <div class="nd">${esc(g.noi_dung)}</div><div class="chan">${g.mst ? `<a href="#cong_ty/${g.mst}" class="nhan" onclick="event.stopPropagation()">${g.mst}</a>` : ""}
      ${g.ngay ? `<span class="nhan">📅 ${ngay_vn(g.ngay)}</span>` : ""}${g.ghim ? '<span class="nhan xanh">📌 trên màn hình</span>' : ""}<span>${esc(g.ten_tu || "")} · ${ngay_vn(g.sua_luc)}</span></div></div>`).join("")
      || '<div class="trong">Chưa có ghi chú</div>';
    $$(".giay", el).forEach(x => x.onclick = () => sua_ghi_chu(ds.find(g => g.id === x.dataset.id), tai));
  };
  $$("#g-loai .chip").forEach(c => c.onclick = () => { loai = c.dataset.l; localStorage.setItem("qlcv_gc_loai", loai); $$("#g-loai .chip").forEach(x => x.classList.toggle("dang", x === c)); tai(); });
  $("#g-tim").oninput = $("#g-mst").oninput = () => { clearTimeout(S.hg); S.hg = setTimeout(tai, 300); };
  $("#g-moi").onclick = () => sua_ghi_chu(null, tai);
  $("#g-dong-bo").onclick = async () => { const k = await lam(() => api("dong_bo_nao")); bao(`Đã lấy ${k.nhat_ky} dòng nhật ký AI, ${k.bai_hoc} bài học`); tai(); };
  S.tai_lai = tai;
  await tai();
}
function sua_ghi_chu(g, sau) {
  g = g || {mau: MAU_GC[0], loai: "ghi_chu"};
  modal(`<h3>${g.id ? "Ghi chú" : "Ghi chú mới"}</h3><div class="cot"><input name="tieu_de" placeholder="Tiêu đề" value="${esc(g.tieu_de || "")}">
    <textarea name="noi_dung" rows="8" style="background:${g.mau}">${esc(g.noi_dung || "")}</textarea>
    <div class="hang">${MAU_GC.map(c => `<span data-mau="${c}" style="width:24px;height:24px;border-radius:50%;background:${c};cursor:pointer;border:2px solid ${c === g.mau ? "#333" : "#ddd"}"></span>`).join("")}</div>
    <div class="luoi luoi3"><label>Công ty (MST)<input name="mst" value="${esc(g.mst || "")}"></label><label>Theo ngày (hiện trên lịch + nhắc)<input type="date" name="ngay" value="${(g.ngay || "").slice(0, 10)}"></label>
    <label>Loại<select name="loai">${Object.entries(LOAI_GC).map(([k, t]) => `<option value="${k}" ${k === g.loai ? "selected" : ""}>${t}</option>`).join("")}</select></label></div>
    <div class="hang">${o_chon("ghim", "📌 Dán lên màn hình máy tính", g.ghim)}${o_chon("xong", "Đã xong", g.xong)}</div>
    <div class="hang"><button class="nut chinh" id="luu">Lưu</button>${g.id ? '<button class="nut nguy" id="xoa">Xóa (thùng rác)</button>' : ""}
    ${g.id ? `<button class="nut" id="tao-viec">➜ Tạo việc từ ghi chú</button>` : ""}</div>
    ${g.id ? `<div class="mo nho">${esc(g.ten_tu || "")} · tạo ${ngay_vn(g.tao_luc)} · sửa ${ngay_vn(g.sua_luc)}</div>` : ""}</div>`, m => {
    let mau_chon = g.mau;
    $$("[data-mau]", m).forEach(s => s.onclick = () => { mau_chon = s.dataset.mau; $("[name=noi_dung]", m).style.background = mau_chon;
      $$("[data-mau]", m).forEach(x => x.style.borderColor = x === s ? "#333" : "#ddd"); });
    $("#luu", m).onclick = async () => {
      const v = n => $(`[name=${n}]`, m);
      const d = {tieu_de: v("tieu_de").value, noi_dung: v("noi_dung").value, mau: mau_chon, mst: v("mst").value.trim(), ngay: v("ngay").value, loai: v("loai").value,
        ghim: v("ghim").checked};
      if (g.id) await lam(() => api("sua_ghi_chu", {id: g.id, ...d, xong: v("xong").checked}), "Đã lưu");
      else await lam(() => api("tao_ghi_chu", {...d, tren_cung: d.ghim}), "Đã tạo ghi chú");
      dong_modal(); sau && sau();
    };
    const x = $("#xoa", m); if (x) x.onclick = async () => { await lam(() => api("xoa_ghi_chu", {id: g.id}), "Đã chuyển vào thùng rác"); dong_modal(); sau && sau(); };
    const tv = $("#tao-viec", m); if (tv) tv.onclick = () => sua_viec_moi({bang_id: "chung", mst: g.mst}, null);
  });
}

/* ---------- công ty ---------- */
async function tr_cong_ty(el, [mst]) {
  if (mst) return tr_mot_cong_ty(el, mst);
  const ds = await api("ds_cong_ty");
  el.innerHTML = `<div class="hang" style="margin-bottom:10px"><input id="ct-tim" placeholder="Tìm tên / MST" class="gian" style="max-width:320px"><span class="gian"></span>
    <button class="nut chinh" id="ct-moi">＋ Công ty</button></div><div class="the" style="padding:0;overflow:auto"><table class="bang-ds"><thead><tr><th>MST</th><th>Tên công ty</th>
    <th class="an-dt">Phụ trách</th><th>Việc mở</th><th>Ghi chú</th></tr></thead><tbody id="ct-ds"></tbody></table></div>`;
  const ve = () => { const q = $("#ct-tim").value.toLowerCase();
    $("#ct-ds").innerHTML = ds.filter(c => !q || (c.ten || "").toLowerCase().includes(q) || c.mst.includes(q)).map(c => `<tr style="cursor:pointer" data-mst="${c.mst}">
      <td>${c.mst}</td><td>${esc(c.ten || "")}${c.nguon === "nao_chung" ? ' <span class="nhan xanh">não chung</span>' : ""}</td><td class="an-dt">${esc(c.ten_phu_trach || "")}</td>
      <td>${c.so_viec || ""}</td><td>${c.so_ghi_chu || ""}</td></tr>`).join("") || '<tr><td colspan="5" class="trong">Chưa có công ty</td></tr>';
    $$("[data-mst]", el).forEach(r => r.onclick = () => { location.hash = "cong_ty/" + r.dataset.mst; }); };
  $("#ct-tim").oninput = ve; ve();
  $("#ct-moi").onclick = () => sua_cong_ty({});
}
function sua_cong_ty(c) {
  modal(`<h3>${c.mst ? "Sửa công ty" : "Công ty mới"}</h3><div class="cot"><label>MST<input name="mst" value="${esc(c.mst || "")}" ${c.mst ? "readonly" : ""}></label>
    <label>Tên công ty<input name="ten" value="${esc(c.ten || "")}"></label><label>Người phụ trách (giao việc hàng loạt tự giao cho người này)${chon_nd("phu_trach", [c.phu_trach], false)}</label>
    <label>Ghi chú chung<textarea name="ghi_chu" rows="3">${esc(c.ghi_chu || "")}</textarea></label><button class="nut chinh" id="luu">Lưu</button></div>`, m => {
    $("#luu", m).onclick = async () => { DS_CT_GOI_Y = null; const r = await lam(() => api("luu_cong_ty", {mst: $("[name=mst]", m).value, ten: $("[name=ten]", m).value,
      phu_trach: $("[name=phu_trach]", m).value, ghi_chu: $("[name=ghi_chu]", m).value}), "Đã lưu"); dong_modal(); location.hash = "cong_ty/" + r.mst; dieu_huong(); };
  });
}
async function tr_mot_cong_ty(el, mst) {
  const d = await api("theo_doi_cong_ty", {mst}), c = d.cong_ty || {mst};
  const qt = (await api("ds_quy_trinh")).find(q => q.ten.startsWith("Kiểm 6"));
  $("#tieu-de-trang").textContent = c.ten || mst;
  el.innerHTML = `<div class="hang" style="margin-bottom:12px"><a class="nut" href="#cong_ty">← Danh sách</a><h3 style="margin:0">${esc(c.ten || "")} <span class="mo">· MST ${mst}</span></h3>
    <span class="gian"></span><button class="nut" id="ct-sua">Sửa</button>${qt ? '<button class="nut" id="ct-6">☑ Kiểm 6 nhóm kỳ này</button>' : ""}
    <button class="nut" id="ct-gc">＋ Ghi chú theo dõi</button><button class="nut chinh" id="ct-viec">＋ Việc</button></div>
    <div class="luoi luoi2"><div class="the"><h3>📌 Việc (${(d.viec || []).length})</h3>${bang_viec_gon(d.viec)}</div>
    <div class="the"><h3>📝 Ghi chú, AI hạch toán, bài học, bất thường (${(d.ghi_chu || []).length})</h3>${(d.ghi_chu || []).map(g => `<div class="giay" style="background:${g.mau};min-height:0;margin-bottom:8px" data-gc="${g.id}">
      <h4>${g.loai === "bat_thuong" ? "⚠️ " : g.loai === "khach" ? "" : g.loai === "ai" ? "🤖 " : ""}${esc(g.tieu_de || "")}</h4><div class="nd">${esc(g.noi_dung)}</div>
      <div class="chan">${esc(g.ten_tu || "")} · ${ngay_vn(g.sua_luc)}</div></div>`).join("") || '<div class="mo">Chưa có</div>'}</div>
    <div class="the"><h3>📅 Lịch hẹn</h3>${(d.su_kien || []).map(s => `<div>${ngay_vn(s.bat_dau)} – ${esc(s.tieu_de)}</div>`).join("") || '<div class="mo">Chưa có</div>'}</div>
    <div class="the"><h3>🧠 Tri thức ở bộ não chung</h3>${(d.kien_thuc_nao_chung || []).slice(-15).reverse().map(k => `<div style="padding:3px 0;border-bottom:1px solid #f2f2f2">
      <span class="nhan">${esc(k.chu_de || "")}</span><span class="mo nho">${esc(k.nguon || "")} · ${ngay_vn(k.luc)}</span><div class="nho">${esc(String(k.noi_dung || "").slice(0, 300))}</div></div>`).join("")
      || '<div class="mo">Chưa có</div>'}</div></div>`;
  gan_mo_viec(el);
  $("#ct-sua").onclick = () => sua_cong_ty(c);
  $("#ct-viec").onclick = () => sua_viec_moi({bang_id: "chung", mst, nguoi_lam: c.phu_trach ? [c.phu_trach] : [S.toi.id]}, () => dieu_huong());
  $("#ct-gc").onclick = () => sua_ghi_chu({mau: "#d7f5d7", loai: "theo_doi", mst}, () => dieu_huong());
  const k6 = $("#ct-6"); if (k6) k6.onclick = async () => { const t = new Date();
    await lam(() => api("tao_viec", {tieu_de: `Kiểm 6 nhóm – ${c.ten || mst} – tháng ${t.getMonth() + 1}/${t.getFullYear()}`, mst, quy_trinh_id: qt.id, bang_id: "chung",
      nguoi_lam: c.phu_trach ? [c.phu_trach] : [S.toi.id]}), "Đã tạo việc kiểm 6 nhóm"); dieu_huong(); };
  $$("[data-gc]", el).forEach(x => x.onclick = () => sua_ghi_chu(d.ghi_chu.find(g => g.id === x.dataset.gc), () => dieu_huong()));
}

/* ---------- hạn nộp ---------- */
async function tr_han_nop(el) {
  const [hn, ct] = await Promise.all([api("ds_han_nop"), api("ds_cong_ty")]);
  const t = new Date();
  el.innerHTML = `<div class="luoi luoi2"><div class="the"><h3>Danh mục hạn chung <button class="nut nho" id="hn-moi">＋ Thêm</button></h3>
    <table class="bang-ds"><thead><tr><th></th><th>Báo cáo / nghĩa vụ</th><th>Kỳ</th><th>Hạn</th></tr></thead><tbody>${hn.map(h => `<tr><td><input type="checkbox" value="${h.id}" class="hn-chon"></td>
    <td>${esc(h.ten)}<div class="mo nho">${esc(h.nhom || "")}</div></td><td>${{thang: "Tháng", quy: "Quý", nam: "Năm"}[h.ky] || h.ky}</td><td>${esc(h.mo_ta || "")}</td></tr>`).join("")}</tbody></table>
    <p class="mo nho">Hạn rơi vào thứ 7 / chủ nhật tự lùi sang thứ 2. Ngày lễ: sửa tay hạn trên việc.</p></div>
    <div class="the"><h3>Giao việc hàng loạt</h3><div class="cot"><div class="luoi luoi3"><label>Năm<input type="number" name="nam" value="${t.getFullYear()}"></label>
    <label>Tháng (kỳ tháng)<input type="number" name="thang" min="1" max="12" value="${t.getMonth() || 12}"></label>
    <label>Quý (kỳ quý)<input type="number" name="quy" min="1" max="4" value="${Math.floor(((t.getMonth() + 11) % 12) / 3) + 1}"></label></div>
    <label>Công ty (bỏ chọn hết = mọi công ty)<select name="mst" multiple size="8">${ct.map(c => `<option value="${c.mst}">${c.mst} – ${esc(c.ten || "")}</option>`).join("")}</select></label>
    <label>Người làm (bỏ trống = người phụ trách từng công ty)${chon_nd("nguoi_lam", [])}</label>
    <div class="hang"><button class="nut" id="hn-thu">Xem trước</button><button class="nut chinh" id="hn-giao">Giao việc</button></div><div id="hn-kq"></div></div></div></div>`;
  const chay = async (thu) => {
    const ids = $$(".hn-chon:checked", el).map(c => c.value);
    if (!ids.length) return bao("Chọn ít nhất một hạn nộp ở danh mục", 1);
    let ms = gia_tri_chon($("[name=mst]", el)); if (!ms.length) ms = ct.map(c => c.mst);
    if (!ms.length) return bao("Chưa có công ty – thêm ở mục Công ty", 1);
    const nl = gia_tri_chon($("[name=nguoi_lam]", el)), nam = +$("[name=nam]", el).value, kq = {so_tao: 0, viec: [], bo_qua: []};
    for (const ky of ["thang", "quy", "nam"]) {
      const nhom = ids.filter(i => (hn.find(h => h.id === i) || {}).ky === ky); if (!nhom.length) continue;
      const r = await lam(() => api("giao_hang_loat", {han_nop_ids: nhom, mst_list: ms, nam, so: ky === "thang" ? +$("[name=thang]", el).value : ky === "quy" ? +$("[name=quy]", el).value : null,
        nguoi_lam: nl.length ? nl : null, chay_thu: thu}));
      kq.so_tao += r.so_tao; kq.viec.push(...(r.viec || [])); kq.bo_qua.push(...(r.bo_qua || []));
    }
    $("#hn-kq").innerHTML = `<p><b>${thu ? "Sẽ tạo" : "Đã tạo"} ${kq.so_tao} việc</b>${kq.bo_qua.length ? ` · bỏ qua ${kq.bo_qua.length} (đã có)` : ""}</p>
      <table class="bang-ds"><tbody>${kq.viec.slice(0, 200).map(v => `<tr><td>${v.ma || ""}</td><td>${esc(v.tieu_de)}<div class="mo nho">${esc(v.cong_ty || v.mst || "")}</div></td>
      <td>${ngay_vn(v.han)}</td><td>${(v.nguoi_lam || []).map(ten_nd).join(", ")}</td></tr>`).join("")}</tbody></table>`;
    if (!thu) bao(`Đã giao ${kq.so_tao} việc vào bảng "Kê khai & báo cáo thuế"`);
  };
  $("#hn-thu").onclick = () => chay(true);
  $("#hn-giao").onclick = async () => { if (await hoi("Tạo việc cho các công ty và kỳ đã chọn?")) chay(false); };
  $("#hn-moi").onclick = () => modal(`<h3>Hạn nộp mới</h3><div class="cot"><label>Tên<input name="ten"></label><label>Nhóm<input name="nhom" value="Thuế"></label>
    <label>Kỳ<select name="ky"><option value="thang">Tháng</option><option value="quy">Quý</option><option value="nam">Năm</option></select></label>
    <label>Quy tắc hạn: ngay:20:1 = ngày 20 tháng sau · cuoi_thang:1 = cuối tháng sau kỳ · ngay_nam:1:30:0 = 30/01 năm đó<input name="quy_tac" value="ngay:20:1"></label>
    <label>Mô tả<input name="mo_ta"></label><button class="nut chinh" id="luu">Lưu</button></div>`, m => {
    $("#luu", m).onclick = async () => { const v = n => $(`[name=${n}]`, m).value;
      await lam(() => api("luu_han_nop", {ten: v("ten"), nhom: v("nhom"), ky: v("ky"), quy_tac: v("quy_tac"), mo_ta: v("mo_ta")}), "Đã thêm"); dong_modal(); dieu_huong(); };
  });
}

/* ---------- báo cáo ---------- */
async function tr_bao_cao(el) {
  const t = new Date();
  el.innerHTML = `<div class="hang" style="margin-bottom:12px"><label>Từ<input type="date" id="bc-tu" value="${iso(new Date(t.getFullYear(), t.getMonth(), 1))}"></label>
    <label>Đến<input type="date" id="bc-den" value="${iso(new Date(t.getFullYear(), t.getMonth() + 1, 0))}"></label><button class="nut chinh" id="bc-xem" style="align-self:flex-end">Xem</button></div><div id="bc-kq"></div>`;
  const xem = async () => {
    const r = await api("bao_cao", {tu_ngay: $("#bc-tu").value, den_ngay: $("#bc-den").value});
    $("#bc-kq").innerHTML = `<div class="the" style="overflow:auto"><h3>Theo người (${r.tong} việc)</h3><table class="bang-ds"><thead><tr><th>Người</th><th>Tổng</th><th>Xong</th><th>Đúng hạn</th>
      <th>Trễ hạn</th><th>Quá hạn chưa xong</th><th>Đang làm</th><th>Tỷ lệ đúng hạn</th></tr></thead><tbody>${(r.theo_nguoi || []).map(n => `<tr><td>${esc(n.nguoi)}</td><td>${n.tong}</td>
      <td>${n.xong}</td><td>${n.dung_han}</td><td class="${n.tre_han ? "loi" : ""}">${n.tre_han}</td><td class="${n.qua_han_chua_xong ? "loi" : ""}">${n.qua_han_chua_xong}</td>
      <td>${n.dang_lam}</td><td>${n.xong ? Math.round(100 * n.dung_han / n.xong) + "%" : "—"}</td></tr>`).join("")}</tbody></table></div>
      <div class="the" style="margin-top:12px"><h3>Quá hạn</h3>${bang_viec_gon(r.qua_han)}</div>
      <div class="the" style="margin-top:12px;overflow:auto"><h3>📊 KPI & đánh giá nhân viên</h3><div class="mo nho" id="kpi-ct"></div><div id="kpi"></div></div>`;
    gan_mo_viec(el);
    const k = await api("kpi", {tu_ngay: $("#bc-tu").value, den_ngay: $("#bc-den").value}), qt = S.toi.vai_tro === "quan_tri";
    $("#kpi-ct").textContent = "Điểm 100 = " + k.cong_thuc;
    const mau = x => ({A: "xanh", B: "luc", C: "", D: "do"})[x] || "", XL = {A: "Xuất sắc", B: "Tốt", C: "Đạt", D: "Cần cải thiện"};
    $("#kpi").innerHTML = k.theo_nguoi.length ? `<table class="bang-ds"><thead><tr><th>Người</th><th>Điểm</th><th>Xếp loại</th><th>Việc</th><th>Xong</th><th>Đúng hạn</th>
      <th>Trễ (TB ngày)</th><th>Quá hạn chưa xong</th><th>Đánh giá</th><th></th></tr></thead><tbody>${k.theo_nguoi.map((n, i) => `<tr><td>${esc(n.nguoi)}</td>
      <td><b>${n.da_danh_gia ? n.da_danh_gia.diem : n.diem}</b></td><td><span class="nhan ${mau(n.da_danh_gia ? n.da_danh_gia.xep_loai : n.xep_loai)}">${n.da_danh_gia ? n.da_danh_gia.xep_loai + " · " + esc(XL[n.da_danh_gia.xep_loai] || "") : n.xep_loai + " · " + esc(n.xep_loai_ten)}</span></td>
      <td>${n.tong}</td><td>${n.xong} (${n.ty_le_xong}%)</td><td>${n.dung_han} (${n.ty_le_dung_han}%)</td><td class="${n.tre_han ? "loi" : ""}">${n.tre_han}${n.tre_han ? " (" + n.tre_tb_ngay + ")" : ""}</td>
      <td class="${n.qua_han_chua_xong ? "loi" : ""}">${n.qua_han_chua_xong}</td><td class="nho" style="max-width:380px">${esc((n.da_danh_gia ? n.da_danh_gia.nhan_xet : n.nhan_xet_goi_y)).slice(0, 220)}${n.da_danh_gia ? `<div class="mo">đã lưu bởi ${esc(n.da_danh_gia.ten_boi || "")} · ${ngay_vn(n.da_danh_gia.luc)}</div>` : '<div class="mo">gợi ý tự động – chưa lưu</div>'}</td>
      <td>${qt ? `<button class="nut nho" data-dg="${i}">✎ Đánh giá</button>` : ""}</td></tr>`).join("")}</tbody></table>` : '<div class="trong">Chưa có việc giao cho ai trong kỳ</div>';
    $$("[data-dg]", el).forEach(b => b.onclick = () => { const n = k.theo_nguoi[+b.dataset.dg];
      modal(`<h3>Đánh giá ${esc(n.nguoi)} · ${esc(k.tu_ngay)} – ${esc(k.den_ngay)}</h3><div class="mo nho">KPI tự tính: ${n.diem} điểm (${n.xep_loai} · ${esc(n.xep_loai_ten)}) –
        ${n.tong} việc, xong ${n.xong}, đúng hạn ${n.dung_han}, trễ ${n.tre_han}, quá hạn chưa xong ${n.qua_han_chua_xong}</div>
        <div class="cot"><label>Điểm (sửa được)<input type="number" min="0" max="100" step="0.5" name="diem" value="${n.da_danh_gia ? n.da_danh_gia.diem : n.diem}"></label>
        <label>Nhận xét, đánh giá<textarea name="nx" rows="8">${esc(n.da_danh_gia ? n.da_danh_gia.nhan_xet : n.nhan_xet_goi_y)}</textarea></label>
        <div class="mo nho">Việc trong kỳ: ${n.viec.map(v => esc(v.ma + " " + v.tieu_de + (v.cot === "xong" ? " ✓" : v.tinh_han === "qua_han" ? " ⚠" : ""))).join(" · ")}</div>
        <div class="hang"><button class="nut" id="dg-goi-y">↺ Dùng gợi ý tự động</button><span class="gian"></span><button class="nut chinh" id="dg-luu">Lưu đánh giá</button></div></div>`, m => {
        $("#dg-goi-y", m).onclick = () => { $("[name=nx]", m).value = n.nhan_xet_goi_y; $("[name=diem]", m).value = n.diem; };
        $("#dg-luu", m).onclick = async () => { const r = await lam(() => api("luu_danh_gia", {nguoi_id: n.nguoi_id, tu_ngay: k.tu_ngay, den_ngay: k.den_ngay,
          nhan_xet: $("[name=nx]", m).value, diem: $("[name=diem]", m).value}), "Đã lưu đánh giá – người được đánh giá nhận thông báo");
          if (r) { dong_modal(); xem(); } };
      }); });
  };
  $("#bc-xem").onclick = xem; await xem();
}

/* ---------- hướng dẫn ---------- */
const LENH_TAO_ONLINE = "Tạo bản online Quản lý công việc trên tài khoản Claude này: gọi MCP quan-ly-cong-viec " +
  "dong_bo hanh_dong=online_tao rồi làm đúng các bước trả về (cả bước 6: đặt tác vụ định kỳ tự tạo / cập nhật bản online " +
  "khi đổi tài khoản), xong gọi dong_bo hanh_dong=online_luu với link artifact mới.";
const chep_lenh_online = (khi_loi) => navigator.clipboard.writeText(LENH_TAO_ONLINE)
  .then(() => bao("Đã sao chép – dán vào ứng dụng Claude, thẻ Code"), khi_loi);
async function tr_huong_dan(el) {
  const qt = S.toi.vai_tro === "quan_tri", the = (tieu_de, noi_dung) => `<div class="the" style="margin-bottom:12px"><h3>${tieu_de}</h3>${noi_dung}</div>`;
  el.innerHTML = `<div style="max-width:900px">
  ${the("☁ Bản online trên Claude – cài máy khác, đổi tài khoản Claude", `
    <p>Bản online là trang của phần mềm này nằm trong mục <b>Artifacts</b> của Claude, mở được ở mọi nơi không cần cài.
      Artifacts thuộc <b>từng tài khoản Claude</b>: đổi tài khoản thì thư viện là của tài khoản khác (bản cũ vẫn còn ở tài khoản cũ).
      Phần mềm lo việc này bằng một <b>tác vụ định kỳ trong ứng dụng Claude</b>: mỗi sáng (~8:30) kiểm tra tài khoản đang đăng nhập –
      chưa có bản online thì tạo, có rồi thì cập nhật phần mã đã đổi. Chỉ đưa mã lên, không đưa dữ liệu công ty.</p>
    <div id="hd-tt" class="mo nho" style="margin:8px 0"></div>
    <h4 style="margin:10px 0 4px">Máy mới (đã có Claude Desktop, tài khoản Pro) – làm MỘT lần mỗi máy</h4>
    <ol style="margin:0 0 0 20px;line-height:1.7">
      <li>Cài phần mềm bằng bộ cài mới nhất, mở phần mềm một lần bằng lối tắt trên Desktop (phần mềm tự nối với Claude).</li>
      <li>Bấm <b>Sao chép lệnh</b> dưới đây (hoặc bấm vào giấy nhớ "☁ Bản online…" phần mềm tự bật mỗi ngày khi máy chưa đặt).</li>
      <li>Mở ứng dụng Claude → thẻ <b>Code</b> → dán lệnh, gửi. (Thẻ Chat không đọc được tệp trên máy nên không tạo được.)</li>
      <li>Claude tạo bản online cho tài khoản đang dùng, lưu link vào phần mềm (nút Online, lối tắt "(online)" trên Desktop)
        và đặt tác vụ định kỳ. Từ đó máy này không phải làm lại, giấy nhớ thôi bật.</li></ol>
    <h4 style="margin:10px 0 4px">Đổi tài khoản Claude trên máy đã làm bước trên</h4>
    <p>Không phải làm gì: sáng hôm sau tác vụ tự tạo bản online cho tài khoản mới. Muốn có ngay: ứng dụng Claude → mục
      <b>Đã lên lịch</b> → tác vụ "Quản lý công việc – tự tạo / cập nhật bản online" → <b>Chạy ngay</b>.</p>
    <h4 style="margin:10px 0 4px">Lưu ý</h4>
    <ul style="margin:0 0 0 20px;line-height:1.7">
      <li>Tác vụ chỉ chạy khi ứng dụng Claude đang mở (đóng lúc đến giờ thì chạy khi mở lại); mỗi lần tốn một ít lượt dùng Claude.</li>
      <li>Bản online của tài khoản mới tải bộ chạy Python từ mạng (lần đầu có thể chậm), trừ khi tài khoản chính đã chia sẻ
        bản online gốc cho tài khoản đó.</li>
      <li>Bản online của mỗi tài khoản chỉ chủ tài khoản thấy. Dữ liệu giữa bản cài và bản online chuyển qua
        Cấu hình → Đồng bộ với bản online.</li>
      <li>Tắt tác vụ: mục Đã lên lịch trong ứng dụng Claude. Tắt giấy nhớ nhắc: cấu hình nhac_cai_online = false.</li></ul>
    ${ON() ? '<div class="mo nho" style="margin-top:8px">Bạn đang ở bản online – các bước trên làm ở máy cài phần mềm.</div>'
      : `<div class="hang" style="margin-top:10px"><button class="nut chinh" id="hd-chep">📋 Sao chép lệnh tạo bản online cho Claude</button>
      ${qt ? '<a class="nut" href="#cau_hinh">⚙️ Mở Cấu hình (lưu link bằng tay)</a>' : ""}</div>
      <textarea id="hd-lenh" rows="3" style="width:100%;margin-top:6px" readonly>${esc(LENH_TAO_ONLINE)}</textarea>`}`)}
  ${the("🤖 Giao thẻ việc cho AI – đến hẹn AI tự làm", `<ol style="margin:0 0 0 20px;line-height:1.7">
      <li>Mở thẻ → mục <b>Tự động khi đến hẹn</b> → <b>＋ Đặt lệnh tự động</b>.</li>
      <li>Phần mềm: <b>🤖 AI tự làm</b>; AI làm việc: Claude Code / Codex (ChatGPT) / Antigravity (hiện "đã cài / chưa cài").</li>
      <li>Chạy lúc: bỏ trống = theo hạn thẻ (hạn chỉ có ngày thì 08:00). Tham số: {"yeu_cau": "dặn thêm AI"} – không bắt buộc.</li>
      <li>Đến giờ AI tự đọc thẻ (công ty, MST, mô tả, việc cần làm, trao đổi gần đây), tự chọn phần mềm và công cụ MCP để làm.
        Ghi MISA / HTKK / hóa đơn / email chỉ chạy thử hoặc nháp.</li>
      <li>Báo cáo của AI ghi vào thẻ, người làm và người giao được báo. Thẻ không tự sang Xong – người kiểm rồi đánh Xong.</li></ol>`)}
  ${the("⚠️ Việc quá hạn chưa xong", `<p>Mỗi ngày một lần người làm và người giao được báo, giấy nhớ bật ngay trên màn hình
      ("⚠️ CVxxxx QUÁ HẠN n ngày – chưa xong", kèm email nếu đã cấu hình). Thẻ có giờ hạn: quá giờ là báo ngay.
      Ai có hơn 3 việc quá hạn nhận một giấy nhớ gộp, bấm vào mở Báo cáo. Nhóm chat chỉ báo ngày đầu quá hạn.</p>`)}
  ${the("📊 Chấm KPI và đánh giá nhân viên", `<ul style="margin:0 0 0 20px;line-height:1.7">
      <li>Báo cáo → chọn kỳ → bảng <b>KPI & đánh giá nhân viên</b>.</li>
      <li>Điểm 100 = 40 hoàn thành + 30 đúng hạn + 20 không để quá hạn + 10 tiến độ việc cần làm; việc gấp ×1,6, cao ×1,3,
        vừa ×1, thấp ×0,8. Xếp loại A ≥ 85 Xuất sắc · B ≥ 70 Tốt · C ≥ 50 Đạt · D dưới 50 Cần cải thiện.</li>
      <li>Quản trị bấm <b>✎ Đánh giá</b>: sửa điểm, sửa nhận xét viết sẵn, lưu – người được đánh giá nhận thông báo.
        Nhân viên chỉ xem KPI của mình, không tự đánh giá.</li>
      <li>Nhờ Claude viết đánh giá kỹ hơn: Claude đọc số liệu bằng MCP (lenh ten=kpi).</li></ul>`)}
  </div>`;
  const c = $("#hd-chep", el); if (c) c.onclick = () => chep_lenh_online(() => $("#hd-lenh", el).select());
  if (!ON() && qt) api("dong_bo_online", {hanh_dong: "trang_thai"}).then(t => { $("#hd-tt", el).innerHTML =
    (t.co_tac_vu ? "✅ Máy này đã đặt tác vụ tự tạo / cập nhật bản online." : "⚠ Máy này CHƯA đặt tác vụ – làm các bước dưới đây.") +
    ` Bản online máy này đang dùng: ${t.online_url ? `<a href="${esc(t.online_url)}" target="_blank" rel="noopener">${esc(t.online_url)}</a>` : "chưa có"}` +
    (t.ban_di_kem ? "" : " · <b>thiếu bản online đi kèm – cài lại bằng bộ cài mới</b>"); }).catch(() => {});
}

/* ---------- quy trình mẫu ---------- */
async function tr_quy_trinh(el) {
  const ds = await api("ds_quy_trinh"), qt = S.toi.vai_tro === "quan_tri";
  el.innerHTML = `<div class="hang" style="margin-bottom:12px"><span class="gian mo">Quy trình mẫu = checklist gắn vào việc khi tạo (vd Kiểm 6 nhóm từng công ty)</span>
    ${qt ? '<button class="nut chinh" id="qt-moi">＋ Quy trình</button>' : ""}</div><div class="luoi luoi2">${ds.map(q => `<div class="the" data-qt="${q.id}" style="cursor:pointer">
    <h3>🔁 ${esc(q.ten)}</h3><div class="mo nho">${esc(q.mo_ta || "")}</div>${(q.buoc || []).map((b, i) => `<div class="nho">${i + 1}. ${esc(typeof b === "string" ? b : b.ten)}</div>`).join("")}</div>`).join("")
    || '<div class="trong">Chưa có</div>'}</div>`;
  const sua = q => modal(`<h3>Quy trình mẫu</h3><div class="cot"><label>Tên<input name="ten" value="${esc(q.ten || "")}"></label><label>Mô tả<input name="mo_ta" value="${esc(q.mo_ta || "")}"></label>
    <label>Các bước (mỗi dòng một bước)<textarea name="buoc" rows="8">${(q.buoc || []).map(b => typeof b === "string" ? b : b.ten).join("\n")}</textarea></label>
    <button class="nut chinh" id="luu">Lưu</button></div>`, m => {
    $("#luu", m).onclick = async () => { await lam(() => api("luu_quy_trinh", {id: q.id, ten: $("[name=ten]", m).value, mo_ta: $("[name=mo_ta]", m).value,
      buoc: $("[name=buoc]", m).value.split("\n").map(s => s.trim()).filter(Boolean)}), "Đã lưu"); dong_modal(); dieu_huong(); };
  });
  if (qt) { $("#qt-moi").onclick = () => sua({}); $$("[data-qt]", el).forEach(x => x.onclick = () => sua(ds.find(q => q.id === x.dataset.qt))); }
}

/* ---------- mục tiêu ---------- */
async function tr_muc_tieu(el) {
  const ds = await api("ds_muc_tieu");
  el.innerHTML = `<div class="hang" style="margin-bottom:12px"><span class="gian mo">Mục tiêu và kết quả then chốt – gắn việc vào mục tiêu qua MCP hoặc ô mục tiêu của việc</span>
    <button class="nut chinh" id="mt-moi">＋ Mục tiêu</button></div><div class="luoi luoi2">${ds.map(m => `<div class="the" data-mt="${m.id}" style="cursor:pointer">
    <h3>🎯 ${esc(m.ten)} <span class="mo nho">${esc(m.ky || "")}</span></h3><div class="thanh-tien" style="height:8px"><i style="width:${m.tien_do || 0}%"></i></div>
    <div class="mo nho" style="margin:4px 0">${m.tien_do || 0}% · ${m.so_xong || 0}/${m.so_viec || 0} việc</div>${(m.ket_qua_then_chot || []).map(k => `<div class="nho">• ${esc(k.ten)}: ${k.dat}/${k.chi_tieu}</div>`).join("")}</div>`).join("")
    || '<div class="trong">Chưa có mục tiêu</div>'}</div>`;
  const sua = m => modal(`<h3>Mục tiêu</h3><div class="cot"><label>Tên<input name="ten" value="${esc(m.ten || "")}"></label><label>Kỳ<input name="ky" value="${esc(m.ky || "")}" placeholder="Quý 1/2027"></label>
    <label>Kết quả then chốt (mỗi dòng: tên | chỉ tiêu | đạt)<textarea name="kr" rows="5">${(m.ket_qua_then_chot || []).map(k => `${k.ten} | ${k.chi_tieu} | ${k.dat}`).join("\n")}</textarea></label>
    <button class="nut chinh" id="luu">Lưu</button></div>`, mm => {
    $("#luu", mm).onclick = async () => { const kr = $("[name=kr]", mm).value.split("\n").map(x => x.split("|").map(s => s.trim())).filter(x => x[0]).map(([ten, ct, d]) => ({ten, chi_tieu: +ct || 1, dat: +d || 0}));
      await lam(() => api("luu_muc_tieu", {id: m.id, ten: $("[name=ten]", mm).value, ky: $("[name=ky]", mm).value, ket_qua_then_chot: kr}), "Đã lưu"); dong_modal(); dieu_huong(); };
  });
  $("#mt-moi").onclick = () => sua({});
  $$("[data-mt]", el).forEach(x => x.onclick = () => sua(ds.find(m => m.id === x.dataset.mt)));
}

/* ---------- tìm file ---------- */
async function tr_tim_file(el) {
  const noi = await api("noi_tim_mac_dinh");
  el.innerHTML = `<div class="the"><div class="hang"><input id="tf-q" class="gian" placeholder="Từ khóa (không cần dấu): vd hop dong 2026 minh an">${o_chon("tf_nd", "tìm cả nội dung", false)}
    <input id="tf-duoi" placeholder="đuôi: pdf, xlsx" style="width:140px"><button class="nut chinh" id="tf-tim">Tìm</button></div>
    <p class="mo nho">Tìm ở: ${(noi || []).map(esc).join(" · ")} (thêm thư mục ở Cấu hình). Chỉ tìm trên máy chủ.</p><div id="tf-kq"></div></div>`;
  const tim = async () => {
    $("#tf-kq").innerHTML = '<div class="trong">Đang tìm…</div>';
    const r = await lam(() => api("tim_file", {tu_khoa: $("#tf-q").value, noi_dung: $("[name=tf_nd]", el).checked, duoi: tach_nhan($("#tf-duoi").value)}));
    $("#tf-kq").innerHTML = `<p>${r.so_file} file${r.het_gio ? " (dừng vì quá thời gian – thu hẹp từ khóa)" : ""}</p><table class="bang-ds"><tbody>${(r.file || []).map(f => `<tr><td><b>${esc(f.ten)}</b>
      <div class="mo nho">${esc(f.duong_dan)}</div></td><td class="an-dt">${((f.kich_thuoc || 0) / 1024).toFixed(0)} KB</td><td>${esc(f.sua_luc || "")}</td></tr>`).join("")}</tbody></table>`;
  };
  $("#tf-tim").onclick = tim; $("#tf-q").onkeydown = e => { if (e.key === "Enter") tim(); };
}

/* ---------- thùng rác ---------- */
async function tr_thung_rac(el) {
  const r = await api("thung_rac"), qt = S.toi.vai_tro === "quan_tri";
  const nut_xoa = (k, id) => qt ? ` <button class="nut nho nguy" data-${k}="${id}">Xóa hẳn</button>` : "";
  const so = (r.viec || []).length + (r.ghi_chu || []).length;
  el.innerHTML = `${qt && so ? `<div class="hang" style="margin-bottom:12px"><span class="mo gian">Xóa hẳn = mất vĩnh viễn, không khôi phục được.</span>
    <button class="nut nguy" id="tr-don">🗑️ Dọn sạch thùng rác (${so})</button></div>` : ""}<div class="luoi luoi2"><div class="the"><h3>Việc</h3>${(r.viec || []).map(v => `<div class="hang" style="padding:3px 0"><span class="gian">${v.ma} ${esc(v.tieu_de)}</span>
    <button class="nut nho" data-kv="${v.id}">Khôi phục</button>${nut_xoa("xv", v.id)}</div>`).join("") || '<div class="mo">Trống</div>'}</div>
    <div class="the"><h3>Ghi chú</h3>${(r.ghi_chu || []).map(g => `<div class="hang" style="padding:3px 0"><span class="gian">${esc(g.tieu_de || (g.noi_dung || "").slice(0, 60))}</span>
    <button class="nut nho" data-kg="${g.id}">Khôi phục</button>${nut_xoa("xg", g.id)}</div>`).join("") || '<div class="mo">Trống</div>'}</div></div>`;
  $$("[data-kv]", el).forEach(b => b.onclick = async () => { await lam(() => api("khoi_phuc_viec", {vid: b.dataset.kv}), "Đã khôi phục"); dieu_huong(); });
  $$("[data-kg]", el).forEach(b => b.onclick = async () => { await lam(() => api("khoi_phuc_ghi_chu", {id: b.dataset.kg}), "Đã khôi phục"); dieu_huong(); });
  $$("[data-xv]", el).forEach(b => b.onclick = async () => { if (!await hoi("Xóa hẳn việc này (cả bình luận)? Không khôi phục được.")) return;
    await lam(() => api("xoa_han_viec", {vid: b.dataset.xv}), "Đã xóa hẳn"); dieu_huong(); });
  $$("[data-xg]", el).forEach(b => b.onclick = async () => { if (!await hoi("Xóa hẳn ghi chú này? Không khôi phục được.")) return;
    await lam(() => api("xoa_han_ghi_chu", {id: b.dataset.xg}), "Đã xóa hẳn"); dieu_huong(); });
  const d = $("#tr-don", el);
  if (d) d.onclick = async () => { if (!await hoi(`Xóa hẳn toàn bộ ${so} mục trong thùng rác? Không khôi phục được.`)) return;
    await lam(() => api("don_thung_rac"), "Đã dọn sạch thùng rác"); dieu_huong(); };
}

/* ---------- cấu hình ---------- */
async function tr_cau_hinh(el) {
  const qt = S.toi.vai_tro === "quan_tri", tt = await api("thong_tin");
  const [cfg, em, nguoi] = qt ? await Promise.all([api("cau_hinh"), api("thong_tin_email"), api("ds_nguoi", {ca_an: true})]) : [{}, {}, []];
  el.innerHTML = `<div class="cot" style="max-width:1100px">
  <div class="the"><h3>👤 Tài khoản của tôi</h3><div class="hang"><span class="hang">${anh(S.toi.id, S.toi.ten)} <b>${esc(S.toi.ten)}</b> · ${qt ? "quản trị" : "nhân viên"}</span>
    <input type="password" id="pin-moi" placeholder="Mã PIN mới (đăng nhập từ máy khác / điện thoại)" inputmode="numeric" autocomplete="new-password"><button class="nut" id="doi-pin">Đặt PIN</button></div>
    <div class="hang" style="margin-top:8px"><input type="email" id="email-toi" class="gian" value="${esc(S.toi.email || "")}" placeholder="Email của tôi – để bạn bè / nick Claude tìm và kết bạn">
    <button class="nut" id="luu-email">Lưu email</button></div>
    <div class="hang" style="margin-top:8px"><input id="ten-toi" class="gian" value="${esc(S.toi.ten || "")}" placeholder="Tên của tôi – hiện trong chat, bảng việc">
    <button class="nut" id="luu-ten">Đổi tên</button></div></div>
  ${tt.dia_phuong ? `<div class="the" id="he-thong"><h3>🧩 Hệ thống & tài khoản AI <button class="nut nho" id="ht-lai">Kiểm tra lại</button></h3><div id="ht-than" class="mo">Đang kiểm tra…</div></div>` : ""}
  ${qt ? `<div class="the"><h3>👥 Người dùng & nick AI <button class="nut nho" id="nd-moi">＋ Thêm</button></h3><div style="overflow:auto"><table class="bang-ds"><thead><tr><th>Tên</th><th>Loại</th><th>Vai trò</th>
    <th class="an-dt">Email (nhận nhắc việc)</th><th>PIN</th><th></th></tr></thead><tbody>${nguoi.map(n => `<tr class="${n.an ? "mo" : ""}"><td>${anh(n.id, n.ten, 1)} ${esc(n.ten)}</td>
    <td>${n.loai === "ai" ? "🤖 AI" : "Người"}</td><td>${n.vai_tro}</td><td class="an-dt">${esc(n.email || "")}</td><td>${n.co_pin ? "✔" : "—"}</td><td><button class="nut nho" data-nd="${n.id}">Sửa</button></td></tr>`).join("")}</tbody></table></div></div>
  <div class="the"><h3>🌐 Mạng LAN & điện thoại</h3><div class="dong-cfg">${o_chon("cho_lan", "Cho máy khác trong mạng LAN / điện thoại dùng (cùng Wi-Fi) – cần khởi động lại phần mềm", cfg.cho_lan)}
    <span class="tt">${tt.lan ? `Địa chỉ cho máy khác: <b>${esc(tt.lan)}</b> (đăng nhập tên + PIN)` : "Đang chỉ cho máy này"}</span></div>
    <p class="mo nho">Máy khác: mở địa chỉ trên trong trình duyệt. Hoặc cài phần mềm ở máy trạm và tạo %LOCALAPPDATA%\\QuanLyCongViec\\ket_noi.json {"may_chu": "http://IP-máy-chủ:8770", "token": "…"}.</p></div>
  <div class="the"><h3>✉️ Email nhắc việc (SMTP)</h3><div class="luoi luoi3"><label>Máy chủ SMTP<input id="em-mc" value="${esc(em.may_chu || "smtp.gmail.com")}"></label>
    <label>Cổng<input id="em-cong" value="${em.cong || 587}"></label><label>Tài khoản<input id="em-tk" value="${esc(em.tai_khoan || "")}"></label>
    <label>Gửi từ<input id="em-tu" value="${esc(em.gui_tu || "")}"></label><label>Mật khẩu ứng dụng (bạn tự gõ; lưu mã hóa trên máy, không hiện lại)
    <input id="em-mk" type="password" autocomplete="new-password" placeholder="${em.co_mat_khau ? "•••• đã lưu – để trống nếu không đổi" : ""}"></label>
    <div class="cot">${o_chon("em_ssl", "SSL (cổng 465)", em.ssl)}${o_chon("em_bat", "Bật gửi email nhắc", em.bat)}</div></div>
    <div class="hang" style="margin-top:8px"><button class="nut chinh" id="em-luu">Lưu email</button><button class="nut" id="em-thu">Gửi thử tới email của tôi</button></div></div>
  <div class="the"><h3>🔔 Nhắc việc & tìm file</h3><div class="luoi luoi3"><label>Giờ nhắc hạn việc mỗi ngày<input type="number" id="gio-nhac" min="0" max="23" value="${cfg.gio_nhac_han ?? 8}"></label>
    <label>Thư mục tìm file thêm (mỗi dòng một thư mục)<textarea id="noi-tim" rows="3">${(cfg.noi_tim || []).map(esc).join("\n")}</textarea></label>
    <div class="cot">${o_chon("gc_noi", "Hiện ghi chú dán màn hình khi mở phần mềm", cfg.ghi_chu_noi !== false)}${o_chon("nhac_noi", "Đến lịch: bật giấy nhớ nhắc việc trên màn hình (kêu chuông)", cfg.nhac_tren_man_hinh !== false)}${o_chon("bb_pin", "Máy khác phải có PIN mới đăng nhập", cfg.bat_buoc_pin !== false)}${o_chon("chat_bt", "AI tự nhắn vào nhóm chat khi thấy bất thường", cfg.chat_bat_thuong !== false)}
      <label>Nhóm nhận tin bất thường <select id="nhom-bt"><option value="ca_nhom">Cả nhóm</option></select></label></div></div>
    <button class="nut chinh" id="ch-luu" style="margin-top:8px">Lưu cấu hình</button></div>
  <div class="the"><h3>☁ Bản online trên tài khoản Claude của bạn</h3><p class="mo nho">Mỗi tài khoản Claude có bản online riêng
    (Artifacts chỉ chủ tài khoản thấy). Đổi tài khoản Claude hoặc vừa cài sang máy khác: bấm nút dưới, dán vào ô chat của Claude
    (Claude Desktop / Claude Code đã nối MCP quan-ly-cong-viec) – Claude tự tạo bản online trên tài khoản đó rồi lưu link vào đây.</p>
    <div class="mo nho" id="ol-url"></div>
    <div class="hang"><button class="nut chinh" id="ol-tao">Sao chép lệnh tạo bản online cho Claude</button>
      <input id="ol-link" placeholder="hoặc dán link https://claude.ai/artifact/… vào đây" style="flex:1"><button class="nut" id="ol-luu">Lưu link</button></div></div>
  <div class="the"><h3>☁ Đồng bộ với bản online</h3><p class="mo nho">Bản online là trang trên Claude (Artifacts). Hai cách: nhờ Claude
    "đồng bộ bản online" (MCP dong_bo), hoặc sao chép gói ở đây dán vào trang online, và ngược lại. Bản sửa sau thắng; không gửi PIN.</p>
    <div class="mo nho" id="ol-tt"></div>
    <div class="hang"><button class="nut" id="ol-xuat">Xuất gói thay đổi</button><button class="nut" id="ol-xuat-het">Xuất toàn bộ</button>
      <button class="nut" id="ol-chep">Sao chép</button></div>
    <textarea id="ol-goi" rows="5" style="width:100%;margin-top:6px" placeholder="Gói đồng bộ hiện ở đây, hoặc dán gói từ bản online vào đây"></textarea>
    <button class="nut chinh" id="ol-nhap" style="margin-top:6px">Nạp gói từ bản online</button></div>` : ""}
  <p class="mo nho">${esc(tt.phan_mem || "")} ${esc(tt.phien_ban || "")} · dữ liệu lưu ở máy chủ, chung bộ não Quản gia</p></div>`;
  $("#luu-ten").onclick = async () => { S.toi = await lam(() => api("dat_thong_tin_cua_toi", {ten: $("#ten-toi").value}), "Đã đổi tên"); await tai_nguoi(); };
  $("#luu-email").onclick = async () => { S.toi = await lam(() => api("dat_thong_tin_cua_toi", {email: $("#email-toi").value}), "Đã lưu email"); };
  $("#doi-pin").onclick = async () => { const p = $("#pin-moi").value; if (!/^\d{4,8}$/.test(p)) return bao("PIN 4–8 chữ số", 1);
    await lam(() => api("luu_nguoi", {id: S.toi.id, ten: S.toi.ten, email: S.toi.email || "", vai_tro: S.toi.vai_tro, loai: S.toi.loai || "nguoi", pin: p}), "Đã đặt PIN"); $("#pin-moi").value = ""; };
  if (qt) {
    const c = n => $(`[name=${n}]`, el);
    $("#nd-moi").onclick = () => sua_nguoi({});
    $$("[data-nd]", el).forEach(b => b.onclick = () => sua_nguoi(nguoi.find(n => n.id === b.dataset.nd)));
    c("cho_lan").onchange = async e => { const r = await lam(() => api("cho_lan", {bat: e.target.checked})); bao(r.cho_lan ? "Đã bật – khởi động lại phần mềm, rồi mở " + (r.dia_chi || "") : "Đã tắt – khởi động lại phần mềm"); };
    $("#em-luu").onclick = () => lam(() => api("dat_email", {may_chu: $("#em-mc").value, cong: +$("#em-cong").value, tai_khoan: $("#em-tk").value, gui_tu: $("#em-tu").value,
      ssl: c("em_ssl").checked, bat: c("em_bat").checked, mat_khau: $("#em-mk").value || null}), "Đã lưu email").then(() => { $("#em-mk").value = ""; });
    api("ds_nhom").then(ds => { const s = $("#nhom-bt"); if (!s) return;
      s.innerHTML = ds.filter(g => g.loai !== "rieng").map(g => `<option value="${esc(g.id)}" ${g.id === (cfg.nhom_bat_thuong || "ca_nhom") ? "selected" : ""}>${esc(g.ten)}</option>`).join("") || s.innerHTML; }).catch(() => {});
    const ol_tt = () => api("dong_bo_online", {hanh_dong: "trang_thai"}).then(t => { $("#ol-tt").textContent =
      `Lần xuất gần nhất: ${t.lan_xuat || "chưa"} · lần nạp gần nhất: ${t.lan_nhap || "chưa"}${t.online_slug ? " · trang online: " + t.online_slug : ""}`; });
    ol_tt();
    const ol_url = () => api("dong_bo_online", {hanh_dong: "trang_thai"}).then(t => { $("#ol-url").innerHTML =
      `Máy này đang dùng: <a href="${esc(t.online_url || "#")}" target="_blank" rel="noopener">${esc(t.online_url || "chưa có")}</a>` +
      (t.ban_di_kem ? "" : " · <b>thiếu bản online đi kèm – cài lại bằng bộ cài mới</b>"); });
    ol_url();
    $("#ol-tao").onclick = () => chep_lenh_online(() => { $("#ol-link").value = LENH_TAO_ONLINE; $("#ol-link").select(); });
    $("#ol-luu").onclick = () => lam(() => api("dong_bo_online", {hanh_dong: "luu", goi: {url: $("#ol-link").value}}), "Đã lưu link bản online")
      .then(r => { if (r) { $("#ol-link").value = ""; ol_url(); } });
    const ol_xuat = hd => lam(async () => { const g = await api("dong_bo_online", {hanh_dong: hd}); $("#ol-goi").value = JSON.stringify(g);
      ol_tt(); return g; }, "Đã xuất gói – bấm Sao chép rồi dán vào trang online");
    $("#ol-xuat").onclick = () => ol_xuat("xuat"); $("#ol-xuat-het").onclick = () => ol_xuat("xuat_het");
    $("#ol-chep").onclick = () => navigator.clipboard.writeText($("#ol-goi").value).then(() => bao("Đã sao chép"), () => $("#ol-goi").select());
    $("#ol-nhap").onclick = () => lam(async () => { const k = await api("dong_bo_online", {hanh_dong: "nhap", goi: JSON.parse($("#ol-goi").value)});
      $("#ol-goi").value = ""; ol_tt(); bao("Đã nạp: " + Object.entries(k.da_nhap).filter(([, v]) => v).map(([b, v]) => `${b} ${v}`).join(", ") || "không có gì mới"); });
    $("#em-thu").onclick = () => lam(() => api("gui_email_thu", {}), "Đã gửi thư thử");
    $("#ch-luu").onclick = async () => {
      await api("dat_cau_hinh", {k: "gio_nhac_han", v: +$("#gio-nhac").value});
      await api("dat_cau_hinh", {k: "noi_tim", v: $("#noi-tim").value.split("\n").map(s => s.trim()).filter(Boolean)});
      await api("dat_cau_hinh", {k: "ghi_chu_noi", v: c("gc_noi").checked});
      await api("dat_cau_hinh", {k: "nhac_tren_man_hinh", v: c("nhac_noi").checked});
      await api("dat_cau_hinh", {k: "chat_bat_thuong", v: c("chat_bt").checked});
      await api("dat_cau_hinh", {k: "nhom_bat_thuong", v: $("#nhom-bt").value});
      await lam(() => api("dat_cau_hinh", {k: "bat_buoc_pin", v: c("bb_pin").checked}), "Đã lưu cấu hình");
    };
  }
  if (tt.dia_phuong) { $("#ht-lai").onclick = () => ve_he_thong(false); ve_he_thong(true).then(() => ve_he_thong(false)); }
}
function sua_nguoi(n) {
  modal(`<h3>${n.id ? "Sửa người dùng" : "Thêm người dùng / nick AI"}</h3><div class="cot"><label>Tên<input name="ten" value="${esc(n.ten || "")}"></label>
    <label>Loại<select name="loai"><option value="nguoi" ${n.loai !== "ai" ? "selected" : ""}>Người</option><option value="ai" ${n.loai === "ai" ? "selected" : ""}>AI (nick Claude, Codex…)</option></select></label>
    <label>Vai trò<select name="vai_tro"><option value="nhan_vien">Nhân viên</option><option value="quan_tri" ${n.vai_tro === "quan_tri" ? "selected" : ""}>Quản trị</option></select></label>
    <label>Email (nhận nhắc việc)<input name="email" value="${esc(n.email || "")}"></label>
    <p class="mo nho">Mã PIN do chính người dùng tự đặt ở mục "Tài khoản của tôi" (hoặc người dùng tự gõ vào ô dưới).</p>
    <label>Mã PIN (để trống = không đổi)<input name="pin" type="password" inputmode="numeric" autocomplete="new-password"></label>
    ${o_chon("an", "Ngừng dùng (ẩn)", n.an)}<div class="hang"><button class="nut chinh" id="luu">Lưu</button>
    ${n.id && n.id !== S.toi.id ? '<button class="nut nguy" id="xoa-nd">Xóa khỏi nhóm</button>' : ""}</div></div>`, m => {
    const bx = $("#xoa-nd", m); if (bx) bx.onclick = async () => {
      if (!await hoi(`Xóa ${n.ten} khỏi nhóm?\nViệc, tin nhắn cũ vẫn giữ tên người này; bản online và bản cài trên máy cùng xóa.`)) return;
      await lam(() => api("luu_nguoi", {id: n.id, ten: n.ten, loai: n.loai, vai_tro: n.vai_tro, email: n.email || "", an: true}), "Đã xóa khỏi nhóm");
      await tai_nguoi(); dong_modal(); dieu_huong(); };
    $("#luu", m).onclick = async () => { const v = k => $(`[name=${k}]`, m);
      const d = {id: n.id, ten: v("ten").value, loai: v("loai").value, vai_tro: v("vai_tro").value, email: v("email").value, an: v("an").checked};
      if (v("pin").value) d.pin = v("pin").value;
      await lam(() => api("luu_nguoi", d), "Đã lưu"); await tai_nguoi(); dong_modal(); dieu_huong(); };
  });
}
async function ve_he_thong(nhanh) {
  const k = $("#ht-than"); if (!k) return;
  let t;
  try { t = await api("he_thong/trang_thai", {nhanh}); } catch (e) { k.innerHTML = `<span class="loi">${esc(e.message)}</span>`; return; }
  if (!$("#ht-than")) return;
  const c = t.claude || {}, mcp = t.mcp || {};
  const dong = (tt, lop, nut) => `<div class="dong-cfg"><span class="tt ${lop}">${tt}</span>${nut}</div>`;
  const n = (lenh, chu, xac) => `<button class="nut nho" data-ht="${lenh}" ${xac ? `data-xac="${esc(xac)}"` : ""}>${chu}</button>`;
  const mcp_ok = Object.keys(mcp).filter(x => mcp[x]);
  const ai_khac = t.ai_khac || [{ai: "codex", ten_ai: "Codex (ChatGPT)", chu: "đang kiểm tra…"}, {ai: "antigravity", ten_ai: "Google Antigravity", chu: "đang kiểm tra…"}];
  k.classList.remove("mo");
  k.innerHTML = [
    dong(`<label class="hang" style="flex-direction:row;color:var(--chu)"><input type="checkbox" id="ht-kd" ${t.khoi_dong_cung_windows ? "checked" : ""}> Khởi động cùng Windows – chạy ngầm, chỉ có biểu tượng dưới khay đồng hồ (nhắc việc, email, ghi chú nổi chạy cả khi chưa mở cửa sổ)</label>`, "", ""),
    dong(!c.co_cai ? "Claude Code: chưa cài trên máy" : c.dang_nhap ? `Claude Code: ✔ đăng nhập ${esc(c.tai_khoan || "")} – AI chạy tự động` : "Claude Code: ✖ CHƯA đăng nhập – bấm Đăng nhập",
      c.dang_nhap ? "ok" : "xau", n("claude_dang_nhap", "Đăng nhập Claude Code") + n("claude_dang_xuat", "Đăng xuất / đổi tài khoản", "Đăng xuất Claude Code trên máy này?") + n("lai", "Kiểm tra lại")),
    dong("Claude Desktop: đăng nhập / đăng xuất trong ứng dụng (ảnh đại diện góc dưới trái → Log out).", "", n("mo_claude_desktop", "Mở Claude Desktop")),
    dong(`Điều khiển bằng Claude (cổng MCP quan-ly-cong-viec): ${mcp_ok.length ? "✔ đã kết nối " + mcp_ok.join(", ") : "chưa kết nối"}`, mcp_ok.length ? "ok" : "vang",
      n("mcp_ket_noi", "Cổng MCP… (kết nối)") + n("mcp_go", "Gỡ MCP", "Gỡ cổng MCP khỏi Claude Code / Claude Desktop?") + n("mcp_chay_thu", "Chạy thử")),
    dong(`<b>AI cho mọi nút AI (nhập liệu, phân tích, xử lý, học, nhật ký) – chung cả 4 phần mềm:</b> <select id="ht-ai">${Object.entries(t.ten_ai || {}).map(([a, ten]) =>
      `<option value="${a}" ${a === t.ai_dang_chon ? "selected" : ""}>${esc(ten)}</option>`).join("")}</select> <span class="mo nho">AI giao việc cho nhau qua MCP ai_giao_viec</span>`, "", ""),
    ...ai_khac.map(a => dong(`${esc(a.ten_ai)}: ${a.dang_nhap ? "✔ " : ""}${esc(a.chu || "")}${a.mcp ? " · " + ({da: "MCP đã kết nối", khac: "MCP trỏ bản khác – bấm Kết nối MCP", chua: "MCP chưa kết nối"}[a.mcp] || "") : ""}`,
      a.dang_nhap && a.mcp === "da" ? "ok" : a.co_cai === false ? "" : "vang",
      n(`ai_khac:dang_nhap:${a.ai}`, "Đăng nhập") + n(`ai_khac:dang_xuat:${a.ai}`, "Đăng xuất / đổi tài khoản") +
      n(`ai_khac:ket_noi:${a.ai}`, "Kết nối MCP") + n(`ai_khac:go:${a.ai}`, "Gỡ MCP") + n("lai", "Kiểm tra lại"))),
    dong("Miễn phí – mã nguồn mở (MIT)", "ok", ""),
    `<div class="hang" style="margin-top:10px">${n("cap_nhat_lien_quan", "Kiểm tra cập nhật phần mềm liên quan")}${n("kiem_tra_ban_moi", "Kiểm tra bản mới của phần mềm này")}</div>`
  ].join("");
  $("#ht-kd").onchange = e => lam(() => api("he_thong/dat_khoi_dong", {bat: e.target.checked}), e.target.checked ? "Đã bật khởi động cùng Windows" : "Đã tắt khởi động cùng Windows");
  const chon_ai = $("#ht-ai"); if (chon_ai) chon_ai.onchange = e => lam(() => api("he_thong/ai_khac", {viec: "chon", ai: e.target.value})).then(r => bao(typeof r === "string" ? r : "Đã chọn AI"));
  $$("[data-ht]", k).forEach(b => b.onclick = async () => {
    const l = b.dataset.ht;
    if (b.dataset.xac && !await hoi(b.dataset.xac)) return;
    if (l === "lai") return ve_he_thong(false);
    b.disabled = true;
    try {
      let r;
      if (l.startsWith("ai_khac:")) { const [, viec, ai] = l.split(":"); r = await api("he_thong/ai_khac", {viec, ai}); }
      else r = await api("he_thong/" + l, {});
      if (l === "cap_nhat_lien_quan") modal(`<h3>Phần mềm liên quan</h3><table class="bang-ds"><tbody>${Object.entries(r.phan_mem || {}).map(([a, v]) => `<tr><td>${esc(a)}</td><td>${esc(v)}</td></tr>`).join("")}</tbody></table><p class="mo nho">${esc(r.ghi_chu || "")}</p>`);
      else if (l === "kiem_tra_ban_moi") modal(`<h3>Bản mới</h3><p>${esc(r.thong_bao || (r.co_ban_moi ? "Có bản mới " + (r.ban_moi || "") : "Đang dùng bản mới nhất"))}</p>${r.co_ban_moi ? '<button class="nut chinh" id="cai">Cài bản mới</button>' : ""}`,
        m => { const ci = $("#cai", m); if (ci) ci.onclick = () => lam(() => api("he_thong/cai_ban_moi", {}), "Đang cài – phần mềm sẽ tự mở lại"); });
      else if (l === "mcp_chay_thu") bao(r.ok ? `✔ Cổng MCP chạy tốt: ${r.so_cong_cu} công cụ` : "✖ " + (r.loi || "lỗi"), !r.ok);
      else bao(typeof r === "string" ? r : (r && (r.thong_bao || r.chu)) || "Xong");
      if (l === "claude_dang_nhap" || l.startsWith("ai_khac:dang_nhap")) setTimeout(() => ve_he_thong(false), 20000);
      else ve_he_thong(false);
    } catch (e) { bao(e.message, 1); } finally { b.disabled = false; }
  });
}
/* ---------------- thông báo ---------------- */
async function kiem_thong_bao() {
  const ds = await api("ds_thong_bao", {n: 40}).catch(() => null); if (!ds) return;
  const moi = ds.filter(t => !t.da_doc);
  $("#so-tb").textContent = moi.length; $("#so-tb").classList.toggle("an", !moi.length);
  const lon = Math.max(0, ...ds.map(t => t.id));
  if (S.tb_cuoi && lon > S.tb_cuoi) moi.filter(t => t.id > S.tb_cuoi).slice(0, 3).forEach(t => bao_he_thong(t.noi_dung));
  S.tb_cuoi = lon;
  $("#hop-tb").innerHTML = `<div class="hang" style="padding:8px 12px;border-bottom:1px solid var(--vien)"><b class="gian">Thông báo</b><button class="nut nho" id="tb-doc-het">Đã đọc hết</button></div>` +
    (ds.map(t => `<div class="tb ${t.da_doc ? "" : "moi"}" data-id="${t.id}" data-lk="${esc(t.lien_ket || "")}">${esc(t.noi_dung)}<small>${ngay_vn(t.luc)}</small></div>`).join("") || '<div class="trong">Chưa có</div>');
  $("#tb-doc-het").onclick = async e => { e.stopPropagation(); await api("doc_thong_bao", {}); kiem_thong_bao(); };
  $$("#hop-tb .tb").forEach(x => x.onclick = async () => {
    await api("doc_thong_bao", {id: +x.dataset.id}); $("#hop-tb").classList.add("an");
    const [l, id] = (x.dataset.lk || "").split(":");
    if (l === "viec") mo_viec(id); else if (l === "chat") location.hash = "chat/" + id; else if (l === "lich") location.hash = "lich";
    else if (l === "ghi_chu") location.hash = "ghi_chu"; else if (l === "bao_cao") location.hash = "bao_cao"; else if (l === "cau_hinh") location.hash = "cau_hinh"; else if (l === "huong_dan") location.hash = "huong_dan";
    else if (l === "ban_be") hop_ban_be();
    kiem_thong_bao();
  });
}
async function tai_nguoi() { S.nguoi = await api("ds_nguoi"); }

/* ---------------- khởi động ---------------- */
async function hien_dang_nhap() {
  if (ON()) return ON().dang_nhap();
  $("#khung").classList.add("an"); $("#dang-nhap").classList.remove("an");
  const ds = await fetch("/api/ds_ten", {method: "POST", headers: {"Content-Type": "application/json"}, body: "{}"}).then(r => r.json()).then(d => d.ket_qua || []).catch(() => []);
  $("#dn-ten").innerHTML = ds.map(n => `<option value="${n.id}">${esc(n.ten)}</option>`).join("");
}
$("#f-dang-nhap").onsubmit = async e => {
  e.preventDefault(); $("#dn-loi").textContent = "";
  try { const r = await fetch("/api/dang_nhap", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({ten: $("#dn-ten").value, pin: $("#dn-pin").value})}).then(r => r.json());
    if (!r.ok) throw new Error(r.loi); localStorage.setItem("qlcv_tk", r.ket_qua.token); location.reload();
  } catch (er) { $("#dn-loi").textContent = er.message; }
};
async function khoi_dong() {
  try { S.toi = await api("toi"); } catch (e) { return; }
  $("#dang-nhap").classList.add("an"); $("#khung").classList.remove("an");
  const tt = await api("thong_tin"); $("#phien-ban").textContent = "Phần mềm 6 · " + (tt.phien_ban || "");
  await tai_nguoi(); S.bd = await api("ds_biet_danh").catch(() => ({})); S.ban = ((await api("ds_ban_be").catch(() => ({}))).ban || []).map(x => x.id); S.tt.nhan = ["KH yêu cầu", "Gấp", "Thuế", "Lương", "Hóa đơn", "BCTC", "Ký hóa đơn", "Đã xử lý", "Theo dõi", "Khác"];
  $("#toi").innerHTML = `<span class="hang">${anh(S.toi.id, S.toi.ten, 1)} <b>${esc(S.toi.ten)}</b></span>${S.toi.dia_phuong ? '<span style="color:#93a9c4">máy chủ</span>' : '<button id="dang-xuat">Đăng xuất</button>'}`;
  const dx = $("#dang-xuat"); if (dx) dx.onclick = async () => { await api("dang_xuat").catch(() => {}); localStorage.removeItem("qlcv_tk"); location.reload(); };
  ve_menu(); window.onhashchange = dieu_huong; dieu_huong();
  $("#mo-menu").onclick = () => document.body.classList.toggle("mo-menu");
  $("#man-che").onclick = () => document.body.classList.remove("mo-menu");
  $("#nut-chuong").onclick = e => { e.stopPropagation(); $("#hop-tb").classList.toggle("an"); if ("Notification" in window && Notification.permission === "default") Notification.requestPermission(); };
  document.addEventListener("click", e => { if (!$("#hop-tb").contains(e.target)) $("#hop-tb").classList.add("an"); });
  $("#modal-dong").onclick = dong_modal; $("#modal").onclick = e => { if (e.target.id === "modal") dong_modal(); };
  document.addEventListener("keydown", e => { if (e.key === "Escape") dong_modal(); });
  $("#tim-nhanh").onkeydown = async e => { if (e.key !== "Enter") return; const q = e.target.value.trim(); if (!q) return;
    const ds = await api("ds_viec", {tu_khoa: q, n: 50}); modal(`<h3>Kết quả: ${esc(q)}</h3>${bang_viec_gon(ds)}`, m => gan_mo_viec(m)); };
  const nc = $("#nut-chup"); if (nc) nc.onclick = () => modal(`<h3>📸 Chụp ảnh để gửi vào chat</h3><div class="cot">
    <button class="nut" data-k="app">🪟 Chụp cửa sổ phần mềm (đang thấy)</button>
    ${location.hash.startsWith("#chat") ? '<button class="nut" data-k="chat">💬 Chụp khung chat đang mở</button>' : ""}
    <button class="nut" data-k="man">🖥 Chụp toàn màn hình</button></div>`, m => $$("[data-k]", m).forEach(b => b.onclick = () => chup_anh(b.dataset.k)));
  kiem_thong_bao(); setInterval(kiem_thong_bao, 15000);
  trang_thai_mang(); setInterval(trang_thai_mang, 30000);
}
// như Zalo: Online = có mạng và bản online đang nhận đồng bộ; Offline = vẫn làm bình thường, dữ liệu chờ đẩy lên khi có mạng
async function trang_thai_mang() {
  let o = $("#mang"); if (!o) { o = document.createElement("a"); o.id = "mang"; o.className = "mang"; $("#nut-chuong").before(o); }
  if (ON()) { const t = ON().trang_thai(); o.className = "mang " + (t.online ? "on" : "off"); o.textContent = t.online ? "● Online" : "○ Mất mạng";
    o.title = t.chu || ""; o.removeAttribute("href"); return; }
  const t = await api("trang_thai_mang").catch(() => null); if (!t) return;
  o.className = "mang " + (t.online ? "on" : "off"); o.href = t.online_url || "#"; o.target = "_blank";
  o.textContent = t.online ? "● Online" : t.internet ? "◐ Có mạng" : "○ Offline";
  o.title = t.online ? `Đang tự đồng bộ với bản online${t.lan_dong_bo ? " · lần cuối " + ngay_vn(t.lan_dong_bo) : ""}`
    : t.internet ? `Có mạng nhưng ứng dụng bản online chưa mở – mở ứng dụng "Quản lý công việc" (cài từ Claude) để tự đồng bộ${t.cho_gui ? ` · ${t.cho_gui} thay đổi đang chờ` : ""}`
    : `Mất mạng – vẫn làm bình thường trên máy; có mạng lại sẽ tự đẩy lên${t.cho_gui ? ` · ${t.cho_gui} thay đổi đang chờ` : ""}`;
}
khoi_dong();
