// Web quản lý ZaloBot. Khung: sidebar + vùng chính. Mỗi phân hệ khai trong mảng PHAN_HE: {id, label, mount(section) -> lamMoi}.
// Thêm phân hệ = thêm một phần tử (section có sẵn trong index.html hoặc mount tự dựng), không sửa khung.
// Mọi màn có 4 trạng thái: đang tải, lỗi có chữ, rỗng, có dữ liệu. Nhịp làm mới 5 giây (chỉ phân hệ đang mở + thanh bên).
// Vào bằng link một lần: bỏ ?t= khỏi thanh địa chỉ (mã đã tiêu, cookie đã cấp), giữ phần #.
if (new URLSearchParams(location.search).has("t")) history.replaceState(null, "", location.pathname + location.hash);

const $ = (s, g = document) => g.querySelector(s);
const $$ = (s, g = document) => [...g.querySelectorAll(s)];
const mo = (t, p) => { const e = document.createElement(t); if (p) Object.assign(e, p); return e; };

const QUYEN = ["tl", "so", "tc", "bc", "hs", "nh", "qt", "ts", "kb", "fm"];
const QTEN = { tl: "Trả lời", so: "Sổ việc", tc: "Đọc tin cũ", bc: "Bình chọn", hs: "Hồ sơ", nh: "Đặt hẹn", qt: "Quản trị nhóm",
  ts: "Tìm số", kb: "Kết bạn", fm: "Toàn quyền máy" };
const TT = { khong_nghe: "Không nghe", bat: "Phiên bật", dang_xu_ly: "Đang xử lý", tat: "Phiên tắt", khong_tl: "Không có quyền trả lời" };
const KQ = { tra_loi: "Đã trả lời", im: "Im", chan: "Bị chặn", loc: "Bị lọc", tin_tay: "Người đã trả lời tay", loi: "Lỗi",
  timeout: "Quá giờ", dung: "Dừng khẩn cấp", phien_tat: "Phiên tắt", bo: "Bỏ vì chờ quá lâu" };
const CHU = {
  song: ["ok", "Đã nối Zalo"],
  mat: ["bad", "Mất kết nối với Zalo"],
  het_luot: ["bad", "Mất kết nối, bot đã ngừng tự mở lại"],
  dang_xuat: ["bad", "Zalo đã đăng xuất, cần quét mã QR lại"],
  doi_nick: ["bad", "Cửa sổ đã đổi sang nick khác, hãy đăng nhập lại nick bot"],
};
const LOI = {
  "thread lạ": "Không tìm thấy nơi này", nghe: "Giá trị nghe không hợp lệ", phien: "Giá trị phiên không hợp lệ",
  quyen: "Danh sách quyền không hợp lệ", "fm chỉ bật ở chat riêng của admin": "Toàn quyền máy chỉ bật được ở chat riêng của admin",
  "fm cần xác nhận": "Cần tick xác nhận toàn quyền máy", model: "Tên model chỉ gồm chữ, số và dấu . _ - [ ] (tối đa 60 ký tự)",
  vai: "Vai quá 2000 ký tự", cach_noi: "Cách nói không hợp lệ", "pham_vi_luu sai": "Phạm vi lưu không hợp lệ",
  "ứng viên không khớp": "Tên không khớp hoặc mã đã hết hạn",
};

// ---------------------------------------------------------------- gọi bot (API)
async function goi(duong, than) {
  let r;
  try {
    r = await fetch(duong, than === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(than),
    });
  } catch (e) { throw new Error("mang"); }
  if (r.status === 401) throw new Error("401");
  return r;
}
async function docLoi(r) {
  const t = await r.text();
  let k = t;
  try { k = JSON.parse(t).loi || t; } catch (e) { /* chữ thường */ }
  return LOI[k] || String(k || "mã " + r.status).slice(0, 120);
}
const chuLoi = (e) => e.message === "401" ? "Phiên đăng nhập đã hết, hãy mở lại link đăng nhập (chạy run.py --web-link)"
  : e.message === "mang" ? "Không kết nối được với bot" : e.message;
const moTaLoi = (e) => ["mang", "401"].includes(e.message) ? chuLoi(e) : e.message;
const gioNgan = (s) => (s ? new Date(s * 1000) : new Date()).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" });
const gioDai = (s) => s ? new Date(s * 1000).toLocaleString("vi-VN") : "—";

function thongBao(chu) {
  const t = $("#thongbao");
  t.textContent = chu; t.style.display = "block";
  clearTimeout(thongBao.h); thongBao.h = setTimeout(() => { t.style.display = "none"; }, 4000);
}

// Trạng thái màn: kieu = "tai" | "loi" | "rong" | "" (có dữ liệu).
function ttMan(el, kieu, chu) { el.className = "tt-man " + (kieu || ""); el.textContent = kieu ? chu : ""; }

// Mẫu form: một nút, trạng thái ngay cạnh nút (Đang lưu… / Đã lưu lúc HH:MM / Không lưu được: lý do).
async function chayLuu(nut, o, viec, chuOk = "Đã lưu") {
  nut.disabled = true; o.className = "tt-luu"; o.textContent = "Đang lưu…";
  clearTimeout(o.h);
  try {
    const r = await viec();
    if (r.ok) {
      o.className = "tt-luu ok"; o.textContent = chuOk + " lúc " + gioNgan();
      o.h = setTimeout(() => { o.textContent = ""; }, 30000);
      return true;
    }
    o.className = "tt-luu bad"; o.textContent = "Không lưu được: " + await docLoi(r);
  } catch (e) { o.className = "tt-luu bad"; o.textContent = chuLoi(e); } finally { nut.disabled = false; }
  return false;
}

// Nút hai bước cho việc khó quay lại: bấm lần 1 đổi chữ, bấm lần 2 trong 5 giây mới làm.
function haiBuoc(nut, chuXacNhan, viec) {
  const goc = nut.textContent;
  nut.onclick = async (ev) => {
    ev.preventDefault();
    if (!nut.dataset.cho) {
      nut.dataset.cho = "1"; nut.textContent = chuXacNhan; nut.classList.add("xac-nhan");
      nut.h = setTimeout(() => { delete nut.dataset.cho; nut.textContent = goc; nut.classList.remove("xac-nhan"); }, 5000);
      return;
    }
    clearTimeout(nut.h); delete nut.dataset.cho; nut.textContent = goc; nut.classList.remove("xac-nhan");
    await viec();
  };
}

// Theo dõi form đã sửa chưa lưu: nhịp 5 giây không ghi đè ô admin đang gõ.
function theoDoiSua(form, khiDoi) {
  form.dataset.sua = "";
  const dau = () => { form.dataset.sua = "1"; khiDoi && khiDoi(true); };
  form.addEventListener("input", dau); form.addEventListener("change", dau);
  return () => { form.dataset.sua = ""; khiDoi && khiDoi(false); };
}
const dangSua = (form) => form.dataset.sua === "1";

// ---------------------------------------------------------------- trạng thái chung (/api/state)
let S = null, SLoi = "", moLanDau = true;
async function lamMoiState() {
  try {
    const r = await goi("/api/state");
    if (!r.ok) throw new Error(await docLoi(r));
    const s = await r.json();
    if (typeof BAN !== "undefined" && s.ban && s.ban !== BAN) return location.reload(); // đổi bản: tab cũ không được Lưu bằng mã cũ
    S = s; SLoi = "";
    if (moLanDau) { // mở trang không kèm #: chưa từng đăng nhập Zalo hoặc chưa có admin thì vào Cài lần đầu; đã cài thì ở Nhóm,
      // trừ khi phiên ĐÃ RÕ là đăng xuất/đổi nick (bot vừa bật thì phiên chưa rõ: chờ nhịp sau, không đoán)
      const thieu = s.tung_dang_nhap === false || !s.admin;
      if (location.hash || thieu || s.phien_ro !== false) {
        moLanDau = false;
        if (!location.hash && (thieu || s.phien !== "dang_nhap")) location.replace("#caidat");
      }
    }
  } catch (e) { SLoi = chuLoi(e); }
  $("#mat-bot").hidden = !SLoi;
  if (SLoi) $("#mat-bot").textContent = SLoi.startsWith("Phiên") ? SLoi
    : (SLoi.startsWith("Không kết nối") ? SLoi : "Bot báo lỗi: " + SLoi) + ". Trang tự thử lại mỗi 5 giây.";
  veThanhBen();
}

function tinhTrangZalo(s) {
  let phien = s.phien === "dang_nhap" ? (s.ket_noi === "song" ? "song" : "mat") : s.phien;
  if (phien === "mat" && s.mo_lai === "het_luot") phien = "het_luot";
  if (phien === "dang_xuat" && s.tung_dang_nhap === false) return [phien, "warn", "Chưa đăng nhập Zalo, quét mã QR ở tab Zalo"];
  return [phien, ...(CHU[phien] || ["warn", "Chưa rõ tình trạng"])];
}

// Thanh bên: avatar nick bot + chấm Zalo; nút Dừng (icon cấm) đổi thành Chạy lại khi bot đang dừng.
function veThanhBen() {
  const av = $("#sb-av"), z = $("#sb-zalo");
  if (S && S.phien_ban) $("#sb-ban").textContent = "v" + S.phien_ban;
  $("#bot-dung").hidden = !(S && S.dung && !SLoi);
  if (!S || SLoi) { z.className = "cham" + (SLoi ? " tat" : ""); if (!S) return; }
  const [phien] = tinhTrangZalo(S), song = phien === "song";
  const ten = S.ten_nick || "ZaloBot";
  av.firstChild.textContent = ten.trim().charAt(0).toUpperCase() || "Z";
  z.className = "cham " + (SLoi ? "tat" : song ? "bat" : "tat");
  const dung = !!S.dung;
  $("#sb-nut-dung").hidden = dung; $("#sb-nut-lai").hidden = !dung;
}

// Thẻ thông tin khi rê chuột vào icon thanh bên (kiểu Zalo). Nội dung tính lúc rê, nên luôn mới.
const TOM = {}; // số liệu phân hệ tự ghi: TOM.nhom, TOM.hen
function noiDungThe(k) {
  const s = S || {};
  if (k === "nick") {
    const [, , chu] = S ? tinhTrangZalo(S) : [0, 0, SLoi || "Đang kiểm tra…"];
    return [s.ten_nick || "ZaloBot", [SLoi ? "Mất kết nối với bot" : "Zalo: " + chu,
      "Bot: " + (s.dung ? "đang dừng" : "đang chạy"), "Admin: " + ((s.admin && s.admin.ten) || "chưa có"),
      "Hôm nay: " + (s.goi_hom_nay || 0) + " lần gọi Claude"]];
  }
  if (k === "dung") return ["Dừng khẩn cấp", ["Bot ngừng mọi lô ngay, không gửi gì."]];
  if (k === "tat") return ["Tắt bot", ["Tắt hẳn ZaloBot, đóng Chrome của bot.", "Bật lại bằng biểu tượng ZaloBot."]];
  if (k === "lai") return ["Bot đang dừng", ["Bấm 2 lần để chạy lại.", "Không gửi bù tin trong lúc dừng."]];
  if (k === "chat") return ["Trợ lý cấu hình", ["Nhắn bằng lời để đổi cấu hình.", "Có Lịch sử và Hoàn tác."]];
  if (k === "caidat") return ["Cài đặt", ["Kết nối Zalo · Claude · admin", "Cài lần đầu"]];
  const p = PHAN_HE.find((x) => x.id === k);
  return p ? [p.label, p.tom ? p.tom() : []] : ["", []];
}
function ganThe(el) {
  const the = $("#the-noi");
  const hien = () => {
    const [ten, dong] = noiDungThe(el.dataset.the);
    $("b", the).textContent = ten;
    $("div", the).replaceChildren(...dong.filter(Boolean).map((x) => mo("div", { textContent: x })));
    the.hidden = false;
    const r = el.getBoundingClientRect(), h = the.offsetHeight;
    the.style.left = r.right + 10 + "px";
    the.style.top = Math.max(8, Math.min(innerHeight - h - 8, r.top + r.height / 2 - h / 2)) + "px";
  };
  const an = () => { the.hidden = true; };
  el.addEventListener("mouseenter", hien); el.addEventListener("focus", hien);
  el.addEventListener("mouseleave", an); el.addEventListener("blur", an); el.addEventListener("click", an);
}

// Dừng: một bấm (khẩn cấp). Chạy lại: hai bước. Có ở đáy thanh bên và khối K4 trong Kết nối.
async function dungNgay() {
  try { const r = await goi("/api/dung", { dung: true }); thongBao(r.ok ? "Đã dừng khẩn cấp" : "Không dừng được: " + await docLoi(r)); }
  catch (e) { thongBao(chuLoi(e)); }
  lamMoiState();
}
async function chayLai() {
  try { const r = await goi("/api/dung", { dung: false }); thongBao(r.ok ? "Đã chạy lại, không gửi bù" : "Không chạy lại được: " + await docLoi(r)); }
  catch (e) { thongBao(chuLoi(e)); }
  lamMoiState();
}
$("#sb-nut-dung").onclick = dungNgay; $("#k4-dung").onclick = dungNgay;
haiBuoc($("#sb-nut-lai"), "Bấm lần nữa để chạy lại", chayLai);
haiBuoc($("#k4-lai"), "Bấm lần nữa để chạy lại", chayLai);

// Vẽ từ một trạng thái cho sẵn (test cũ gọi ve(s) trực tiếp).
function ve(s) { S = s; SLoi = ""; veThanhBen(); if (lamMoiCua.ketnoi) lamMoiCua.ketnoi(); }
$("#thoat").onclick = async () => { try { await goi("/api/thoat", {}); } catch (e) { /* vẫn tải lại */ } location.reload(); };

