// Nền tiện ích: mỗi phút hỏi Phần mềm 6 có thông báo mới (tin nhắn, nhắc việc, @nhắc tên) -> hiện thông báo Chrome; huy hiệu = số việc quá hạn / đến hạn.
importScripts("chung.js");

chrome.runtime.onInstalled.addListener(() => chrome.alarms.create("hoi", {periodInMinutes: 1}));
chrome.runtime.onStartup.addListener(() => chrome.alarms.create("hoi", {periodInMinutes: 1}));
chrome.alarms.onAlarm.addListener(a => { if (a.name === "hoi") hoi(); });
chrome.runtime.onMessage.addListener((m, _s, tra) => { if (m === "hoi_ngay") hoi().then(() => tra(true)); return true; });

async function hoi() {
  const c = await cai_dat();
  if (!c.token) { chrome.action.setBadgeText({text: ""}); return; }
  try {
    const ds = await goi("ds_thong_bao", {chi_chua_doc: true, n: 20});
    const {da_bao = 0} = await chrome.storage.local.get("da_bao");
    let moi = 0;
    for (const t of ds.slice().reverse()) {
      if (t.id <= da_bao) continue;
      moi = Math.max(moi, t.id);
      chrome.notifications.create("tb_" + t.id, {type: "basic", iconUrl: "hinh/128.png", title: "Quản lý công việc – 3TTAX",
        message: String(t.noi_dung || "").slice(0, 250), priority: 1});
    }
    if (moi) await chrome.storage.local.set({da_bao: moi});
    const h = await goi("dem_han", {});
    const so = (h.qua_han || 0) + (h.hom_nay || 0);
    chrome.action.setBadgeText({text: so ? String(so) : (ds.length ? "•" : "")});
    chrome.action.setBadgeBackgroundColor({color: h.qua_han ? "#c9372c" : "#0c66e4"});
    await chrome.storage.local.set({lan_cuoi: new Date().toISOString(), loi: ""});
  } catch (e) {
    chrome.action.setBadgeText({text: "!"});
    chrome.action.setBadgeBackgroundColor({color: "#888"});
    await chrome.storage.local.set({loi: String(e.message || e)});
  }
}

chrome.notifications.onClicked.addListener(async id => {
  const c = await cai_dat();
  chrome.tabs.create({url: c.may_chu + "/#thong_bao"});
  chrome.notifications.clear(id);
});
