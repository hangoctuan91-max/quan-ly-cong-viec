/* Bản online của Phần mềm 6 – Quản lý công việc trên Claude Artifacts.
   Chạy ĐÚNG lõi Python của bản cài trên máy (cong_viec.py, api.py) ngay trong trình duyệt bằng Pyodide, dùng chung giao diện app.js,
   nên bản on và bản off giống hệt nhau. Dữ liệu chung của nhóm nằm ở kho db của trang; mỗi lần sửa thì đẩy lên, người khác sửa thì
   tự nạp về. Đăng nhập bằng tài khoản Claude. Cài trang thành ứng dụng (Claude desktop → Install as app) thì còn tự trao dữ liệu với
   bản trên máy qua thư mục %LOCALAPPDATA%\QuanLyCongViec\dong_bo (như Zalo: mất mạng chạy off, có mạng tự đồng bộ). */
"use strict";
(() => {
  // bộ chạy Python nằm ngay trong trang (thư mục pyodide/ – Pyodide 0.27.7 chính thức); CDN chỉ dùng khi bản trong trang lỗi
  const NGUON_PY = [new URL("pyodide/", location.href).href, "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/"];
  const TEP_PY = ["cong_viec.py", "tu_dong.py", "api.py", "may_ao.py"];
  const CHI_BAN_MAY = new Set(["dong_bo_nao", "gui_email_thu", "cho_lan", "nen_thu_muc", "dong_bo_online", "xuat_dong_bo", "nhap_dong_bo",
    "nhap_trello", "noi_tim_mac_dinh", "tim_file", "dat_email",
    "den_hen_tu_dong"]);   // đến hẹn: máy cài phần mềm chạy (gọi phần mềm khác); bản online đặt lệnh / bấm chạy -> máy đó làm
  let py = null, G = null, db = null, user = null, desktop = null, toi = null, la_qt = false, ten_claude = "";
  const cache = new Map();            // "bảng/khóa" -> JSON đã có ở kho db (để không ghi lại thứ không đổi)
  let moc_day = "", dang_day = null, can_day = false, loi_mang = "", lan_dong_bo = "";
  const nap = document.createElement("div");
  nap.id = "nap-online";
  nap.innerHTML = `<div class="nap-hop"><b>3TTAX · Quản lý công việc</b><p id="nap-chu">Đang mở bản online…</p><div class="nap-thanh"><i id="nap-i"></i></div></div>`;
  const buoc = (chu, phan) => { const c = document.getElementById("nap-chu"), i = document.getElementById("nap-i");
    if (c) c.textContent = chu; if (i && phan != null) i.style.width = phan + "%"; };
  const mo_nap = () => { if (!nap.isConnected) document.body.append(nap); };
  const tat_nap = () => nap.remove();
  const on_dinh = v => JSON.stringify(v, (k, x) => x && typeof x === "object" && !Array.isArray(x) ? Object.fromEntries(Object.keys(x).sort().map(k2 => [k2, x[k2]])) : x);
  const ma_doc = k => String(k).replace(/[^A-Za-z0-9_-]/g, c => "~" + c.charCodeAt(0).toString(16) + "~");
  const h2 = n => String(n).padStart(2, "0");
  const dinh = d => `${d.getFullYear()}-${h2(d.getMonth() + 1)}-${h2(d.getDate())} ${h2(d.getHours())}:${h2(d.getMinutes())}:${h2(d.getSeconds())}`;
  const gio = () => dinh(new Date());
  const lui = (s, phut) => { if (!s) return ""; const d = new Date(s.replace(" ", "T")); d.setMinutes(d.getMinutes() - phut); return dinh(d); };

  function goi_py(ham, ...ts) {
    const kq = JSON.parse(G[ham](...ts.map(x => JSON.stringify(x ?? null))));
    if (!kq.ok) throw new Error(kq.loi || "lỗi");
    return kq.kq;
  }
  const C = (ham, ...ts) => goi_py("ham_json", ham, ...ts);
  const khoa_bang = {};   // bảng -> tên cột khóa
  async function khoi_dong() {
    await new Promise(ok => document.readyState === "loading" ? addEventListener("DOMContentLoaded", ok) : ok());
    mo_nap();
    try {
      // không treo im lặng: quá thời gian thì báo rõ bước nào, kèm nút Thử lại
      const han = (vc, giay, ten) => Promise.race([vc, new Promise((_, loi) => setTimeout(() => loi(new Error(ten + " quá " + giay + " giây")), giay * 1000))]);
      const tai_script = url => new Promise((ok, loi) => { const s = document.createElement("script"); s.src = url; s.onload = ok;
        s.onerror = () => loi(new Error("không tải được " + url)); document.head.append(s); });
      // trang Artifacts không phục vụ .zip/.whl: bản trong trang lưu chúng ở <tên>.b64.txt – trả lại đúng byte gốc cho Pyodide
      const fetch_goc = window.fetch.bind(window), goc_trang = NGUON_PY[0];
      window.fetch = async (url, ...con) => {
        const u = String(url && url.url || url);
        if (u.startsWith(goc_trang) && /\.(zip|whl)$/.test(u)) {
          const r = await fetch_goc(u + ".b64.txt");
          if (!r.ok) throw new Error("không tải được " + u + " (" + r.status + ")");
          const nhi = atob((await r.text()).trim()), b = new Uint8Array(nhi.length);
          for (let k = 0; k < nhi.length; k++) b[k] = nhi.charCodeAt(k);
          return new Response(b, {status: 200, headers: {"Content-Type": "application/octet-stream"}});
        }
        return fetch_goc(url, ...con);
      };
      let loi_cuoi = null;
      for (const [i, goc] of NGUON_PY.entries()) {
        try {
          buoc(i ? "Bản trong trang lỗi – đang thử tải bộ chạy Python từ mạng…" : "Đang mở bộ chạy Python (khoảng 14 MB, lần sau trình duyệt nhớ)…", 5 + 10 * i);
          if (typeof loadPyodide !== "function") await han(tai_script(goc + "pyodide.js"), 60, "tải pyodide.js");
          py = await han(loadPyodide({indexURL: goc}), 120, "khởi động Python");
          buoc("Đang nạp SQLite…", 35);
          await han(py.loadPackage("sqlite3"), 90, "nạp SQLite");
          loi_cuoi = null;
          break;
        } catch (e) { loi_cuoi = e; console.warn("Pyodide", goc, e); py = null; }
      }
      if (loi_cuoi) throw loi_cuoi;
      buoc("Đang nạp lõi phần mềm…", 50);
      for (const t of TEP_PY) py.FS.writeFile("/home/pyodide/" + t, await (await fetch("py/" + t.replace(/\.py$/, ".txt"))).text());
      py.runPython("import sys; sys.path.insert(0, '/home/pyodide'); import may_ao");
      G = py.pyimport("may_ao");
      const ds = JSON.parse(G.ds_bang());
      Object.assign(khoa_bang, ds.bang); ds.so.forEach(b => { khoa_bang[b] = "id"; });
      buoc("Đang kết nối kho dữ liệu chung…", 60);
      [db, user, desktop] = await Promise.all([claude.use("db"), claude.use("user"), claude.use("desktop")]);
      if (!db) throw new Error("Cần đăng nhập Claude để mở dữ liệu chung (kho db chưa sẵn sàng).");
      await nap_kho();
      buoc("Đang nhận diện tài khoản Claude…", 90);
      await nhan_dien();
      tat_nap();
      cau_noi_may();
      setInterval(() => day_len().catch(() => {}), 8000);
    } catch (e) {
      buoc("Không mở được bản online: " + e.message, 100);
      const c = document.getElementById("nap-chu");
      if (c && !document.getElementById("nap-lai")) { const b = document.createElement("button"); b.id = "nap-lai"; b.textContent = "Thử lại";
        b.style.cssText = "margin-top:12px;padding:8px 18px;font:inherit;border-radius:8px;border:0;cursor:pointer"; b.onclick = () => location.reload(); c.after(b); }
      throw e;
    }
  }

  /* ---------- kho db <-> lõi trong trình duyệt ---------- */
  function nhap_goi(goi) {
    const n = C("nhap_dong_bo", goi, "online");
    return Object.values(n.da_nhap || {}).reduce((a, b) => a + b, 0);
  }
  async function nap_kho() {
    const bang = Object.keys(khoa_bang);
    let xong = 0;
    const lan_dau = {};
    await new Promise(het => {
      const cho = setTimeout(het, 15000);
      bang.forEach(b => db.collection(b).onSnapshot(snap => {
        const moi = [];
        for (const d of snap.docs) { const r = d.data(); const k = b + "/" + d.id; const j = on_dinh(r);
          if (cache.get(k) !== j) { cache.set(k, j); moi.push(r); } }
        if (moi.length) {
          const goi = {loai: "qlcv_dong_bo", phien_ban: 2, tu: "kho"}; goi[b] = moi;
          try { if (nhap_goi(goi) && lan_dau[b]) lam_moi_giao_dien(); } catch (e) { console.warn("nạp", b, e); }
        }
        if (!lan_dau[b] && !(snap.metadata && snap.metadata.fromCache)) { lan_dau[b] = 1; xong++;
          buoc(`Đang nạp dữ liệu chung… ${xong}/${bang.length}`, 60 + 28 * xong / bang.length);
          if (xong === bang.length) { clearTimeout(cho); het(); } }
        lan_dong_bo = gio(); loi_mang = "";
      }, e => { loi_mang = (e && e.message) || "mất kết nối kho"; }));
    });
    moc_day = gio();
  }
  // đẩy những gì lõi trong trình duyệt mới đổi lên kho db (mỗi bản ghi một tài liệu, chỉ ghi khi đổi)
  async function day_len() {
    if (!G || !db) return 0;
    if (dang_day) { can_day = true; return dang_day; }
    dang_day = (async () => {
      const goi = C("xuat_dong_bo", lui(moc_day, 3));
      let n = 0;
      for (const b of Object.keys(khoa_bang)) for (const r of goi[b] || []) {
        const khoa = r[khoa_bang[b]]; if (!khoa) continue;
        const k = b + "/" + ma_doc(khoa), j = on_dinh(r);
        if (cache.get(k) === j) continue;
        try { await db.doc(k).set(r); cache.set(k, j); n++; } catch (e) { loi_mang = e.message; return n; }
      }
      moc_day = goi.luc; if (n) lan_dong_bo = gio();
      return n;
    })();
    try { return await dang_day; } finally { dang_day = null; if (can_day) { can_day = false; setTimeout(() => day_len().catch(() => {}), 50); } }
  }
  let hen_ve = null;
  function lam_moi_giao_dien() {   // người khác vừa sửa: vẽ lại trang (trừ khi đang mở hộp / đang gõ)
    clearTimeout(hen_ve);
    hen_ve = setTimeout(() => {
      try { if (typeof kiem_thong_bao === "function") kiem_thong_bao(); } catch (e) { /* bỏ qua */ }
      const dang_go = document.activeElement && /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName);
      const m = document.getElementById("modal"), mo_hop = m && !m.classList.contains("an");
      if (!dang_go && !mo_hop && !/^#chat/.test(location.hash) && typeof dieu_huong === "function") dieu_huong();
    }, 1200);
  }

  /* ---------- đăng nhập bằng Claude ---------- */
  async function nhan_dien() {
    const cid = user && user.id ? await user.id() : null;
    if (!cid) throw new Error("Không đọc được tài khoản Claude của bạn.");
    la_qt = !!((user.isOwner && await user.isOwner()) || (user.canEdit && await user.canEdit()));
    let email = "";
    try { const p = (await user.profiles([cid]))[cid] || {}; ten_claude = p.name || ""; email = String(p.email || p.emailAddress || "").trim().toLowerCase(); }
    catch (e) { ten_claude = ""; }
    const lk = await db.doc("lien_ket/" + ma_doc(cid)).get();
    let nid = lk.exists ? lk.data().nguoi_id : "";
    for (let i = 0, n; nid && i < 5 && (n = C("nguoi", nid)) && n.gop_vao; i++) nid = n.gop_vao;   // người đã gộp: theo người giữ lại
    if (nid && C("nguoi", nid)) {
      if (nid !== (lk.exists && lk.data().nguoi_id)) await db.doc("lien_ket/" + ma_doc(cid)).set({nguoi_id: nid, luc: gio()}).catch(() => {});
      if (email && !(C("nguoi", nid).email || "")) try { C("dat_thong_tin_cua_toi", nid, email); day_len().catch(() => {}); } catch (e) { /* email đã có người khác */ }
      toi = nid; return;
    }
    if (email) {   // đăng nhập bằng chính tài khoản Claude: một email = một người – có rồi thì vào luôn, chưa có thì tạo
      const n = C("tao_nguoi_online", (ten_claude || email.split("@")[0]).slice(0, 60), email);
      await day_len().catch(() => {});
      await db.doc("lien_ket/" + ma_doc(cid)).set({nguoi_id: n.id, luc: gio()});
      toi = n.id; return;
    }
    toi = await new Promise(xong => chon_nguoi(cid, xong));
  }
  function chon_nguoi(cid, xong) {
    tat_nap();
    const ds = C("ds_nguoi").filter(n => n.loai === "nguoi");
    const hop = document.getElementById("dang-nhap"), khung = document.getElementById("khung");
    khung.classList.add("an"); hop.classList.remove("an");
    const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
    hop.innerHTML = `<div class="hop-dang-nhap"><img src="ui/logo_3ttax.png" alt="3TTAX" width="92" height="118"><h1>Đăng nhập bằng Claude</h1>
      <p class="mo">Tài khoản Claude: <b>${esc(ten_claude || "của bạn")}</b>. Lần đầu: chọn bạn là ai trong nhóm (một lần, lần sau tự vào).</p>
      <div class="cot" id="dn-ds">${ds.map(n => `<button class="nut" data-id="${esc(n.id)}" style="text-align:left">${esc(n.ten)}</button>`).join("")}</div>
      <button class="nut chinh" id="dn-moi">＋ Tôi là người mới${ten_claude ? " – " + esc(ten_claude) : ""}</button><p class="loi" id="dn-loi"></p></div>`;
    const chot = async nid => {
      try { await db.doc("lien_ket/" + ma_doc(cid)).set({nguoi_id: nid, luc: gio()}); }
      catch (e) { document.getElementById("dn-loi").textContent = "Không lưu được: " + e.message + " (cần quyền Contributor trở lên trên trang)"; return; }
      hop.classList.add("an"); khung.classList.remove("an"); xong(nid);
    };
    hop.querySelectorAll("[data-id]").forEach(b => b.onclick = () => chot(b.dataset.id));
    document.getElementById("dn-moi").onclick = async () => {
      try { const n = C("tao_nguoi_online", (ten_claude || "Người dùng mới").slice(0, 60)); await day_len(); chot(n.id); }
      catch (e) { document.getElementById("dn-loi").textContent = e.message; }
    };
  }

  /* ---------- lệnh từ giao diện ---------- */
  const NGUOI = () => ({id: toi, vai_tro: la_qt ? "quan_tri" : ((C("nguoi", toi) || {}).vai_tro || "nhan_vien")});
  const CHI_DOC = /^(ds_|doc_tin$|tong_quan|lich$|viec$|bang_tin|dem_han|bao_cao|thung_rac|cap_nhat_tin|cau_hinh$|tin_moi|toi$|thong_tin|hop_thu|trang_thai)/;
  async function api(ten, body = {}) {
    await san_sang;
    if (!toi) throw new Error("chưa đăng nhập");
    if (ten === "toi") return {...C("nguoi", toi), vai_tro: NGUOI().vai_tro, dia_phuong: false, online: true};
    if (ten === "thong_tin") return {phan_mem: "Phần mềm Quản lý công việc", phien_ban: "online", che_do: "online"};
    if (ten === "trang_thai_mang") return {online: trang_thai().online};
    if (ten === "dang_xuat") { await db.doc("lien_ket/" + ma_doc(await user.id())).delete().catch(() => {}); location.reload(); return {}; }
    if (CHI_BAN_MAY.has(ten) || ten.startsWith("he_thong/")) throw new Error("Việc này chỉ làm ở bản cài trên máy (Phần mềm 6).");
    const kq = goi_py("goi_json", ten, body || {}, NGUOI());
    if (!CHI_DOC.test(ten) || ten === "doc_tin") day_len().catch(() => {});
    return kq;
  }
  async function tai_len(file) {
    await san_sang;
    const kho = await claude.use("assets");
    if (!kho) throw new Error("Bạn chưa có quyền tải tệp lên bản online (cần Contributor trở lên).");
    const up = await kho.upload(file);
    const t = C("luu_tep_online", file.name, up.url || ("/_blob/" + up.id), up.sizeBytes || file.size, toi);
    day_len().catch(() => {});
    return t;
  }
  const link_tep = t => t && t.url && /^(https:\/\/|\/_blob\/)/.test(t.url) ? t.url
    : "data:text/plain;charset=utf-8," + encodeURIComponent(`Tệp "${(t && t.ten) || ""}" đang lưu ở bản cài trên máy – mở ở đó.`);
  async function bao_he_thong(chu) {
    if (desktop && desktop.notification && await desktop.permissions.state("notifications").catch(() => "") === "granted") {
      try { await desktop.notification.show({body: String(chu).slice(0, 300)}); return; } catch (e) { /* không được: hiện trong trang */ }
    }
    if (typeof bao === "function") bao("🔔 " + chu);
    if (document.hidden) document.title = "(•) " + document.title.replace(/^\(•\) /, "");
  }
  addEventListener("focus", () => { document.title = document.title.replace(/^\(•\) /, ""); });
  const trang_thai = () => ({online: navigator.onLine && !loi_mang,
    chu: !navigator.onLine ? "Mất mạng – sửa vẫn được giữ trong trang, có mạng lại sẽ tự đẩy lên" : loi_mang ? "Kho dữ liệu: " + loi_mang
      : `Đang đồng bộ với cả nhóm${lan_dong_bo ? " · lần cuối " + lan_dong_bo.slice(11, 16) : ""}${dang_cau_noi ? " · đang trao dữ liệu với bản cài trên máy này" : ""}`});
  addEventListener("online", () => { loi_mang = ""; day_len().catch(() => {}); });

  /* ---------- ứng dụng cài trên máy (Claude desktop): trao dữ liệu với bản off qua thư mục ---------- */
  async function nut_cai_dat() {   // mở trong Claude desktop (chưa cài): nút cài thành ứng dụng trên máy
    const tt = await desktop?.install?.state().catch(() => "unavailable");
    if (tt !== "available" && !(tt === "installed" && desktop.install.open)) return;
    const dau = document.getElementById("dau"); if (!dau) return;
    const b = document.createElement("button"); b.className = "nut nho"; b.id = "nut-cai-app";
    b.textContent = tt === "installed" ? "🖥 Mở ứng dụng" : "🖥 Cài lên máy";
    b.title = "Cài thành ứng dụng trên máy: chạy cả khi đóng Claude, thông báo trên màn hình, tự đồng bộ với bản cài Phần mềm 6";
    b.onclick = () => desktop.install[tt === "installed" ? "open" : "request"]().then(k => { if (k === "installed" || k === "opened") b.remove(); }).catch(() => {});
    dau.insertBefore(b, document.getElementById("nut-chup"));
  }
  async function tai_ve(id, ten, url) {   // ứng dụng đã cài: lưu tệp chat thẳng vào Tài liệu\QuanLyCongViec\Tep_chat rồi mở
    if (!dang_cau_noi) return false;
    const nha = await desktop.os.homedir(), sep = (await desktop.os.platform()) === "win32" ? "\\" : "/";
    const thu = [nha, "Documents", "QuanLyCongViec", "Tep_chat"].join(sep);
    await desktop.fs.mkdir(thu, {recursive: true}).catch(() => {});
    const sach = String(ten || "tep").replace(/[\\/:*?"<>|\r\n]/g, "_");
    let p = thu + sep + sach, i = 2;
    while (await desktop.fs.exists(p)) p = thu + sep + sach.replace(/(\.[^.]*)?$/, m => ` (${i})${m}`), i++;
    await desktop.fs.writeFile(p, new Uint8Array(await (await fetch(url)).arrayBuffer()));
    await desktop.shell.openPath(p).catch(() => {});
    return p;
  }
  async function cau_noi_may() {
    if (!desktop) return;
    if (!desktop.fs) return nut_cai_dat();
    try { desktop.app.dock.setIcon(ve_icon()).catch(() => {}); } catch (e) { /* bỏ qua */ }
    if (await desktop.permissions.state("menu-bar").catch(() => "") === "granted")
      desktop.tray.set({icon: ve_icon(), iconIsTemplate: false, toolTip: "Quản lý công việc – 3TTAX", click: () => desktop.window.show()}).catch(() => {});
    const quyen = await desktop.permissions.state("full-access").catch(() => "unavailable");
    if (quyen === "granted") return chay_cau_noi();
    if (quyen === "prompt") { if (typeof bao === "function") bao("Bấm ● Online ở góc trên để cho phép tự đồng bộ với bản cài trên máy này"); hoi_quyen(); }
  }
  function hoi_quyen() {
    const o = document.getElementById("mang"); if (!o) return setTimeout(hoi_quyen, 1500);
    o.style.cursor = "pointer";
    o.onclick = async () => { const s = await desktop.permissions.request(["full-access", "notifications", "menu-bar"]).catch(() => ({}));
      if (s["full-access"] === "granted") chay_cau_noi(); };
  }
  let dang_cau_noi = false;
  async function chay_cau_noi() {
    if (dang_cau_noi) return; dang_cau_noi = true;
    const fs = desktop.fs, nha = await desktop.os.homedir(), win = (await desktop.os.platform()) === "win32";
    const thu = win ? nha + "\\AppData\\Local\\QuanLyCongViec\\dong_bo" : nha + "/.quan_ly_cong_viec/dong_bo", sep = win ? "\\" : "/";
    await fs.mkdir(thu, {recursive: true}).catch(() => {});
    const da_gui = new Map(); let moc_vao = "", mt_ra = 0;
    const luot = async () => {
      await fs.writeFile(thu + sep + "song.txt", gio(), "utf8");
      if (await fs.exists(thu + sep + "ra.json")) {
        const st = await fs.stat(thu + sep + "ra.json");
        if (st.mtimeMs !== mt_ra) {
          mt_ra = st.mtimeMs;
          const goi = JSON.parse(await fs.readFile(thu + sep + "ra.json", "utf8"));
          for (const b of Object.keys(khoa_bang)) for (const r of goi[b] || []) da_gui.set(b + "/" + r[khoa_bang[b]], on_dinh(r));
          if (nhap_goi(goi)) lam_moi_giao_dien();
          await day_len();
          await fs.writeFile(thu + sep + "da_nhan.json", JSON.stringify({luc: goi.luc}), "utf8");
        }
      }
      const goi = C("xuat_dong_bo", lui(moc_vao, 10)), ra = {loai: "qlcv_dong_bo", phien_ban: 2, tu: "on", luc: goi.luc};
      let n = 0;
      for (const b of Object.keys(khoa_bang)) ra[b] = (goi[b] || []).filter(r => { const k = b + "/" + r[khoa_bang[b]], j = on_dinh(r);
        if (da_gui.get(k) === j) return false; da_gui.set(k, j); n++; return true; });
      if (n) await fs.writeFile(thu + sep + `vao_${Date.now()}.json`, JSON.stringify(ra), "utf8");
      moc_vao = goi.luc;
    };
    const lap = async () => { try { await luot(); } catch (e) { console.warn("cầu nối", e); } setTimeout(lap, 10000); };
    lap();
  }
  function ve_icon() {
    const c = document.createElement("canvas"); c.width = c.height = 256; const g = c.getContext("2d");
    g.fillStyle = "#0079bf"; g.beginPath(); g.roundRect(8, 8, 240, 240, 48); g.fill();
    g.fillStyle = "#fff"; [[44, 52, 70, 150], [130, 52, 70, 100]].forEach(([x, y, w, h]) => { g.beginPath(); g.roundRect(x, y, w, h, 12); g.fill(); });
    g.fillStyle = "#61bd4f"; g.beginPath(); g.arc(186, 192, 30, 0, 7); g.fill();
    return c.toDataURL("image/png");
  }

  const san_sang = khoi_dong();
  san_sang.catch(() => {});
  window.QLCV_ONLINE = {api, tai_len, link_tep, bao_he_thong, trang_thai, tai_ve, dang_nhap: () => san_sang};
})();