// ---------------------------------------------------------------- phân hệ: Kết nối
function mountKetNoi(sec) {
  const tt = $("[data-tt]", sec), nd = $("[data-noi-dung]", sec);
  const fPv = $("#f-pv"), fMd = $("#f-model");
  const xongPv = theoDoiSua(fPv), xongMd = theoDoiSua(fMd);
  fPv.onsubmit = async (ev) => {
    ev.preventDefault();
    if (await chayLuu($("button", fPv), $(".tt-luu", fPv), () => goi("/api/pham-vi-luu", { pham_vi_luu: $("#k1-pv").value }),
      "Đã lưu, áp dụng từ tin kế tiếp")) { xongPv(); lamMoiState(); }
  };
  $("#k2-chon").onchange = () => { const v = $("#k2-chon").value; $("#k2-model").hidden = v !== ""; if (v) $("#k2-model").value = v; else $("#k2-model").focus(); };
  fMd.onsubmit = async (ev) => {
    ev.preventDefault();
    const m = $("#k2-chon").value || $("#k2-model").value.trim();
    if (!m) { const o = $(".tt-luu", fMd); o.className = "tt-luu bad"; o.textContent = "Chưa gõ tên model"; return; }
    if (await chayLuu($("button", fMd), $(".tt-luu", fMd), () => goi("/api/model", { model: m }), "Đã lưu model mặc định")) { xongMd(); lamMoiState(); }
  };
  $("#k1-mo").onclick = () => moCuaSo();
  const tq = $("#k5-tq"), tqTt = $("#k5-tt"), tqLuu = $("#k5-luu");
  tq.onchange = async () => {  // 19-0: lưu ngay khi gạt công tắc
    const bat = tq.checked; tq.disabled = true; tqLuu.className = "tt-luu"; tqLuu.textContent = "";
    try {
      const r = await goi("/api/tro-ly-toan-quyen", { bat });
      if (!r.ok) throw new Error(await docLoi(r));
      tqLuu.className = "tt-luu ok"; tqLuu.textContent = bat ? "Đã bật, phiên chat mới" : "Đã tắt, phiên chat mới"; lamMoiState();
    } catch (e) { tq.checked = !bat; tqLuu.className = "tt-luu bad"; tqLuu.textContent = "Không lưu được: " + e.message; }
    tq.disabled = false; tqTt.textContent = tq.checked ? "Bật" : "Tắt";
  };

  return function lamMoi() {
    if (!S) { ttMan(tt, SLoi ? "loi" : "tai", SLoi ? "Không tải được tình trạng: " + SLoi : "Đang tải…"); nd.hidden = true; return; }
    ttMan(tt, ""); nd.hidden = false;
    const s = S, [, lop, chu] = tinhTrangZalo(s);
    $("#k1-tt").className = "pill " + lop; $("#k1-tt").textContent = chu;
    const sot = $("#k1-sot");
    sot.hidden = !s.khoang_sot;
    const [, tu, den] = String(s.khoang_sot || "").match(/^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)-(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)?$/) || [];
    const khoang = den ? "trong khoảng " + tu + " đến " + den : "từ " + tu + " tới nay (chưa đọc lại được)";
    sot.textContent = (s.mo_lai === "het_luot" ? "Đã mở lại Chrome 3 lần trong 10 phút, bot dừng tự mở lại. " : "") +
      "Có thể sót tin " + khoang + ". Đã lấy lại " + (s.lay_lai_so || 0) +
      " tin; Zalo có thể không gửi lại đủ tin trong khoảng này, admin hãy xem lại nhóm trên Zalo.";
    if (!tq.disabled) { tq.checked = s.tro_ly_toan_quyen !== false; tqTt.textContent = tq.checked ? "Bật" : "Tắt"; }
    $("#k1-ten").textContent = s.ten_nick || "Chưa có tên nick";
    $("#k-im").hidden = !s.im_tin;
    $("#k-im").textContent = s.im_tin + " nơi đang nghe mà lâu không có tin mới. Xem lại kết nối Zalo hoặc nhóm đó trên Zalo.";
    if (!dangSua(fPv)) $("#k1-pv").value = s.pham_vi_luu;
    if (s.claude) {
      $("#k2-tt").className = "pill " + (s.claude.dang_nhap ? "ok" : "bad");
      $("#k2-tt").textContent = s.claude.dang_nhap ? "Claude đã đăng nhập" : "Claude chưa đăng nhập";
      $("#k2-goi").textContent = "Hôm nay: " + s.goi_hom_nay + " lần gọi";
      if (!dangSua(fMd)) {
        const co = ["sonnet", "opus", "haiku"].includes(s.model_mac_dinh);
        $("#k2-chon").value = co ? s.model_mac_dinh : "";
        $("#k2-model").value = s.model_mac_dinh; $("#k2-model").hidden = co;
      }
      $("#k3-ten").textContent = s.admin ? s.admin.ten || "Admin" : "Chưa có admin";
      $("#k3-ten").className = s.admin ? "" : "pill bad";
      $("#k3-uid").textContent = s.admin ? s.admin.uid_che : "";
      $("#k4-dung").disabled = !!s.dung; $("#k4-lai").disabled = !s.dung;
    }
  };
}

async function moCuaSo() {
  try { const r = await goi("/api/mo-cua-so", {}); thongBao(r.ok ? "Đã chuyển sang tab Zalo trong cửa sổ Chrome của bot" : "Không gửi được: " + await docLoi(r)); }
  catch (e) { thongBao(chuLoi(e)); }
}

// ---------------------------------------------------------------- phân hệ: Nhóm (kiểu Zalo Web + thẻ phân vai)
const MAU_AV = ["#2563eb", "#0f766e", "#b45309", "#7c3aed", "#be185d", "#15803d", "#0369a1", "#9f1239"];
function veAvatar(el, ten) {
  const t = (ten || "?").trim();
  let h = 0; for (const c of t) h = (h * 31 + c.codePointAt(0)) >>> 0;
  el.textContent = t.charAt(0).toUpperCase(); el.style.background = MAU_AV[h % MAU_AV.length];
}
const QUYEN_THUONG = QUYEN.filter((q) => q !== "fm");
const CN = { moi_tin: "Đọc mọi tin, tự chọn lúc trả lời", goi_ten: "Chỉ khi được gọi tên" };

function mountNhom(sec) {
  const tt = $("[data-tt]", sec), fVai = $("#f-vai"), fQ = $("#f-quyen");
  let ds = [], chon = null, daChon = null, daTai = false, man = null, theDs = [], coLuat = false;
  const xongQ = theoDoiSua(fQ, (sua) => { if (sua) { const o = $(".tt-luu", fQ); o.className = "tt-luu warn"; o.textContent = "Chưa lưu"; } });
  const nhomChon = () => ds.find((x) => x.thread === chon);

  async function lamMoi() {
    if (!daTai) ttMan(tt, "tai", "Đang tải…");
    try {
      const r = await goi("/api/nhom?q=" + encodeURIComponent($("#n1-tim").value) + "&loc=" + $("#n1-loc").value);
      if (!r.ok) throw new Error(await docLoi(r));
      const j = await r.json(); ds = j.nhom; theDs = j.the_ds || []; coLuat = !!j.co_luat; daTai = true; veRieng(j);
      if (!$("#n1-tim").value && $("#n1-loc").value === "tat_ca") TOM.nhom = ds;
      const loc = $("#n1-tim").value || $("#n1-loc").value !== "tat_ca";
      ttMan(tt, ds.length ? "" : "rong", loc ? "Không có nhóm nào khớp" : "Chưa có nhóm nào. Nối Zalo rồi nhắn thử một tin trong nhóm.");
      veDs(); veChiTiet();
    } catch (e) { ttMan(tt, "loi", "Không tải được: " + moTaLoi(e)); }
  }

  function veDs() {
    $("#n1-ds").replaceChildren(...ds.map((g) => {
      const b = mo("button", { className: "zl-muc tt-" + g.trang_thai + (g.thread === chon ? " on" : ""), type: "button" });
      const av = mo("span", { className: "av" }); veAvatar(av, g.ten);
      const chu = mo("span", { className: "zl-chu" });
      const dong2 = mo("span", { className: "zl-phu" });
      dong2.append(mo("span", { className: "dot " + g.trang_thai }), document.createTextNode(TT[g.trang_thai] || ""));
      chu.append(mo("b", { textContent: g.ten || "(chưa có tên)" }), dong2);
      b.append(av, chu);
      if (g.chua_xu_ly) b.append(mo("span", { className: "dem-tin", textContent: g.chua_xu_ly, title: g.chua_xu_ly + " tin chưa xử lý" }));
      b.onclick = () => {
        if ((dangSua(fVai) || dangSua(fQ)) && g.thread !== chon) { thongBao("Còn thay đổi chưa lưu. Lưu hoặc Huỷ trước."); return; }
        chon = g.thread; veDs(); veChiTiet();
      };
      return b;
    }));
  }

  // Nhóm chưa nghe và chưa có quyền nào: mặc định tick hết quyền thường (trừ toàn quyền máy), admin bấm Lưu quyền để áp.
  function dienQuyen(g) {
    const moi = !g.nghe && !g.quyen.length;
    $$("[data-q]", fQ).forEach((c) => { c.checked = moi ? c.dataset.q !== "fm" : g.quyen.includes(c.dataset.q); });
    $("#n5-fm-the").hidden = !g.la_rieng_admin;
    $("#n5-fm-ok").checked = false; $("#n5-fm-xn").hidden = true; $("#n5-nhanh").value = "";
    xongQ(); $(".tt-luu", fQ).textContent = "";
    if (moi) { const o = $(".tt-luu", fQ); o.className = "tt-luu warn"; o.textContent = "Mặc định chọn hết · chưa lưu"; }
  }
  const tenThe = (v) => v === "-" ? "Không thẻ" : v === "" ? "Tự theo tên tệp" : ((theDs.find((t) => t.duong === v) || {}).ten || v);
  function dienTheChon(sel, v) {
    sel.replaceChildren(new Option("Tự theo tên tệp", ""), new Option("Không thẻ", "-"), ...theDs.map((t) => new Option((t.nhom_con ? t.nhom_con + " / " : "") + t.ten, t.duong)));
    if (v && ![...sel.options].some((o) => o.value === v)) sel.append(new Option(v + " (không còn)", v));
    sel.value = v;
  }
  function veRieng(j) {
    $("#n8-rieng").hidden = !coLuat;
    if (!coLuat) return;
    const sel = $("#n8-rieng-the");
    if (document.activeElement !== sel) dienTheChon(sel, j.the_rieng || "");
    $("#n8-rieng-loi").hidden = !j.the_rieng_loi; $("#n8-rieng-loi").textContent = j.the_rieng_loi || "";
  }
  $("#n8-rieng-the").onchange = async (ev) => {
    try { const r = await goi("/api/nhom/" + encodeURIComponent("@rieng"), { the: ev.target.value }); thongBao(r.ok ? "Đã đổi thẻ chung của chat riêng" : "Không làm được: " + await docLoi(r)); } catch (e) { thongBao(chuLoi(e)); }
    lamMoi();
  };
  // 15-A: khối "Bot đang đọc gì" + sáu ô của thẻ, đổ từ /api/luat/ban-doc (máy tách mục thẻ, JS chỉ vẽ bằng textContent).
  let docKey = "", docSeq = 0, docChu = "", docDau = "";
  async function taiDoc(g) {
    const key = [g.thread, g.the, g.the_dung, g.vai, g.the_loi, coLuat].join("|");
    const doiKhoa = key !== docKey, mine = ++docSeq;
    if (doiKhoa) { docKey = key; docDau = ""; $("#n9-van").hidden = true; $("#n9-toan").textContent = "Xem toàn văn"; docChu = ""; }
    $("#n9-doc").hidden = !coLuat;
    if (!coLuat) return;
    try {
      const r = await goi("/api/luat/ban-doc?thread=" + encodeURIComponent(g.thread));
      if (mine !== docSeq) return;
      if (!r.ok) { $("#n9-tt").textContent = "Không xem được: " + await docLoi(r); return; }
      const j = await r.json();
      if (mine !== docSeq) return;  // await json xong mới kiểm lại: đổi nhóm lúc đang đọc thân thư
      const dau = (j.ma || "") + ":" + (j.chu || "").length;  // 16-C: mã kiểm hoặc độ dài đổi (vd thêm tệp vào tai-lieu/) thì vẽ lại, không cần F5
      if (!doiKhoa && dau === docDau) return;
      docDau = dau; docChu = j.chu || "";
      if (!$("#n9-van").hidden) $("#n9-van").replaceChildren(docChu ? mdVe(docChu, new Set()) : mo("p", { className: "hint", textContent: "Nơi này chưa có bản đọc, bot đang dùng ô Vai cũ." }));
      $("#n9-tt").textContent = (j.the_dung ? "Thẻ đang dùng: " + (j.ten_the || j.the_dung) + " (" + j.the_dung + ")" : "Không thẻ, dùng luật chung") +
        (j.ma ? " · mã kiểm " + j.ma : "") + (j.ghep_luc ? " · ghép lúc " + gioDai(j.ghep_luc) : "");
      $("#n9-loi").hidden = !j.loi.length; $("#n9-loi").textContent = j.loi.join("\n"); $("#n9-loi").style.whiteSpace = "pre-wrap";
      $("#n9-cb").hidden = !j.canh_bao.length; $("#n9-cb").textContent = j.canh_bao.map((x) => (x.ma ? x.ma + " · " : "") + x.loi).join("\n"); $("#n9-cb").style.whiteSpace = "pre-wrap";
      $("#n9-toan").disabled = !docChu;
    } catch (e) { thongBao(chuLoi(e)); }
  }
  $("#n9-toan").onclick = async () => {
    const v = $("#n9-van");
    if (!v.hidden) { v.hidden = true; $("#n9-toan").textContent = "Xem toàn văn"; return; }
    const g = nhomChon();  // 16-C: luôn hỏi lại bản đọc, không dùng bản đã tải
    if (g) {
      try {
        const r = await goi("/api/luat/ban-doc?thread=" + encodeURIComponent(g.thread));
        const j = r.ok ? await r.json() : null;
        if (nhomChon()?.thread !== g.thread) return;  // đã đổi nhóm lúc chờ: không vẽ bản đọc của nhóm cũ
        if (j) { docChu = j.chu || ""; docDau = (j.ma || "") + ":" + docChu.length; }
      } catch (e) { thongBao(chuLoi(e)); return; }
    }
    v.replaceChildren(docChu ? mdVe(docChu, new Set()) : mo("p", { className: "hint", textContent: "Nơi này chưa có bản đọc, bot đang dùng ô Vai cũ." }));
    v.hidden = false; $("#n9-toan").textContent = "Ẩn toàn văn";
  };
  $("#n10-mo").onclick = async () => {
    const g = nhomChon(); if (!g) return;
    try { const r = await goi("/api/nhom/" + encodeURIComponent(g.thread) + "/mo-thu-muc", {}); thongBao(r.ok ? "Đã mở thư mục nhóm" : "Không mở được: " + await docLoi(r)); } catch (e) { thongBao(chuLoi(e)); }
  };
  // 17-2: "Thẻ vai của bot" sửa ngay trên màn. Máy tách ô (/api/the-vai), uid không ra trang (chỉ khoá k + tên che); mọi chữ vẽ bằng textContent.
  // Lưu ghi đúng mục của the/<thread>.md qua đường ghi luật (soát, Lịch sử, Hoàn tác). "Nhờ agent" chỉ điền sẵn vào ô, chưa ghi gì.
  const xongVai = theoDoiSua(fVai, (sua) => { if (sua) { const o = $(".luu .tt-luu", fVai); o.className = "tt-luu warn"; o.textContent = "Chưa lưu"; } });
  const danhDau = () => fVai.dispatchEvent(new Event("change"));
  let tv = null, tvSeq = 0, nlDs = [], knDs = [], vaiDs = [];
  function veChips() {
    if (!tv) return;
    const nl = Object.fromEntries(tv.chon.nang_luc.map((x) => [x.duong, x])), kn = Object.fromEntries(tv.chon.ky_nang.map((x) => [x.ma, x]));
    const chip = (v, chu, href, bo) => {
      const c = mo("span", { className: "tv-chip" }); c.dataset.v = v;
      c.append(mo("a", { href, textContent: chu }));
      const b = mo("button", { type: "button", className: "tv-bo", textContent: "×", title: "Bỏ" });
      b.onclick = () => { bo(v); veChips(); danhDau(); };
      c.append(b); return c;
    };
    $("#tv-vai-ds").replaceChildren(...vaiDs.map((v) => chip(v, v, "#luat", (x) => { vaiDs = vaiDs.filter((y) => y !== x); })));
    $("#tv-nl").replaceChildren(...nlDs.map((d) => chip(d, nl[d] ? (nl[d].ten || nl[d].ma) : d, "#luat/nang-luc/" + encodeURIComponent(d), (v) => { nlDs = nlDs.filter((x) => x !== v); })));
    $("#tv-kn").replaceChildren(...knDs.map((m) => chip(m, m + (kn[m] && kn[m].ten ? " · " + kn[m].ten : ""),
      kn[m] && kn[m].duong ? "#luat/ky-nang/" + encodeURIComponent(kn[m].duong) : "#luat/ky-nang", (v) => { knDs = knDs.filter((x) => x !== v); })));
  }
  function dongNgoaiLe(chu) {
    const d = mo("div", { className: "tv-ng-dong" });
    const o = mo("input", { className: "tv-ng-o", maxLength: 300 }); o.value = chu;
    const b = mo("button", { type: "button", className: "btn sm ghost", textContent: "Xoá" });
    b.onclick = () => { d.replaceWith(); danhDau(); };
    d.append(o, b); return d;
  }
  function veThe(j) {
    tv = j; const t = j.the, ch = j.chon;
    $("#tv-tep").textContent = (j.co_tep ? "Tệp thẻ: luat/" : "Chưa có thẻ, Lưu sẽ tạo luat/") + j.duong + (j.vai_cu ? " · chữ ô vai cũ sẽ dồn vào thẻ" : "");
    vaiDs = (t.vai || "").split(", ").map((x) => x.trim()).filter(Boolean);
    const sv = $("#tv-vai"); sv.replaceChildren(new Option("+ Thêm vai…", ""), ...[...new Set([...ch.vai, ...vaiDs])].map((v) => new Option(v, v)));
    sv.value = "";
    nlDs = t.nang_luc.slice(); knDs = t.ky_nang.slice(); veChips();
    const chonDs = (sel, ds, dau, chiTen) => { sel.replaceChildren(new Option(dau, ""), ...ds.map((x) => new Option(chiTen && x.ten ? x.ten : x.ma + (x.ten ? " · " + x.ten : ""), x.gt))); sel.value = ""; };
    chonDs($("#tv-nl-them"), ch.nang_luc.map((x) => ({ ...x, gt: x.duong })), "+ Thêm năng lực…", true);
    chonDs($("#tv-kn-them"), ch.ky_nang.map((x) => ({ ...x, gt: x.ma })), "+ Thêm kỹ năng…");
    const dt = $("#tv-dt");
    if (!j.thanh_vien.length) dt.replaceChildren(mo("div", { className: "hint", textContent: t.doi_tuong_chu ? "Đang ghi: " + t.doi_tuong_chu : "Chưa có thành viên nào (bot chưa thấy ai nhắn ở đây)." }));
    else dt.replaceChildren(...j.thanh_vien.map((m) => {
      const d = mo("div", { className: "tv-tv" }); d.dataset.k = m.k;
      const s = mo("select", { className: "chip-loc" }); s.append(new Option("— chọn vai —", ""), ...ch.doi_tuong.map((x) => new Option(x.ma + (x.ten ? " · " + x.ten : ""), x.ma)));
      s.value = t.doi_tuong[m.k] || "";
      const ten = m.ten || "(chưa có tên)", chuDau = ten.split(/\s+/).filter(Boolean).slice(-2).map((x) => x[0].toUpperCase()).join("") || "?";
      const av = mo("span", { className: "av tv-av", textContent: chuDau }); av.style.background = "hsl(" + ([...m.k].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 360, 7)) + ",45%,38%)";
      const nd = mo("span", { className: "tv-nd" }); nd.append(mo("b", { className: "tv-ten", textContent: ten }), mo("small", { className: "tv-che", textContent: m.che }));
      d.classList.toggle("thieu", !(t.doi_tuong[m.k]));
      s.onchange = () => d.classList.toggle("thieu", !s.value);
      d.append(av, nd, s);
      return d;
    }));
    $("#tv-qt").value = t.chay_quy_trinh || "";
    $("#tv-ng").replaceChildren(...t.ngoai_le.map(dongNgoaiLe));
    $("#n6-model").value = j.model || "";
    xongVai(); $(".luu .tt-luu", fVai).textContent = ""; $("#tv-ai-tt").textContent = "";
  }
  async function taiThe(g) {
    const mine = ++tvSeq;
    $$(".tv-the", fVai).forEach((e) => { e.hidden = !coLuat; }); $("#tv-tep").hidden = !coLuat;
    $("#n6-cn").value = g.cach_noi || "moi_tin"; $("#n6-model").value = g.model || "";
    tv = null; xongVai();
    if (!coLuat) { $("#tv-tep").textContent = ""; return; }
    try {
      const r = await goi("/api/the-vai?thread=" + encodeURIComponent(g.thread));
      if (mine !== tvSeq) return;
      if (!r.ok) { $("#tv-tep").textContent = "Không đọc được thẻ: " + await docLoi(r); return; }
      const j = await r.json();
      if (mine !== tvSeq || nhomChon()?.thread !== g.thread) return;
      veThe(j); $("#n6-cn").value = g.cach_noi || "moi_tin";
    } catch (e) { thongBao(chuLoi(e)); }
  }
  function dienVai(g) {
    const t = $("#n10-ten"); t.replaceChildren();
    if (g.thu_muc) t.append("Thư mục: ", mo("b", { className: "duong-tm", textContent: "nhom/" + g.thu_muc }));
    taiDoc(g);
  }
  $("#tv-vai").onchange = (ev) => { const v = ev.target.value; ev.target.value = ""; if (v && !vaiDs.includes(v)) { vaiDs.push(v); veChips(); danhDau(); } };
  $("#tv-nl-them").onchange = (ev) => { const v = ev.target.value; ev.target.value = ""; if (v && !nlDs.includes(v)) { nlDs.push(v); veChips(); danhDau(); } };
  $("#tv-kn-them").onchange = (ev) => { const v = ev.target.value; ev.target.value = ""; if (v && !knDs.includes(v)) { knDs.push(v); veChips(); danhDau(); } };
  $("#tv-ng-them").onclick = () => { const o = $("#tv-ng-moi"), v = o.value.trim(); if (!v) return; $("#tv-ng").append(dongNgoaiLe(v)); o.value = ""; danhDau(); };
  $("#tv-ng-moi").addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); $("#tv-ng-them").click(); } });
  async function nhoAgent(cau, khiCo) {
    const o = $("#tv-ai-tt"); o.className = "hint"; o.textContent = "Đang nhờ agent… (chỉ điền vào ô, chưa lưu)";
    try {
      const r0 = await goi("/api/agent"); const truoc = r0.ok ? (await r0.json()).tin.map((x) => x.id) : [];
      const r = await goi("/api/agent/gui", { chu: cau });
      if (!r.ok) { o.textContent = "Agent không nhận: " + await docLoi(r); return; }
      for (let i = 0; i < 240; i++) {
        await new Promise((z) => setTimeout(z, 1000));
        const j = await (await goi("/api/agent")).json();
        const moi = j.tin.filter((x) => x.ai === "agent" && !truoc.includes(x.id));
        if (j.dang_lam || !moi.length) continue;
        const chu = moi[moi.length - 1].chu, m = /```(?:json)?\s*([\s\S]*?)```/.exec(chu);
        let d = null;
        try { d = JSON.parse(m ? m[1] : chu); } catch (e) { /* không đúng khuôn */ }
        if (d === null || typeof d !== "object") { o.textContent = "Agent trả lời không đúng khuôn, chưa điền gì."; return; }
        khiCo(d); danhDau(); o.textContent = "Agent đã điền sẵn. Xem lại rồi bấm Lưu thẻ."; return;
      }
      o.textContent = "Agent chưa trả lời, thử lại sau.";
    } catch (e) { o.textContent = chuLoi(e); }
  }
  $("#tv-dt-ai").onclick = () => {
    const g = nhomChon(), tvs = $$(".tv-tv", fVai); if (!g || !tv) return;
    if (!tvs.length) { thongBao("Chưa có thành viên để đề xuất"); return; }
    const ten = tvs.map((d, i) => (i + 1) + ". " + $(".tv-ten", d).textContent).join("; ");
    const bang = tv.chon.doi_tuong.map((x) => x.ma + " · " + x.ten).join("; ");
    nhoAgent("Đề xuất mã đối tượng cho từng thành viên của nơi \"" + (g.ten || "") + "\". Bảng đối tượng: " + bang + ". Thành viên: " + ten +
      ". KHÔNG đổi cấu hình, KHÔNG ghi tệp. Chỉ trả lời một khối ```json``` dạng {\"1\": \"D1\", \"2\": \"D3\"}.", (d) => {
      tvs.forEach((dv, i) => { const v = d[String(i + 1)], s = $("select", dv); if (typeof v === "string" && [...s.options].some((x) => x.value === v)) s.value = v; });
    });
  };
  $("#tv-ng-ai").onclick = () => {
    const g = nhomChon(); if (!g || !tv) return;
    nhoAgent("Đề xuất ngoại lệ riêng cho nơi \"" + (g.ten || "") + "\", mỗi dòng dạng: nội dung · nguồn · ngày dd/mm. KHÔNG đổi cấu hình, KHÔNG ghi tệp. " +
      "Chỉ trả lời một khối ```json``` dạng [\"…\", \"…\"].", (d) => {
      if (Array.isArray(d)) d.filter((x) => typeof x === "string" && x.trim()).slice(0, 20).forEach((x) => $("#tv-ng").append(dongNgoaiLe(x.trim().slice(0, 300))));
    });
  };

  // 15-D1: đổi nhóm thì khung xem trực tiếp rời phiên cũ (phiên vẫn chạy, nút Đóng của nhóm đó vẫn dùng được); nhóm mới có phiên mở thì gắn lại đúng phiên của nó.
  function roiKhung() {
    if (!man) return;
    man.es.close(); man.t.dispose(); $("#n7-man").replaceChildren(); $("#n7-man").hidden = true; man = null;
  }
  function veChiTiet() {
    const g = nhomChon();
    if (man && (!g || man.thread !== g.thread)) roiKhung();
    $("#chitiet").hidden = !g; $("#ct-rong").hidden = !!g;
    if (!g) return;
    $("#ct-ten").textContent = g.ten || "(chưa có tên)"; // chỉ hiện ở màn hẹp, màn rộng đã có tên ở cột nhóm
    $("#n3-tt").textContent = g.phien === "tat" ? "Phiên tắt" : g.trang_thai === "dang_xu_ly" ? "Đang xử lý" : "Phiên bật";
    $("#n3-phien").checked = g.phien !== "tat";
    $("#n3-xu").textContent = g.phien === "tat" && g.chua_xu_ly ? g.chua_xu_ly + " tin chưa xử lý" : "";
    $("#n2-nghe").checked = g.nghe;
    $("#n7-mo").hidden = !g.co_session || g.phien_mo || !!man;
    $("#n7-dong").hidden = !g.phien_mo;
    let daTin = false; try { daTin = !!localStorage.getItem("tin-cay:" + g.thread); } catch (e) { /* trình duyệt chặn lưu: vẫn nhắc */ }
    $("#n7-nhac").hidden = $("#n7-mo").hidden || daTin; // NK-53: chỉ nhắc trước lần mở đầu ở nơi này
    const doi = g.thread !== daChon;
    if (doi) { daChon = g.thread; $("#vai-tt").textContent = ""; taiThe(g); }
    dienVai(g);
    if (doi || !dangSua(fQ)) dienQuyen(g);
    if (g.phien_mo && !man) noiPhien(g.thread);
  }

  async function guiNhom(than) { return goi("/api/nhom/" + encodeURIComponent(chon), than); }

  // 17-2: Thẻ vai: sửa thẳng trên màn → Lưu thẻ / Huỷ.
  $("#vai-huy").onclick = () => { const g = nhomChon(); xongVai(); if (g) taiThe(g); };
  fVai.onsubmit = async (ev) => {
    ev.preventDefault();
    const g = nhomChon(); if (!g) return;
    const viec = async () => {
      if (coLuat && tv) {
        const dt = {}; $$(".tv-tv", fVai).forEach((d) => { dt[d.dataset.k] = $("select", d).value; });
        const r = await goi("/api/the-vai", { thread: g.thread, ma_cu: tv.ma, vai: vaiDs.join(", "), nang_luc: nlDs, ky_nang: knDs, doi_tuong: dt,
          chay_quy_trinh: $("#tv-qt").value, ngoai_le: $$(".tv-ng-o", fVai).map((x) => x.value).filter((x) => x.trim()), model: $("#n6-model").value });
        if (!r.ok) return r;
      }
      const than = { cach_noi: $("#n6-cn").value };
      if (!coLuat || !tv) than.model = $("#n6-model").value;
      return guiNhom(than);
    };
    if (await chayLuu($("button[type=submit]", fVai), $(".luu .tt-luu", fVai), viec, "Đã lưu thẻ")) {
      const o = $("#vai-tt"); o.className = "tt-luu ok"; o.textContent = "Đã lưu lúc " + gioNgan();
      docKey = ""; await lamMoi(); await taiThe(g);
    }
  };

  // Quyền: tick rồi Lưu quyền. fm mới cần xác nhận; quyền bot có mà giao diện chưa biết thì giữ nguyên khi lưu.
  $("#n5-nhanh").onchange = () => {
    const v = $("#n5-nhanh").value; if (!v) return;
    $$("[data-q]", fQ).forEach((c) => { if (c.dataset.q !== "fm") c.checked = v === "*" || v.split(",").includes(c.dataset.q); });
    $("#n5-nhanh").value = "";
  };
  $("[data-q=fm]", fQ).onchange = () => {
    const g = nhomChon();
    $("#n5-fm-xn").hidden = !$("[data-q=fm]", fQ).checked || (g && g.quyen.includes("fm"));
  };
  fQ.onsubmit = async (ev) => {
    ev.preventDefault();
    const g = nhomChon(); if (!g) return;
    const o = $(".tt-luu", fQ);
    const fm = $("[data-q=fm]", fQ).checked && g.la_rieng_admin, fmMoi = fm && !g.quyen.includes("fm");
    if (fmMoi && !$("#n5-fm-ok").checked) { o.className = "tt-luu bad"; o.textContent = "Tick \"Tôi hiểu, vẫn bật\" trước"; return; }
    const quyen = QUYEN.filter((q) => q === "fm" ? fm : $("[data-q=" + q + "]", fQ).checked).concat(g.quyen.filter((q) => !QUYEN.includes(q)));
    const than = { quyen }; if (fmMoi) than.xac_nhan_fm = true;
    if (await chayLuu($("button[type=submit]", fQ), o, () => guiNhom(than), "Đã lưu quyền")) { xongQ(); await lamMoi(); const g2 = nhomChon(); if (g2) dienQuyen(g2); o.className = "tt-luu ok"; o.textContent = "Đã lưu quyền lúc " + gioNgan(); }
  };

  async function lenhNhom(than, chuOk) {
    try { const r = await guiNhom(than); thongBao(r.ok ? chuOk : "Không làm được: " + await docLoi(r)); } catch (e) { thongBao(chuLoi(e)); }
    lamMoi();
  }
  $("#n2-nghe").onchange = () => lenhNhom({ nghe: $("#n2-nghe").checked }, $("#n2-nghe").checked ? "Bot đã nghe nơi này" : "Bot thôi nghe nơi này");
  $("#n3-phien").onchange = (e) => { const g = nhomChon(); if (g) lenhNhom({ phien: e.target.checked ? "bat" : "tat" }, e.target.checked ? "Đã bật phiên" : "Đã tắt phiên"); };
  haiBuoc($("#n3-moi"), "Bấm lần nữa để xoá trí nhớ", () => lenhNhom({ lam_moi: true }, "Đã làm mới trí nhớ"));

  // Phiên claude tương tác: xterm.js, chiều ra SSE (nối lại bằng Last-Event-ID, bộ đệm phát lại ở bot), chiều vào POST.
  function noiPhien(thread) {
    const t = new Terminal({ cursorBlink: true }), fit = new FitAddon.FitAddon();
    t.loadAddon(fit); $("#n7-man").hidden = false; t.open($("#n7-man")); fit.fit();
    const url = (l) => "/api/phien/" + encodeURIComponent(thread) + "/" + l;
    const es = new EventSource(url("ra"));
    es.addEventListener("ra", (e) => t.write(Uint8Array.from(atob(e.data), (c) => c.charCodeAt(0))));
    es.addEventListener("dong", () => { es.close(); t.dispose(); $("#n7-man").hidden = true; man = null; lamMoi(); });
    t.onData((d) => goi(url("vao"), { d }).catch(() => {}));
    t.onResize((z) => goi(url("co"), { cot: z.cols, hang: z.rows }).catch(() => {}));
    man = { t, es, thread, fit };
    goi(url("co"), { cot: t.cols, hang: t.rows }).catch(() => {});
  }
  // Nhóm chốt TRƯỚC await: admin đổi nhóm khi request đang chạy thì kết quả vẫn thuộc nhóm đã bấm (tin cậy, khung xem), không dính nhóm mới.
  $("#n7-mo").onclick = async () => {
    const th = chon; if (!th) return;
    try {
      const r = await goi("/api/phien/" + encodeURIComponent(th) + "/mo", { cot: 120, hang: 32 });
      if (!r.ok) return thongBao("Không mở được phiên: " + await docLoi(r));
      try { localStorage.setItem("tin-cay:" + th, "1"); } catch (e) { /* bỏ qua */ }
      if (chon === th) { roiKhung(); noiPhien(th); } // đã sang nhóm khác: không gắn; quay lại nhóm này thì veChiTiet gắn đúng phiên
      lamMoi();
    } catch (e) { thongBao(chuLoi(e)); }
  };
  $("#n7-dong").onclick = async () => {
    const th = chon; if (!th) return;
    try { await goi("/api/phien/" + encodeURIComponent(th) + "/dong", {}); } catch (e) { thongBao(chuLoi(e)); }
    lamMoi();
  };

  $("#n1-tim").oninput = lamMoi; $("#n1-loc").onchange = lamMoi;
  return lamMoi;
}

// ---------------------------------------------------------------- phân hệ: Nhắc hẹn
const LAP = { mot_lan: "Một lần", hang_ngay: "Mỗi ngày" };
function mountHen(sec) {
  const tt = $("[data-tt]", sec), hop = $("#hen-ds");
  let daTai = false;
  return async function lamMoi() {
    if ($("[data-cho]", hop)) return; // đang chờ bấm xác nhận Xoá: không vẽ lại bảng
    if (!daTai) ttMan(tt, "tai", "Đang tải danh sách hẹn…");
    try {
      const r = await goi("/api/hen");
      if (!r.ok) throw new Error(await docLoi(r));
      const ds = (await r.json()).hen; daTai = true; TOM.hen = ds.length;
      if (!ds.length) { ttMan(tt, "rong", "Chưa có hẹn nào. Admin nhắn cho bot để đặt hẹn, ví dụ: \"8 giờ sáng mai nhắc nhóm nộp bài\"."); hop.replaceChildren(); return; }
      ttMan(tt, "");
      const t = mo("table"), dau = mo("tr");
      dau.append(...["Nhóm", "Giờ", "Lặp", "Nội dung", "Lần kế", "Lần trước", ""].map((x) => mo("th", { textContent: x })));
      t.append(dau);
      ds.forEach((h) => {
        const tr = mo("tr"), nut = mo("button", { className: "btn sm", textContent: "Xoá", type: "button" });
        haiBuoc(nut, "Bấm lần nữa để xoá", async () => {
          try { const x = await goi("/api/hen/" + h.id + "/xoa", {}); thongBao(x.ok ? "Đã xoá hẹn" : "Không xoá được: " + await docLoi(x)); }
          catch (e) { thongBao(chuLoi(e)); }
          lamMoi();
        });
        const td = mo("td"); td.append(nut);
        tr.append(...[h.ten_nhom, h.gio, LAP[h.lap] || h.lap, h.noi_dung, gioDai(h.ke), gioDai(h.truoc)].map((x) => mo("td", { textContent: x })), td);
        t.append(tr);
      });
      hop.replaceChildren(t);
    } catch (e) { ttMan(tt, "loi", "Không tải được danh sách hẹn: " + moTaLoi(e)); }
  };
}

// ---------------------------------------------------------------- phân hệ: Luật (xem theo danh mục; sửa bằng tệp hoặc Nhập .zip)
// Bộ chuyển markdown tối thiểu, dựng bằng DOM (textContent): chữ luật là dữ liệu do người ngoài nhập qua .zip nên KHÔNG dùng innerHTML,
// không render link, ảnh hay HTML thô. Hỗ trợ: tiêu đề #, gạch đầu dòng, bảng, **đậm**, `mã`.
function mdDong(cha, chu) {
  chu.split(/(\*\*[^*]+\*\*|`[^`]+`)/).forEach((p) => {
    if (!p) return;
    if (p.length > 4 && p.startsWith("**") && p.endsWith("**")) cha.append(mo("strong", { textContent: p.slice(2, -2) }));
    else if (p.length > 2 && p[0] === "`" && p.endsWith("`")) cha.append(mo("code", { textContent: p.slice(1, -1) }));
    else cha.append(document.createTextNode(p));
  });
  return cha;
}
const mdO = (d) => d.trim().replace(/^\||\|$/g, "").split("|").map((o) => o.trim());
function mdVe(chu, dongLoi) {
  const goc = mo("div"), L = chu.split("\n"), loi = dongLoi || new Set();
  const danh = (e, i) => { e.dataset.dong = i + 1; loi.has(i + 1) && e.classList.add("co-loi"); return e; };
  let i = 0;
  while (i < L.length) {
    const d = L[i], tieuDe = /^(#{1,4})\s+(.*)$/.exec(d);
    if (tieuDe) { goc.append(danh(mdDong(mo("h" + tieuDe[1].length), tieuDe[2]), i)); i++; }
    else if (d.startsWith("|") && i + 1 < L.length && /^\|[\s:|-]+\|?\s*$/.test(L[i + 1])) {
      const bang = mo("table"), dau = mo("tr");
      mdO(d).forEach((o) => dau.append(mdDong(mo("th"), o)));
      bang.append(danh(dau, i)); i += 2;
      for (; i < L.length && L[i].startsWith("|"); i++) {
        const tr = mo("tr"); mdO(L[i]).forEach((o) => tr.append(mdDong(mo("td"), o))); bang.append(danh(tr, i));
      }
      goc.append(bang);
    } else if (/^\s*[-*]\s+/.test(d)) {
      const ul = mo("ul");
      for (; i < L.length && /^\s*[-*]\s+/.test(L[i]); i++) ul.append(danh(mdDong(mo("li"), L[i].replace(/^\s*[-*]\s+/, "")), i));
      goc.append(ul);
    } else { if (d.trim()) goc.append(danh(mdDong(mo("p"), d), i)); i++; }
  }
  return goc;
}
const NHAN_MAY = { may: "Máy chặn", mot_phan: "Máy chặn một phần", bo_nao: "LLM giữ", chua: "Chưa gắn nhãn" };
const ngayNgan = (s) => s ? new Date(s * 1000).toLocaleDateString("vi-VN") : "—";

function mountLuat(sec) {
  const tt = $("[data-tt]", sec), hopNhom = $("#lu-nhom"), dm = $("#lu-dm"), nd = $("#lu-nd");
  let dau = "", daTai = false, d = null, khoa = "", seq = 0, sua = null; // sua = {duong, hash, o}: đang sửa tay một tệp
  const mo_ = new Set();
  const giaiMa = (x) => { try { return decodeURIComponent(x); } catch (e) { return ""; } }; // hash hỏng (%ZZ): về trang đầu danh mục
  const duongHash = () => { const p = location.hash.slice(1).split("/"); return p[0] === "luat" && p[1] ? { dm: giaiMa(p[1]), muc: p[2] ? giaiMa(p[2]) : "" } : { dm: "", muc: "" }; };
  const chon = (ma, duong) => { location.hash = "#luat/" + ma + "/" + encodeURIComponent(duong); $("#lu-dm").classList.add("dong"); };
  const tim = (duong) => { for (const g of d.danh_muc) { const m = g.muc.find((x) => x.duong === duong); if (m) return [g, m]; } return [null, null]; };
  function veDanhMuc(r) {
    dm.replaceChildren(...d.danh_muc.map((g) => {
      const hop = mo("div"), t = mo("button", { className: "lu-dmt" + (g.ma === r.dm ? " on" : ""), type: "button" });
      t.append(mo("b", { textContent: (mo_.has(g.ma) ? "▾ " : "▸ ") + g.ten }), mo("small", { textContent: g.muc.length + " mục · " + g.mo_ta }));
      t.onclick = () => { const dangMo = mo_.has(g.ma); mo_.clear(); dangMo || mo_.add(g.ma); veDanhMuc(duongHash()); }; // chỉ một danh mục mở
      hop.append(t);
      if (mo_.has(g.ma)) {
        const ds = mo("div", { className: "lu-dms" });
        let nhomCu = null;
        g.muc.forEach((m) => {
          if (m.nhom_con && m.nhom_con !== nhomCu) ds.append(mo("div", { className: "lu-nhomcon", textContent: m.nhom_con }));
          nhomCu = m.nhom_con;
          const a = mo("button", { className: "lu-tep" + (g.ma === r.dm && m.duong === r.muc ? " on" : ""), type: "button", title: m.duong });
          if (m.loi.length) a.append(mo("i", { className: "lu-cham", title: m.loi.length + " lỗi" }));
          else if (m.canh_bao.length) a.append(mo("i", { className: "lu-cham vang", title: m.canh_bao.length + " cảnh báo" }));
          a.append(mo("span", { className: "ma", textContent: maNgan(m.ma) }), mo("span", { className: "lu-ten-muc", textContent: m.ten }),
            mo("small", { textContent: m.so_dong + " dòng · " + ngayNgan(m.sua_luc) }));
          a.onclick = () => chon(g.ma, m.duong);
          ds.append(a);
        });
        hop.append(ds);
      }
      return hop;
    }));
  }
  const maNgan = (ma) => (/^(\d{1,3}|[A-Z]{2}\d{1,3})$/.test(ma) ? ma : ""); // ma dài (tên tệp) không phải mã: bỏ, chừa cột cố định
  const chip = (cha, chu, dich) => {
    const c = dich ? mo("a", { className: "lu-chip", href: "#luat/" + dich, textContent: chu }) : mo("span", { className: "lu-chip", textContent: chu });
    cha.append(c);
  };
  function veThe(m, g) {
    const o = mo("div", { className: "lu-the" }), dong = (nhan, ...x) => { const e = mo("div"); e.append(mo("b", { textContent: nhan + ": " }), ...x); o.append(e); };
    const noi = mo("span"); m.noi.length ? m.noi.forEach((t) => chip(noi, t)) : noi.append("chưa gắn nơi nào");
    dong("Nơi đang gắn", noi);
    dong("Vai", document.createTextNode(m.vai || "(thẻ chưa khai vai)"));
    const nl = mo("span"); m.nang_luc.length ? m.nang_luc.forEach((f) => chip(nl, tim(f)[1] ? tim(f)[1].ten : f, "nang-luc/" + encodeURIComponent(f))) : nl.append("không nối tới năng lực nào");
    dong("Năng lực", nl);
    const kn = mo("span");
    m.ky_nang.length ? m.ky_nang.forEach((ma) => { const x = d.danh_muc.find((q) => q.ma === "ky-nang").muc.find((q) => q.ma === ma); chip(kn, ma, x && "ky-nang/" + encodeURIComponent(x.duong)); }) : kn.append("không nối tới kỹ năng nào");
    dong("Kỹ năng", kn);
    dong("Ngoại lệ riêng", document.createTextNode(m.so_ngoai_le + " điều"));
    dong("Kiểm", document.createTextNode(m.loi.length + " lỗi · " + m.canh_bao.length + " cảnh báo"));
    // Khung chung kế thừa: thẻ không chép luật, bot nhận luật chung + thẻ. Sửa luật chung thì mọi thẻ tự theo.
    const kt = mo("span"), dem = (ma) => { const x = d.danh_muc.find((q) => q.ma === ma); return x && x.muc[0]; };
    [["cung", "Luật cứng"], ["mem", "Luật mềm"]].forEach(([ma, ten]) => {
      const x = dem(ma); x ? chip(kt, ten + " (" + x.dieu.length + " điều)", ma + "/" + encodeURIComponent(x.duong)) : chip(kt, ten + " (chưa có)");
    });
    const qt = d.danh_muc.find((q) => q.ma === "tong").muc.find((q) => q.duong.endsWith("/06-quyen-cong-cu.md"));
    qt ? chip(kt, "Quyền công cụ", "tong/" + encodeURIComponent(qt.duong)) : chip(kt, "Quyền công cụ (chưa có tệp)");
    dong("Khung chung kế thừa", kt);
    return o;
  }
  function veDieu(m) {
    const ds = mo("div");
    m.dieu.forEach((x) => {
      const dong = mo("div", { className: "lu-dieu" + ((m.loi || []).some((l) => l.dong === x.dong) ? " co-loi" : "") }), nhan = mo("span", { className: "lu-nhan " + x.nhan, textContent: NHAN_MAY[x.nhan] });
      nhan.title = x.nhan === "bo_nao" ? "Máy không chặn điều này, LLM tự giữ"
        : x.nhan === "chua" ? "Chưa có nhãn trong tong/08-may-chan.md"
        : x.may.map((c) => c + ": " + ((d.may_chan[c] || {}).mo_ta || "mã lạ")).join("\n");
      dong.append(mo("span", { className: "ma", textContent: x.ma }), mdDong(mo("span", { className: "chu" }), x.chu.replace(/^\s*-\s+/, "")), nhan);
      ds.append(dong);
    });
    return ds;
  }
  // Sửa luật tay: Sửa → ô chữ → Lưu / Huỷ. ma_cu = sha256 chữ lúc mở; tệp đã đổi thì máy trả 409. Soát lỗi mới thì máy giữ bản cũ.
  function veSua(m, chu, ma) {
    const bar = mo("div", { className: "row gon" }), nut = mo("button", { className: "btn sm", type: "button", textContent: "Sửa" }), kq = mo("span", { className: "hint" });
    nut.onclick = () => {
      const o = mo("textarea", { className: "lu-sua", rows: 22, spellcheck: false }); o.value = chu;
      const luu = mo("button", { className: "btn pri", type: "button", textContent: "Lưu" }), huy = mo("button", { className: "btn sm ghost", type: "button", textContent: "Huỷ" });
      const thoat = () => { sua = null; veChiTiet(duongHash()); };
      huy.onclick = thoat;
      o.addEventListener("keydown", (ev) => { if (ev.key === "Escape") thoat(); });
      luu.onclick = async () => {
        luu.disabled = true; kq.textContent = "Đang kiểm…";
        try {
          const r = await goi("/api/luat/ghi", { duong: m.duong, noi_dung: o.value, ma_cu: ma });
          if (r.ok) { sua = null; thongBao((await r.json()).doi ? "Đã lưu " + m.duong : "Nội dung không đổi"); khoa = ""; await lamMoi(); return; }
          kq.textContent = (r.status === 409 ? "Tệp đã đổi từ lúc mở. Huỷ rồi mở lại để lấy bản mới, rồi sửa tiếp. " : "Chưa lưu, giữ bản cũ: ") + await docLoi(r);
        } catch (e) { kq.textContent = chuLoi(e); }
        luu.disabled = false;
      };
      sua = { duong: m.duong, hash: location.hash, o, goc: chu };
      nd.replaceChildren(mo("div", { className: "lu-meta", textContent: "Đang sửa " + m.duong }), o, mo("div", { className: "row gon" }), kq);
      nd.children[2].append(luu, huy); o.focus();
    };
    bar.append(nut, kq);
    return bar;
  }
  async function veChiTiet(r) {
    if (sua && sua.o.value !== sua.goc) { thongBao("Còn thay đổi chưa lưu. Lưu hoặc Huỷ trước."); if (location.hash !== sua.hash) location.hash = sua.hash; return; }
    sua = null;
    const mine = ++seq;
    let [g, m] = r.muc ? tim(r.muc) : [null, null];
    if (!m) {
      g = d.danh_muc.find((q) => q.ma === r.dm) || d.danh_muc.find((q) => q.muc.length);
      m = !r.muc && g ? g.muc[0] : null;
      if (!m) { $("#lu-ten").textContent = ""; nd.replaceChildren(mo("p", { className: "hint", textContent: r.muc ? "Không có mục này (đã đổi tên hoặc bị xoá)." : "Chưa có mục nào." })); return; }
    }
    $("#lu-ten").textContent = (maNgan(m.ma) ? m.ma + " · " : "") + m.ten;
    const meta = mo("div", { className: "lu-meta", textContent: m.duong + " · " + m.so_dong + " dòng · sửa " + gioDai(m.sua_luc) });
    const phu = [meta];
    if (m.loi.length) phu.push(mo("div", { className: "lu-loi-ds", textContent: m.loi.map((l) => "dòng " + l.dong + ": " + l.loi).join("\n"), style: "white-space:pre-wrap" }));
    if (m.canh_bao.length) phu.push(mo("div", { className: "lu-loi-ds", style: "white-space:pre-wrap;border-color:var(--warn);background:var(--warn-bg);color:var(--warn)",
      textContent: m.canh_bao.map((l) => (l.dong ? "dòng " + l.dong + " · " : "") + (l.ma ? l.ma + " · " : "") + l.loi).join("\n") }));
    if (g.ma === "phan-vai") phu.push(veThe(m, g));
    nd.replaceChildren(...phu);
    try {
      const x = await goi("/api/luat/tep?duong=" + encodeURIComponent(m.duong));
      if (mine !== seq) return;
      if (!x.ok) { nd.append(mo("p", { textContent: "Không mở được: " + await docLoi(x) })); return; }
      const xj = await x.json(), chu = xj.chu;
      if (mine !== seq) return;
      nd.append(veSua(m, chu, xj.ma));
      if (m.dieu) {
        nd.append(veDieu(m));
        const cd = mo("details"); cd.append(mo("summary", { textContent: "Cả tệp" }), mdVe(chu, new Set(m.loi.map((l) => l.dong))));
        nd.append(cd);
      } else nd.append(mdVe(chu, new Set(m.loi.map((l) => l.dong))));
    } catch (e) { thongBao(chuLoi(e)); }
  }
  function veTrang() {
    const e = $("#lu-tt"), loi = d.loi.length, cb = d.danh_muc.reduce((n, g) => n + g.muc.reduce((k, m) => k + m.canh_bao.length, 0), 0), b = (c, t) => mo("b", { className: c, textContent: t });
    const pl = (c, t) => mo("span", { className: "pill " + c, textContent: t }), vet = (t) => mo("span", { className: "lu-vet", textContent: t });
    e.replaceChildren(d.dang_dung ? pl("ok", "Đang dùng") : pl("warn", "Chưa có bộ luật"),
      loi ? pl("bad", loi + " lỗi") : pl("ok", "0 lỗi"), pl(cb ? "warn" : "", cb + " cảnh báo"),
      ...(d.ghep_luc ? [vet("ghép gần nhất " + gioDai(d.ghep_luc))] : []),
      ...(d.dang_dung && loi ? [vet("bot giữ bản đọc cũ")] : []));
  }
  async function xemBanDoc(g, o) {
    try {
      const r = await goi("/api/luat/ban-doc?thread=" + encodeURIComponent(g.thread));
      if (!r.ok) { o.textContent = "Không xem được: " + await docLoi(r); return; }
      o.textContent = (await r.json()).chu || "Nơi này chưa có bản đọc, bot đang dùng ô Vai.";
    } catch (e) { thongBao(chuLoi(e)); }
  }
  function veNhom(g) {
    const x = mo("details"), t = mo("summary"), o = mo("pre", { className: "lu-chu" });
    t.append(mo("b", { textContent: g.ten || g.thread }), mo("span", { className: "hint", textContent:
      " · " + (g.the ? "thẻ " + g.the + (g.ma ? " · mã kiểm " + g.ma : "") : "chưa có thẻ") + (g.nghe ? "" : " · không nghe") }));
    const nut = mo("div", { className: "row" });
    if (g.the) {
      const a = mo("button", { className: "btn sm", type: "button", textContent: "Xem thẻ" });
      a.onclick = () => { const [q] = tim(g.the); q && chon(q.ma, g.the); window.scrollTo(0, 0); };
      const b = mo("button", { className: "btn sm", type: "button", textContent: "Xem bản đọc bot nhận" });
      b.onclick = () => xemBanDoc(g, o);
      nut.append(a, b);
    }
    x.append(t, mo("pre", { className: "lu-chu", textContent: g.vai || "(thẻ chưa khai vai)" }), nut, o);
    return x;
  }
  async function lamMoi() {
    if (!daTai) ttMan(tt, "tai", "Đang tải luật…");
    try {
      const r = await goi("/api/luat");
      if (!r.ok) throw new Error(await docLoi(r));
      const moi = await r.json(), chuoi = JSON.stringify(moi); daTai = true; TOM.luat = d = moi;
      if (sua) { // đang sửa: không vẽ lại đè ô chữ; đi chỗ khác thì chỉ cho khi chưa gõ gì
        if (location.hash === sua.hash) return;
        if (sua.o.value !== sua.goc) { thongBao("Còn thay đổi chưa lưu. Lưu hoặc Huỷ trước."); location.hash = sua.hash; return; }
        sua = null; khoa = "";
      }
      ttMan(tt, d.dang_dung ? "" : "rong", "Chưa có bộ luật. Nhập .zip, hoặc đặt tệp vào thư mục luật. Chưa có luật thì bot dùng ô Vai của từng nhóm.");
      $("#lu-hoan").disabled = !d.co_hoan_tac;
      const rt = duongHash(), k = chuoi + "|" + rt.dm + "|" + rt.muc;
      if (k === khoa) return; // không đổi dữ liệu lẫn chỗ đang xem: giữ nguyên
      const doiDuLieu = chuoi !== dau; dau = chuoi; khoa = k;
      if (rt.dm) { mo_.clear(); mo_.add(rt.dm); }
      if (!mo_.size) { const dau1 = d.danh_muc.find((q) => q.muc.length); dau1 && mo_.add(dau1.ma); }
      veTrang();
      $("#lu-loi").textContent = d.loi.join("\n"); $("#lu-loi").hidden = !d.loi.length;
      if (doiDuLieu) hopNhom.replaceChildren(...(d.nhom.length ? d.nhom.map(veNhom) : [mo("p", { className: "hint", textContent: "Chưa có nơi nào đang nghe." })]));
      veDanhMuc(rt);
      veChiTiet(rt);
    } catch (e) { ttMan(tt, "loi", "Không tải được luật: " + moTaLoi(e)); }
  }
  $("#lu-mucluc").onclick = () => dm.classList.toggle("dong");
  // Tạo thẻ: khuôn trống đi đúng đường ghi luật của công cụ luat_ghi; hoặc nhờ agent soạn (điền sẵn câu vào ô chat, admin tự bấm gửi).
  const fTao = $("#lu-tao"), ttTao = $("#lu-tao-tt");
  $("#lu-tao-mo").onclick = () => {
    fTao.hidden = !fTao.hidden; if (fTao.hidden) return;
    const gan = $("#lu-tao-gan"); gan.replaceChildren(new Option("Chưa gắn", ""), new Option("Mọi chat riêng", "@rieng"), ...(d ? d.nhom : []).map((g) => new Option(g.ten || g.thread, g.thread)));
    ttTao.textContent = ""; $("#lu-tao-ten").focus();
  };
  $("#lu-tao-huy").onclick = () => { fTao.hidden = true; };
  fTao.onsubmit = async (ev) => {
    ev.preventDefault();
    const than = { ten: $("#lu-tao-ten").value.trim(), thu_muc_con: $("#lu-tao-con").value.trim(), gan: $("#lu-tao-gan").value };
    try {
      const r = await goi("/api/luat/the", than);
      if (!r.ok) { ttTao.textContent = "Không tạo được: " + await docLoi(r); return; }
      const x = await r.json();
      ttTao.textContent = x.gan_loi ? "Đã tạo thẻ, chưa gắn được: " + x.gan_loi : "Đã tạo thẻ.";
      fTao.hidden = true; $("#lu-tao-ten").value = "";
      await lamMoi(); const [q] = d ? tim(x.duong) : [null]; q && chon(q.ma, x.duong);
    } catch (e) { ttTao.textContent = chuLoi(e); }
  };
  $("#lu-tao-agent").onclick = () => {
    const ten = $("#lu-tao-ten").value.trim(), o = $("#ca-o"), nut = $("#sb-chat");
    if (!ten) { ttTao.textContent = "Nhập tên thẻ trước."; return; }
    if (!o || !nut || nut.hidden) { ttTao.textContent = "Chưa có ô chat agent."; return; }
    const con = $("#lu-tao-con").value.trim(), gan = $("#lu-tao-gan").selectedOptions[0];
    o.value = "Soạn giúp thẻ \"" + ten + "\" bằng công cụ the_tao (duong" + (con ? ", thư mục con " + con : "") + ", đủ 4 mục: Nhóm nào, Vai, Chạy quy trình, Ngoại lệ riêng)" +
      ($("#lu-tao-gan").value ? ", gắn cho " + gan.textContent : "") + ". Hỏi tôi những gì còn thiếu trước khi viết.";
    o.dispatchEvent(new Event("input", { bubbles: true }));
    if (nut.getAttribute("aria-expanded") !== "true") nut.click();
    fTao.hidden = true; o.focus();
  };
  $("#lu-chon").onclick = () => $("#lu-tep").click();
  $("#lu-tep").onchange = async (ev) => {
    const f = ev.target.files[0]; ev.target.value = "";
    if (!f) return;
    $("#lu-kq").textContent = "Đang kiểm " + f.name + "…";
    try {
      const r = await fetch("/api/luat/nhap", { method: "POST", headers: { "Content-Type": "application/zip" }, body: f });
      const x = await r.json().catch(() => ({}));
      const boQua = x.so_bo_qua ? " " + x.so_bo_qua + " tệp ẩn hoặc rác bị bỏ: " + x.bo_qua.join(", ") + "." : "";
      $("#lu-kq").textContent = r.ok ? "Đã áp dụng bộ luật mới lúc " + gioNgan() + "." + boQua
        : ["Chưa áp dụng, bộ cũ giữ nguyên."].concat(x.chi_tiet || [x.loi || "mã " + r.status]).join("\n");
    } catch (e) { $("#lu-kq").textContent = "Không gửi được tệp."; }
    lamMoi();
  };
  haiBuoc($("#lu-hoan"), "Bấm lần nữa: lùi cả bộ luật về trước lần Nhập zip", async () => {
    try { const r = await goi("/api/luat/hoan-tac", {}); $("#lu-kq").textContent = r.ok ? "Đã về bộ luật trước." : "Không hoàn tác được: " + await docLoi(r); }
    catch (e) { thongBao(chuLoi(e)); }
    lamMoi();
  });
  // Chrome của bot không nhận tải xuống: máy tự lưu tệp rồi mở thư mục chứa nó.
  $("#lu-xuat").onclick = async () => {
    try {
      const r = await goi("/api/luat/xuat-tep", {});
      $("#lu-kq").textContent = r.ok ? "Đã lưu " + (await r.json()).tep : "Không xuất được: " + await docLoi(r);
    } catch (e) { thongBao(chuLoi(e)); }
  };
  $("#lu-mo").onclick = async () => {
    try { const r = await goi("/api/luat/mo-thu-muc", {}); if (!r.ok) thongBao("Không mở được: " + await docLoi(r)); }
    catch (e) { thongBao(chuLoi(e)); }
  };
  return lamMoi;
}

// ---------------------------------------------------------------- phân hệ: Nhật ký
// Mức: xanh = trả lời, xám = im/không cần làm gì, vàng = cần xem, đỏ = lỗi.
function mucLo(l) {
  if (l.ket_qua === "loi") return "m-bad";
  if (l.can_xem) return "m-warn";
  if (l.ket_qua === "tra_loi") return "m-ok";
  return "m-thuong";
}
let canXemHomNay = 0;
function mountNhatKy(sec) {
  const tt = $("[data-tt]", sec), hop = $("#l2-ds"), moRong = new Set();
  let daTai = false;
  async function lamMoi() {
    if (!daTai) ttMan(tt, "tai", "Đang tải nhật ký…");
    const loc = $("#l2-loc").value, ngay = $("#l2-ngay").value;
    try {
      const r = await goi("/api/nhat-ky?loc=" + loc + "&ngay=" + ngay);
      if (!r.ok) throw new Error(await docLoi(r));
      const d = await r.json(), h = d.hom_nay; daTai = true;
      $("#l1-xl").textContent = h.da_xu_ly; $("#l1-tl").textContent = h.tra_loi; $("#l1-im").textContent = h.im; $("#l1-cx").textContent = h.can_xem;
      canXemHomNay = h.can_xem; veDem();
      const suKien = d.su_kien_luat || [];
      if (!d.lo.length && !suKien.length) {
        ttMan(tt, "rong", loc === "can_xem" ? "Không có lô nào cần xem trong " + ngay + " ngày qua." : "Chưa có lô nào trong " + ngay + " ngày qua.");
        hop.replaceChildren(); return;
      }
      ttMan(tt, "");
      const dong = d.lo.map((l) => [l.bat_dau || Infinity, veDong(l)]).concat(suKien.map((s) => [s.luc, veSuKien(s)]));
      hop.replaceChildren(...dong.sort((a, b) => b[0] - a[0]).map((x) => x[1]));
    } catch (e) { ttMan(tt, "loi", "Không tải được nhật ký: " + moTaLoi(e)); }
  }
  function veSuKien(s) {
    const loi = s.loai === "luat_loi", dong = mo("div", { className: "dong " + (loi ? "m-warn" : "m-thuong") });
    const dau = mo("div", { className: "dau" });
    dau.append(mo("span", { className: "gio", textContent: gioDai(s.luc) }), mo("b", { textContent: s.ten_nhom || "—" }),
      mo("span", { className: "kq", textContent: loi ? "Bộ luật có lỗi, bot " + (s.dung_ban_cu ? "giữ bản đọc cũ" : "dùng ô Vai") : s.loai === "the_chat" ? "Thẻ " + s.tep + " vừa được " + s.viec + " qua chat lúc " + gioNgan(s.luc) : s.loai === "luat_doi" ? "Luật đổi, bot giữ trí nhớ và đọc lại luật" : "Bắt đầu phiên mới: " + (s.ly_do || "luật đổi") }));
    dong.append(dau);
    if (loi) dong.append(mo("pre", { className: "lu-chu", textContent: s.loi.join("\n") }));
    return dong;
  }
  function veDong(l) {
    const dong = mo("div", { className: "dong " + mucLo(l) + (l.da_xem ? " da-xem" : "") });
    const dau = mo("div", { className: "dau" }), phai = mo("span", { className: "phai" });
    const tc = l.tu_choi.length ? " · bị từ chối " + l.tu_choi.length + " lệnh" : "";
    dau.append(mo("span", { className: "gio", textContent: gioDai(l.bat_dau) }), mo("b", { textContent: l.ten_nhom || "—" }),
      mo("span", { className: "kq", textContent: (KQ[l.ket_qua] || l.ket_qua || "Đang chạy…") + tc }),
      mo("span", { className: "hint", textContent: l.model || "" }), phai);
    if (l.thu) dau.insertBefore(mo("span", { className: "nhan-thu", textContent: "thử", title: "Lô từ tin thử máy (không phải tin thật trên Zalo)" }), dau.children[2]);
    if (l.can_xem && !l.da_xem) {
      const b = mo("button", { className: "btn sm", textContent: "Đã xem", type: "button" });
      b.onclick = async () => {
        try { const x = await goi("/api/nhat-ky/" + l.id + "/da-xem", {}); if (!x.ok) thongBao("Không ghi được: " + await docLoi(x)); }
        catch (e) { thongBao(chuLoi(e)); }
        lamMoi();
      };
      phai.append(b);
    } else if (l.can_xem) phai.append(mo("span", { className: "hint", textContent: "Đã xem" }));
    const ct = mo("details"); ct.open = moRong.has(l.id);
    ct.ontoggle = () => { if (ct.open) moRong.add(l.id); else moRong.delete(l.id); };
    const dl = mo("dl"), them = (k, v) => { dl.append(mo("dt", { textContent: k }), mo("dd", { textContent: v })); };
    them("Mã lô", "#" + l.id);
    if (l.luat) them("Mã kiểm luật", l.luat);
    them("Thời gian chạy", l.giay != null ? Math.round(l.giay) + " giây" : "—");
    them("Quyền lúc chạy", l.quyen.length ? l.quyen.map((q) => QTEN[q] || q).join(", ") : "Không có");
    const bo = Object.entries(l.bo_quyen || {});
    if (bo.length) them("Quyền bị bỏ", bo.map(([q, ly]) => (QTEN[q] || q) + (ly ? ": " + ly : "")).join("; "));
    if (l.tu_choi.length) them("Lệnh bị từ chối", l.tu_choi.map((x) => typeof x === "string" ? x : JSON.stringify(x)).join("\n"));
    ct.append(mo("summary", { textContent: "Chi tiết" }), dl);
    dong.append(dau, ct);
    return dong;
  }
  $("#l2-loc").onchange = lamMoi; $("#l2-ngay").onchange = lamMoi;
  return lamMoi;
}
// Số "cần xem" hôm nay trên thanh bên, kể cả khi không mở Nhật ký.
async function demCanXem() {
  try { const r = await goi("/api/nhat-ky?loc=can_xem&ngay=1"); if (r.ok) { canXemHomNay = (await r.json()).hom_nay.can_xem; veDem(); } } catch (e) { /* bỏ qua */ }
}
function veDem() {
  const a = $("#menu a[data-tab=nhatky]"); if (!a) return;
  let d = $(".dem", a);
  if (!d) { d = mo("span", { className: "dem" }); a.append(d); }
  d.textContent = canXemHomNay; d.hidden = !canXemHomNay; d.title = canXemHomNay + " lô cần xem hôm nay";
}

// ---------------------------------------------------------------- phân hệ: Cài lần đầu
function mountCaiDat(sec) {
  const tt = $("[data-tt]", sec), fBat = $("#f-bat");
  let uvId = "", hetMa = null;
  $("#c1-mo").onclick = () => moCuaSo();
  $("#c2-tao").onclick = async () => {
    try {
      const r = await goi("/api/admin/ma", {});
      if (!r.ok) return thongBao("Không tạo được mã: " + await docLoi(r));
      $("#c2-ma").textContent = (await r.json()).ma;
      clearTimeout(hetMa); hetMa = setTimeout(() => { $("#c2-ma").textContent = "------"; }, 600000);
      lamMoiAdmin();
    } catch (e) { thongBao(chuLoi(e)); }
  };
  $("#c2-xn").onclick = async () => {
    if (!$("#c2-ten").value.trim()) { $("#c2-tt").className = "tt-luu bad"; $("#c2-tt").textContent = "Chưa gõ lại tên"; return; }
    if (await chayLuu($("#c2-xn"), $("#c2-tt"), () => goi("/api/admin/xac-nhan", { id_ung_vien: uvId, ten_admin: $("#c2-ten").value.trim() }), "Đã đặt admin")) {
      $("#c2-ma").textContent = "------"; $("#c2-ten").value = ""; lamMoiState();
    }
    lamMoiAdmin();
  };
  $("#c2-tc").onclick = async () => {
    try { await goi("/api/admin/tu-choi", { id_ung_vien: uvId }); thongBao("Đã từ chối"); } catch (e) { thongBao(chuLoi(e)); }
    lamMoiAdmin();
  };
  fBat.onsubmit = async (ev) => {
    ev.preventDefault();
    const th = $("#c3-nhom").value, o = $(".tt-luu", fBat);
    if (!th) { o.className = "tt-luu bad"; o.textContent = "Chưa chọn nhóm"; return; }
    const than = { nghe: true, phien: "bat", quyen: $("#c3-q").value.split(","), vai: $("#c3-vai").value };
    if (await chayLuu($("button", fBat), o, () => goi("/api/nhom/" + encodeURIComponent(th), than), "Đã bật bot cho nhóm này")) {
      $("#c3-vai").value = ""; lamMoiNhom();
    }
  };

  async function lamMoiAdmin() {
    try {
      const r = await goi("/api/admin"); if (!r.ok) return;
      const a = await r.json(), u = a.ung_vien;
      uvId = u ? u.id : "";
      $("#c2-uv").textContent = u ? "Người nhắn mã: " + u.ten + " (" + u.uid_che + ")" : a.co_ma ? "Đang chờ người nhắn mã…"
        : a.admin ? "Admin hiện tại: " + (a.admin.ten || "chưa có tên") + " (" + a.admin.uid_che + ")" : "Chưa có ai nhắn mã.";
      $("#c2-xn").hidden = $("#c2-tc").hidden = !u && !a.co_ma; // đang chờ mã: hiện nhưng khoá; không thì ẩn
      $("#c2-xn").disabled = $("#c2-tc").disabled = !u;
    } catch (e) { /* trạng thái chung đã báo */ }
  }
  async function lamMoiNhom() {
    try {
      const r = await goi("/api/nhom?loc=tat_ca"); if (!r.ok) return;
      const ds = (await r.json()).nhom, chua = ds.filter((g) => !g.nghe), sel = $("#c3-nhom");
      $("#f-bat").classList.toggle("xong", ds.some((g) => g.nghe));
      if (document.activeElement === sel) return;
      const cu = sel.value;
      sel.replaceChildren(...(chua.length ? chua.map((g) => mo("option", { value: g.thread, textContent: g.ten || g.thread }))
        : [mo("option", { value: "", textContent: ds.length ? "Bot đã nghe mọi nhóm nó thấy" : "Chưa thấy nhóm nào, nối Zalo trước" })]));
      if (chua.some((g) => g.thread === cu)) sel.value = cu;
    } catch (e) { /* trạng thái chung đã báo */ }
  }

  return function lamMoi() {
    if (!S) { ttMan(tt, SLoi ? "loi" : "tai", SLoi ? "Không tải được tình trạng: " + SLoi : "Đang tải…"); return; }
    ttMan(tt, "");
    const [phien, lop, chu] = tinhTrangZalo(S);
    $("#c1-tt").className = "pill " + lop; $("#c1-tt").textContent = chu;
    const truoc = $("#b1").classList.contains("xong");
    $("#b1").classList.toggle("xong", phien === "song");
    if (!truoc && phien === "song" && !S.admin) { $("#b2").scrollIntoView({ block: "start" }); $("#c2-tao").focus(); } // quét xong: sang bước 2
    $("#b2").classList.toggle("xong", !!S.admin);
    lamMoiAdmin(); lamMoiNhom();
  };
}

// ---------------------------------------------------------------- sổ đăng ký phân hệ + điều hướng
// Biểu tượng nét (SVG 24x24, tô theo màu chữ).
const ICON = {
  ketnoi: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
  nhom: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/><path d="M16 4.6a3.5 3.5 0 0 1 0 6.8M18 14.3a6.5 6.5 0 0 1 3.5 5.7"/>',
  hen: '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2.5M5 3 2 6M19 3l3 3"/>',
  nhatky: '<path d="M8 6h13M8 12h13M8 18h13"/><circle cx="3.5" cy="6" r="1"/><circle cx="3.5" cy="12" r="1"/><circle cx="3.5" cy="18" r="1"/>',
  caidat: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-2.9 1.2V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-2.9-1.2l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1A1.7 1.7 0 0 0 3 15H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.2-2.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1A1.7 1.7 0 0 0 10 4.1V4a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 2.9 1.2l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0 1.2 2.9h.1a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
  luat: '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20V3H6.5A2.5 2.5 0 0 0 4 5.5z"/><path d="M4 19.5A2.5 2.5 0 0 0 6.5 22H20v-5"/>',
};
// phu: true = mở trong màn phụ "Cài đặt" (nút bánh răng), không có icon riêng ở thanh bên.
// tom(): các dòng của thẻ thông tin khi rê chuột vào icon.
const PHAN_HE = [
  { id: "nhom", label: "Nhóm", mount: mountNhom, tom: () => {
    const d = TOM.nhom; if (!d) return ["Vai và quyền của bot ở từng nhóm"];
    const xl = d.filter((g) => g.trang_thai === "dang_xu_ly").length;
    return [d.filter((g) => g.nghe).length + " nơi đang nghe / " + d.length, xl ? xl + " nơi đang xử lý" : ""];
  } },
  { id: "hen", label: "Nhắc hẹn", mount: mountHen, tom: () => [TOM.hen == null ? "Hẹn admin đã đặt qua tin nhắn" : TOM.hen + " hẹn đang chờ"] },
  { id: "nhatky", label: "Nhật ký", mount: mountNhatKy, tom: () => [canXemHomNay ? canXemHomNay + " lô cần xem hôm nay" : "Không có lô cần xem hôm nay"] },
  { id: "luat", label: "Luật", mount: mountLuat, tom: () => [!TOM.luat || !TOM.luat.dang_dung ? "Chưa có bộ luật" : TOM.luat.loi.length ? TOM.luat.loi.length + " lỗi luật" : "Bộ luật không có lỗi"] },
  { id: "ketnoi", label: "Kết nối", phu: true, mount: mountKetNoi },
  { id: "caidat", label: "Cài lần đầu", phu: true, mount: mountCaiDat },
];
const lamMoiCua = {};
const svg = (id) => '<svg viewBox="0 0 24 24" aria-hidden="true">' + (ICON[id] || "") + "</svg>";
function dangKyPhanHe() {
  PHAN_HE.forEach((p) => {
    const a = mo("a", { href: "#" + p.id }); a.dataset.tab = p.id;
    a.insertAdjacentHTML("beforeend", svg(p.id));
    if (p.phu) { a.append(mo("span", { textContent: p.label })); $("#mp-ds").append(a); }
    else {
      a.className = "sb-o"; a.dataset.the = p.id; a.setAttribute("aria-label", p.label);
      $("#menu").append(a);
    }
    let s = document.getElementById(p.id);
    if (!s) { s = mo("section", { id: p.id, hidden: true }); $("#thongbao").before(s); }
    lamMoiCua[p.id] = p.mount(s) || null;
  });
  $("#ic-cai").innerHTML = ICON.caidat;
  $$("#sidebar [data-the]").forEach(ganThe);
}
// Tab theo #hash, mặc định Nhóm. Phân hệ phụ nổi trong màn phụ, màn chính giữ tab trước đó.
let tabChinh = "nhom";
const idHash = () => location.hash.slice(1).split("/")[0]; // #luat/<danh-muc>/<mục>: phần đầu là tab
const tabHien = () => PHAN_HE.some((p) => p.id === idHash()) ? idHash() : tabChinh;
function hienTab() {
  const id = tabHien(), phu = PHAN_HE.find((p) => p.id === id).phu;
  if (!phu) tabChinh = id;
  PHAN_HE.forEach((p) => { document.getElementById(p.id).hidden = p.phu ? p.id !== id : p.id !== tabChinh; });
  $("#man-phu").hidden = !phu;
  $$("#menu a").forEach((a) => a.classList.toggle("on", a.dataset.tab === tabChinh));
  $$("#mp-ds a").forEach((a) => a.classList.toggle("on", a.dataset.tab === id));
  $("#sb-cai").classList.toggle("on", !!phu);
  const f = lamMoiCua[id]; if (f) f();
  if (phu && lamMoiCua[tabChinh]) lamMoiCua[tabChinh]();
}
function dongPhu() { location.hash = tabChinh; }
$("#mp-dong").onclick = dongPhu;
$("#man-phu").addEventListener("click", (e) => { if (e.target.id === "man-phu") dongPhu(); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("#man-phu").hidden) dongPhu(); });

// Chọn giao diện (Windows phẳng / macOS kính); trống = theo máy. Lưu trong trình duyệt này.
(() => {
  const o = $("#gd-chon"); let g = "";
  try { g = localStorage.getItem("giao_dien") || ""; } catch (e) { /* trình duyệt chặn lưu: dùng theo máy */ }
  o.value = g;
  o.onchange = () => {
    try { if (o.value) localStorage.setItem("giao_dien", o.value); else localStorage.removeItem("giao_dien"); } catch (e) { /* bỏ qua */ }
    const mac = /Mac/i.test(navigator.platform || navigator.userAgent);
    document.documentElement.classList.toggle("kinh", o.value === "mac" || (o.value !== "win" && mac));
  };
})();

// ---------------------------------------------------------------- Ô chat với agent (panel phải)
// Admin nhắn bằng lời, agent đổi cấu hình rồi báo từng thay đổi; mỗi thay đổi có Hoàn tác. Lịch sử gồm cả thay đổi làm tay.
const NGUON = { chat: "Chat web", zalo: "Zalo", tay: "Làm tay" };
// Câu gợi ý lấy tên nhóm thật của bot; chưa có nhóm thì hỏi chung.
function goiY() {
  const ds = TOM.nhom || [], nghe = ds.find((g) => g.nghe), chua = ds.find((g) => !g.nghe);
  const c = [];
  if (nghe) c.push("Tắt phiên nhóm " + nghe.ten, "Đổi vai nhóm " + nghe.ten + ": trả lời thật ngắn");
  if (chua) c.push("Cho bot nghe " + chua.ten);
  return c.length ? c : ["Bot đang nghe những nhóm nào?"];
}
function gioTin(giay) {
  if (!giay) return "";
  const d = new Date(giay * 1000), hom = new Date().toDateString() === d.toDateString();
  const gio = d.toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" });
  return hom ? gio : String(d.getDate()).padStart(2, "0") + "/" + String(d.getMonth() + 1).padStart(2, "0") + " " + gio;
}
const ChatAgent = (() => {
  const the = $("#chat-agent"), dsTin = $("#ca-tin"), o = $("#ca-o"), cho = $("#ca-cho");
  let tab = "tro-chuyen", tin = [], dangLam = false, hoi = null, daTai = false, coApi = null, dau = "";

  function theThayDoi(t) {
    const d = mo("div", { className: "ca-td" + (t.da_hoan_tac ? " da-ht" : "") });
    const dau = mo("div", { className: "ca-td-dau" });
    dau.append(mo("b", { textContent: t.mo_ta }), mo("span", { className: "hint", textContent: [t.noi, gioTin(t.gio)].filter(Boolean).join(" · ") }));
    d.append(dau);
    if (t.truoc != null || t.sau != null) {
      const ss = mo("div", { className: "ca-ss" });
      ss.append(mo("s", { textContent: t.truoc || "(trống)" }), mo("span", { textContent: "→" }), mo("span", { textContent: t.sau || "(trống)" }));
      d.append(ss);
    }
    const chan = mo("div", { className: "ca-td-chan" });
    if (t.nguon) chan.append(mo("span", { className: "pill", textContent: NGUON[t.nguon] || t.nguon }));
    if (t.da_hoan_tac) chan.append(mo("span", { className: "hint", textContent: "Đã hoàn tác" }));
    else if (t.hoan_tac_duoc !== false) {
      const nut = mo("button", { className: "btn sm", type: "button", textContent: "Hoàn tác" });
      haiBuoc(nut, "Bấm lần nữa để hoàn tác", () => hoanTac(t.id));
      chan.append(nut);
    }
    d.append(chan);
    return d;
  }
  function veTin() {
    dsTin.replaceChildren(...tin.map((m) => {
      const dong = mo("div", { className: "ca-dong " + (m.ai === "admin" ? "toi" : "ban") });
      const bong = mo("div", { className: "ca-bong" + (m.loi ? " loi" : "") });
      bong.append(mo("div", { className: "ca-chu", textContent: m.chu }));
      (m.thay_doi || []).forEach((t) => bong.append(theThayDoi(t)));
      dong.append(bong, mo("span", { className: "ca-gio", textContent: gioTin(m.gio) }));
      return dong;
    }));
    const hienGy = !tin.length && daTai;
    if (hienGy && !$("#ca-goi-y").childElementCount) veGoiY();
    $("#ca-goi-y").hidden = !hienGy;
    cho.hidden = !dangLam;
    $("#ca-gui").disabled = dangLam;
    const than = $("#ca-than"); than.scrollTop = than.scrollHeight;
  }
  // Bot chưa có API agent (404): ẩn hẳn nút và panel, không báo gì. Lỗi khác: chưa biết, nhịp sau hỏi lại.
  function co(c) { coApi = c; $("#sb-chat").hidden = !c; if (!c) api.bat(false); }
  async function hoiApi() {
    try { const r = await goi("/api/agent"); if (r.ok || r.status === 404) co(r.ok); } catch (e) { /* mất bot, hết phiên: băng báo chung lo */ }
  }
  async function taiTin() {
    if (!daTai) ttMan($("#ca-man"), "tai", "Đang tải…");
    try {
      const r = await goi("/api/agent");
      if (r.status === 404) { co(false); return; }
      if (!r.ok) throw new Error(await docLoi(r));
      const j = await r.json(), moi = JSON.stringify(j.tin), coMoi = moi !== dau && !$("[data-cho]", dsTin);
      const xong = dangLam && !j.dang_lam;
      if (coMoi) dau = moi;
      if (coMoi || !$("[data-cho]", dsTin)) tin = j.tin;
      dangLam = !!j.dang_lam; daTai = true; ttMan($("#ca-man"), "");
      if (coMoi || xong || !dsTin.childElementCount) veTin(); else cho.hidden = !dangLam;
      $("#ca-tt").textContent = dangLam ? "Đang làm…" : "Nhắn để đổi cấu hình";
      if (xong) lamMoiSauDoi();
      clearTimeout(hoi); if (dangLam) hoi = setTimeout(taiTin, 1200);
    } catch (e) { ttMan($("#ca-man"), "loi", "Không tải được cuộc trò chuyện: " + moTaLoi(e)); }
  }
  async function taiLichSu() {
    const man = $("#ca-ls-man");
    if (!$("#ca-ls-ds").childElementCount) ttMan(man, "tai", "Đang tải…");
    try {
      const r = await goi("/api/agent/lich-su");
      if (r.status === 404) { co(false); return; }
      if (!r.ok) throw new Error(await docLoi(r));
      const ds = (await r.json()).thay_doi;
      if ($("[data-cho]", $("#ca-ls-ds"))) return; // đang chờ bấm lần 2 Hoàn tác: không vẽ lại
      ttMan(man, ds.length ? "" : "rong", "Chưa có thay đổi nào.");
      $("#ca-ls-ds").replaceChildren(...ds.map(theThayDoi));
    } catch (e) { ttMan(man, "loi", "Không tải được lịch sử: " + moTaLoi(e)); }
  }
  // Sau khi agent đổi hoặc hoàn tác: làm mới tình trạng + màn đang mở để thấy ngay.
  function lamMoiSauDoi() { lamMoiState(); TOM.nhom = null; const f = lamMoiCua[tabChinh]; if (f) f(); }
  async function gui(chu) {
    chu = chu.trim(); if (!chu || dangLam) return;
    tin = [...tin, { id: "tam", ai: "admin", chu, gio: Date.now() / 1000 }]; dangLam = true; veTin();
    o.value = ""; coGian();
    try {
      const r = await goi("/api/agent/gui", { chu });
      if (!r.ok) throw new Error(await docLoi(r));
    } catch (e) { dangLam = false; tin = [...tin, { id: "loi", ai: "agent", chu: "Không gửi được: " + chuLoi(e), loi: true, gio: Date.now() / 1000 }]; veTin(); return; }
    taiTin();
  }
  async function hoanTac(id) {
    try {
      const r = await goi("/api/agent/hoan-tac/" + encodeURIComponent(id), {});
      thongBao(r.ok ? "Đã hoàn tác" : "Không hoàn tác được: " + await docLoi(r));
    } catch (e) { thongBao(chuLoi(e)); }
    lamMoiSauDoi(); taiTin(); if (tab === "lich-su") taiLichSu();
  }
  function coGian() { o.style.height = "auto"; o.style.height = Math.min(o.scrollHeight, 140) + "px"; }
  function doiTab(t) {
    tab = t;
    $$("[data-ca-tab]").forEach((x) => x.classList.toggle("on", x.dataset.caTab === t));
    $("#ca-than").hidden = t !== "tro-chuyen"; $("#ca-ls").hidden = t !== "lich-su"; $("#ca-go").hidden = t !== "tro-chuyen"; $(".ca-luu-y").hidden = t !== "tro-chuyen";
    if (t === "lich-su") taiLichSu(); else taiTin();
  }

  function veGoiY() {
    $("#ca-goi-y").replaceChildren(...goiY().map((g) => { const c = mo("button", { className: "chip", type: "button", textContent: g }); c.onclick = () => gui(g); return c; }));
  }
  $("#ca-go").onsubmit = (e) => { e.preventDefault(); gui(o.value); };
  o.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); gui(o.value); } });
  o.addEventListener("input", coGian);
  $$("[data-ca-tab]").forEach((b) => { b.onclick = () => doiTab(b.dataset.caTab); });

  const api = {
    get mo() { return !the.hidden; },
    bat(on = the.hidden) {
      the.hidden = !on; document.body.classList.toggle("co-chat", on);
      $("#sb-chat").classList.toggle("on", on); $("#sb-chat").setAttribute("aria-expanded", String(on));
      if (on) { doiTab(tab); setTimeout(() => o.focus(), 50); }
    },
    lamMoi() { if (coApi === null) hoiApi(); else if (!the.hidden && !dangLam) (tab === "lich-su" ? taiLichSu : taiTin)(); },
  };
  // kéo mép trái khung chat để đổi độ rộng (nhớ lại lần sau)
  const keo = $("#ca-keo"), giuoi = (w) => { w = Math.max(300, Math.min(w, Math.min(900, innerWidth - 420))); document.documentElement.style.setProperty("--chat", w + "px"); return w; };
  try { const w = parseInt(localStorage.getItem("zb-chat-rong"), 10); if (w) giuoi(w); } catch (e) { /* bỏ qua */ }
  const luuRong = (w) => { try { localStorage.setItem("zb-chat-rong", String(w)); } catch (e) { /* bỏ qua */ } };
  keo.onpointerdown = (ev) => {
    ev.preventDefault(); keo.setPointerCapture(ev.pointerId); document.body.classList.add("dang-keo");
    const di = (e) => giuoi(innerWidth - e.clientX - (document.documentElement.classList.contains("kinh") ? 12 : 0));
    const xong = () => { keo.removeEventListener("pointermove", di); keo.removeEventListener("pointerup", xong); document.body.classList.remove("dang-keo"); luuRong(the.getBoundingClientRect().width); };
    keo.addEventListener("pointermove", di); keo.addEventListener("pointerup", xong);
  };
  keo.onkeydown = (ev) => { const d = ev.key === "ArrowLeft" ? 24 : ev.key === "ArrowRight" ? -24 : 0; if (d) { ev.preventDefault(); luuRong(giuoi(the.getBoundingClientRect().width + d)); } };
  $("#sb-chat").onclick = () => api.bat();
  $("#ca-dong").onclick = () => api.bat(false);
  return api;
})();

let dangLam = false;
async function tuLam() {
  if (dangLam) return; dangLam = true;
  try {
    await lamMoiState();
    const f = lamMoiCua[tabHien()]; if (f) await f();
    ChatAgent.lamMoi();
    if (tabHien() !== "nhatky") await demCanXem();
    if (tabHien() !== "nhom" && !TOM.nhom) {
      try { const r = await goi("/api/nhom?q=&loc=tat_ca"); if (r.ok) TOM.nhom = (await r.json()).nhom; } catch (e) { /* bỏ qua */ }
    }
  } finally { dangLam = false; }
}

window.addEventListener("hashchange", hienTab);
dangKyPhanHe();
hienTab();
tuLam();
setInterval(tuLam, 5000);


// ===== Báo bản mới (chấm đỏ) + hộp cập nhật =====
const CapNhat = (() => {
  let thongTin = null;      // kết quả /api/ban-moi gần nhất
  let nhip30 = null;      // setInterval: kiểm bản mới 30 phút một lần
  let henTienDo = null;   // setTimeout: theo dõi tiến độ cập nhật

  function veCham() {
    const d = $("#sb-ban-moi");
    if (!d) return;
    d.hidden = !(thongTin && thongTin.co_moi);
  }

  async function kiemBanMoi() {
    try {
      const r = await goi("/api/ban-moi");
      if (!r.ok) return;
      thongTin = await r.json();
    } catch (e) { return; }
    veCham();
  }

  function moHop() {
    const hop = $("#hop-cap-nhat");
    hop.hidden = false;
    $("#hcn-xac-nhan").hidden = true;
    $("#hcn-trang-thai").textContent = "";
    veHop();
    // "Quay về bản trước" chỉ hiện khi API báo còn bản cũ (API do 26074 viết; chưa có thì coi như không).
    fetch("/api/cap-nhat").then((r) => (r.ok ? r.json() : null)).then((k) => {
      const nut = $("#hcn-quay-ve");
      if (!nut) return;
      nut.hidden = !(k && k.truoc);
      nut.textContent = k && k.truoc ? "Quay về bản trước (" + k.truoc + ")" : "Quay về bản trước";
    }).catch(() => {});
  }
  function dongHop() { $("#hop-cap-nhat").hidden = true; }

  function veHop() {
    const t = thongTin || {};
    const hien = t.ban_hien || (S && S.phien_ban) || "";
    $("#hcn-ban").textContent = t.co_moi && t.ban ? `Bản hiện tại ${hien} → bản mới ${t.ban}` : `Bản hiện tại ${hien} (đang là mới nhất)`;
    $("#hcn-ghi-chu").textContent = t.ghi_chu || "";   // textContent: ghi chú là chữ, không phải HTML
    $("#hcn-cap-nhat").hidden = !t.cap_nhat_duoc;
    $("#hcn-thieu-tep").hidden = !(t.co_moi && !t.cap_nhat_duoc);
  }

  async function hoiXacNhan(chu, viec) {
    $("#hcn-xac-nhan-chu").textContent = chu;
    $("#hcn-xac-nhan").hidden = false;
    $("#hcn-dong-y").onclick = async () => { $("#hcn-xac-nhan").hidden = true; await viec(); };
    $("#hcn-huy").onclick = () => { $("#hcn-xac-nhan").hidden = true; };
  }

  // Gọi POST rồi theo dõi tiến độ bằng GET /api/cap-nhat.
  async function chay(duong) {
    const tt = $("#hcn-trang-thai");
    tt.textContent = "Đang gửi yêu cầu…";
    try {
      const r = await fetch(duong, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
      if (!r.ok) { tt.textContent = "Không gửi được: " + await docLoi(r); return; }
    } catch (e) { tt.textContent = chuLoi(e); return; }
    theoDoi(Date.now());
  }

  // 2 giây một lần; bot tắt thì 3 giây một lần, tối đa 3 phút.
  function theoDoi(batDau) {
    const tt = $("#hcn-trang-thai");
    clearTimeout(henTienDo);
    henTienDo = setTimeout(async () => {
      if (Date.now() - batDau > 180000) { tt.textContent = "Quá 3 phút chưa xong. Mở lại trang để xem tình trạng."; return; }
      let k;
      try {
        const r = await fetch("/api/cap-nhat");
        if (!r.ok) throw new Error("mang");
        k = await r.json();
      } catch (e) {                       // bot đã tắt để khởi động lại
        tt.textContent = "Đang khởi động lại…";
        henTienDo = setTimeout(() => theoDoi(batDau), 3000);
        return;
      }
      if (k.buoc) tt.textContent = k.buoc;
      if (k.loi) { tt.textContent = k.buoc ? k.buoc + " · " + k.loi : k.loi; return; }
      if (k.dang_chay === false) { location.reload(); return; }
      henTienDo = setTimeout(() => theoDoi(batDau), 2000);
    }, 2000);
  }

  function batDau() {
    kiemBanMoi();
    if (nhip30 === null) nhip30 = setInterval(kiemBanMoi, 1800000); // 30 phút
    const bam = (e) => { if (e.target.closest("#sb-ban, #sb-ban-moi")) { moHop(); kiemBanMoi().then(veHop); } };
    document.addEventListener("click", bam);
    $("#hcn-dong").onclick = dongHop;
    $("#hcn-cap-nhat").onclick = () => hoiXacNhan("Cập nhật lên bản mới? Bot sẽ tải, cài rồi tự khởi động lại.",
      () => chay("/api/cap-nhat"));
    $("#hcn-quay-ve").onclick = () => hoiXacNhan("Quay về bản trước? Chỉ an toàn khi bản mới không đổi cơ sở dữ liệu.",
      () => chay("/api/quay-ve"));
  }

  return { batDau, kiemBanMoi, moHop, dongHop };
})();
CapNhat.batDau();


// ===== Tắt bot: hộp trong trang, hai bước (dùng chung nút ở thanh bên và ở Cài đặt) =====
const TatBot = (() => {
  let henTheoDoi = null;

  function hien() {
    const nut = $("#htb-tat");
    clearTimeout(nut.h); delete nut.dataset.cho; nut.textContent = "Tắt bot"; nut.classList.remove("xac-nhan");  // mỗi lần mở hộp bắt đầu lại từ bước 1
    $("#htb-loi").hidden = true; $("#hop-tat-bot").hidden = false;
  }
  function dong() { $("#hop-tat-bot").hidden = true; }

  // Sau khi hiện khung: 3 giây hỏi /api/state một lần, tối đa 30 giây; khung vẫn giữ.
  function theoDoi(batDau) {
    clearTimeout(henTheoDoi);
    henTheoDoi = setTimeout(async () => {
      if (Date.now() - batDau > 30000) return;
      try { await fetch("/api/state"); } catch (e) { /* bot đã tắt: đúng như mong */ }
      theoDoi(batDau);
    }, 3000);
  }

  async function tat() {
    const loi = $("#htb-loi");
    try {
      const r = await goi("/api/tat-bot", {});
      if (!r.ok) { loi.textContent = "Không tắt được: " + await docLoi(r); loi.hidden = false; return; }
    } catch (e) { loi.textContent = chuLoi(e); loi.hidden = false; return; }
    dong();
    $("#khung-da-tat").hidden = false;
    theoDoi(Date.now());
  }

  function batDau() {
    $("#sb-nut-tat").onclick = hien;
    $("#cd-tat-bot").onclick = hien;
    $("#htb-huy").onclick = dong;
    haiBuoc($("#htb-tat"), "Bấm lần nữa để tắt", tat);
  }
  return { batDau, hien, dong };
})();
TatBot.batDau();
