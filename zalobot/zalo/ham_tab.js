// Chạy TRONG tab chat.zalo.me đã đăng nhập; là biểu thức trả về hàm async (op, a).
// Thông tin đăng nhập lấy MỘT lần mỗi lần trang tải, nằm trong biến đóng này (chỉ RAM):
// không gắn vào window, không trả về Python, không log. Lấy lại chỉ khi lệnh lỗi, tối đa 1 lần/phút.
// Mọi tin nhắn/lệnh cụ thể do Python dựng; ở đây chỉ mã hoá, gọi host đã qua kiểm, giải mã phản hồi.
(() => {
  const enc = new TextEncoder(), dec = new TextDecoder(), iv = new Uint8Array(16);
  const HOST = /^https:\/\/([a-z0-9-]+\.)*zalo\.me$/, DUONG = /^\/api\/[A-Za-z0-9\/_-]{1,80}$/;
  const u8 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
  const b64 = (u) => { let s = ""; for (let i = 0; i < u.length; i++) s += String.fromCharCode(u[i]); return btoa(s); };
  const md5 = (s) => {
    const K = Array.from({ length: 64 }, (_, i) => Math.floor(Math.abs(Math.sin(i + 1)) * 4294967296) | 0);
    const R = [7, 12, 17, 22, 5, 9, 14, 20, 4, 11, 16, 23, 6, 10, 15, 21], b = [...enc.encode(s)], bits = b.length * 8;
    b.push(0x80);
    while (b.length % 64 !== 56) b.push(0);
    for (let i = 0; i < 8; i++) b.push(i < 4 ? (bits >>> (8 * i)) & 255 : 0);
    let h = [0x67452301, 0xefcdab89 | 0, 0x98badcfe | 0, 0x10325476];
    for (let o = 0; o < b.length; o += 64) {
      const w = (j) => b[o + 4 * j] | (b[o + 4 * j + 1] << 8) | (b[o + 4 * j + 2] << 16) | (b[o + 4 * j + 3] << 24);
      const M = Array.from({ length: 16 }, (_, j) => w(j));
      let [A, B, C, D] = h;
      for (let i = 0; i < 64; i++) {
        let F, g;
        if (i < 16) { F = (B & C) | (~B & D); g = i; } else if (i < 32) { F = (D & B) | (~D & C); g = (5 * i + 1) % 16; }
        else if (i < 48) { F = B ^ C ^ D; g = (3 * i + 5) % 16; } else { F = C ^ (B | ~D); g = (7 * i) % 16; }
        F = (F + A + K[i] + M[g]) | 0; A = D; D = C; C = B;
        const r = R[(i >> 4) * 4 + (i % 4)]; B = (B + ((F << r) | (F >>> (32 - r)))) | 0;
      }
      h = [(h[0] + A) | 0, (h[1] + B) | 0, (h[2] + C) | 0, (h[3] + D) | 0];
    }
    return h.map((v) => [0, 1, 2, 3].map((i) => ((v >>> (8 * i)) & 255).toString(16).padStart(2, "0")).join("")).join("");
  };
  const aes = async (key, mode, data) => {
    const k = await crypto.subtle.importKey("raw", key, "AES-CBC", false, [mode]);
    return new Uint8Array(await crypto.subtle[mode]({ name: "AES-CBC", iv }, k, data));
  };
  const hex = (u) => [...u].map((x) => x.toString(16).padStart(2, "0")).join("").toUpperCase();
  const chan = (e) => [...e].filter((_, i) => i % 2 === 0), le = (e) => [...e].filter((_, i) => i % 2 === 1);
  let dn = null, lanLay = 0, luc = 0, duocLayLai = true; // dn: { key, imei, ver, uid, ten, hosts }

  async function layDangNhap() {
    const U = performance.getEntries().map((e) => e.name).filter((u) => /chat\.zalo\.me\/api\//.test(u));
    const ver = ((U.find((u) => u.includes("zpw_ver")) || "").match(/zpw_ver=(\d+)/) || [])[1] || "688";
    let imei = ((U.find((u) => u.includes("imei=")) || "").match(/imei=([^&]+)/) || [])[1] || "";
    const uu = (localStorage.getItem("z_uuid") || localStorage.getItem("sh_z_uuid") || "").match(/^[0-9a-f-]{36}/i);
    if (!imei && uu) imei = uu[0] + "-" + md5(navigator.userAgent);
    if (!imei) return "chua_co_imei";
    const type = "30", flt = localStorage.getItem("0_first_login_time") || String(Date.now());
    const zcid = hex(await aes(enc.encode("3FC4F0D2AB50057BCE0D90D9187A22B1"), "encrypt", enc.encode(type + "," + imei + "," + flt)));
    const zext = Math.random().toString(16).substr(2, 12), n = md5(zext).toUpperCase();
    const ek = chan(n).slice(0, 8).join("") + chan(zcid).slice(0, 12).join("") + le(zcid).reverse().slice(0, 12).join("");
    const body = JSON.stringify({ computer_name: "Web", imei, language: "vi", ts: Date.now() });
    const mh = b64(await aes(enc.encode(ek), "encrypt", enc.encode(body)));
    const p = { zcid, zcid_ext: zext, enc_ver: "v2", type, client_version: ver, params: mh };
    let sig = "zsecuregetlogininfo";
    for (const k of Object.keys(p).sort()) sig += p[k];
    p.signkey = md5(sig);
    const qs = new URLSearchParams(p);
    qs.set("nretry", "0");
    const r = await (await fetch("https://wpa.chat.zalo.me/api/login/getLoginInfo?" + qs, { credentials: "include" })).json();
    if (typeof r.data !== "string") return "getLoginInfo";
    const info = JSON.parse(dec.decode(await aes(enc.encode(ek), "decrypt", u8(decodeURIComponent(r.data))))).data || {};
    const sm = info.zpw_service_map_v3 || {}, ok = (l) => (l || []).filter((h) => HOST.test(h));
    dn = { key: info.zpw_enk ? u8(info.zpw_enk) : null, imei, ver, uid: String(info.uid || info.send2me_id || ""),
      ten: String(info.display_name || info.zalo_name || info.displayName || info.name || ""),
      hosts: { chat: ok(sm.chat), group: ok(sm.group), reaction: ok(sm.reaction), file: ok(sm.file), profile: ok(sm.profile),
        friend: ok(sm.friend), group_board: ok(sm.group_board), conversation: ok(sm.conversation) } };
    return "";
  }

  async function dam_bao() {
    if (dn && !duocLayLai) return "";
    if (Date.now() - luc < 60000 && luc) return dn ? "" : "cho_1_phut";
    luc = Date.now(); lanLay++; duocLayLai = false;
    return layDangNhap().catch((e) => String((e && e.message) || e).slice(0, 40));
  }

  const giaiMa = async (d) => JSON.parse(dec.decode(await aes(dn.key, "decrypt", u8(decodeURIComponent(d)))));
  async function goi(a) {
    const ds = [].concat(...Object.values(dn.hosts));
    if (!HOST.test(a.host) || !ds.includes(a.host)) return { ok: false, loi: "host" };
    if (!DUONG.test(a.duong)) return { ok: false, loi: "duong" };
    if (!dn.key) return { ok: false, loi: "thieu_khoa" };
    const q = new URLSearchParams({ zpw_ver: dn.ver, zpw_type: "30", nretry: "0", ...(a.query || {}) });
    const tham = a.tham && JSON.parse(JSON.stringify(a.tham, (_, v) => (v === "{imei}" ? dn.imei : v)));
    const params = tham ? b64(await aes(dn.key, "encrypt", enc.encode(JSON.stringify(tham)))) : null;
    let opt = { credentials: "include" };
    if (a.lay) q.set("params", params); // GET: tham số mã hoá nằm trên URL (hồ sơ thành viên)
    else if (a.tep) {
      q.set("params", params);
      const f = new FormData();
      f.append("chunkContent", new Blob([u8(a.tep.b64)], { type: "application/octet-stream" }), a.tep.ten);
      opt = { ...opt, method: "POST", body: f };
    } else if (params) {
      const kieu = { "content-type": "application/x-www-form-urlencoded" };
      opt = { ...opt, method: "POST", headers: kieu, body: new URLSearchParams({ params }) };
    }
    const res = await fetch(a.host + a.duong + "?" + q, opt).catch(() => null);
    if (!res || !res.ok) { duocLayLai = true; return { ok: false, khong_ro: true, loi: res ? "HTTP " + res.status : "mang" }; }
    const j = await res.json().catch(() => null);
    if (!j || j.error_code !== 0) duocLayLai = true;
    const du = j && typeof j.data === "string" ? await giaiMa(j.data).catch(() => null) : null;
    return { ok: true, ma: j ? j.error_code : null, du_lieu: du };
  }

  return async function (op, a) {
    try {
      const loi = await dam_bao();
      const dem = { lan_lay_dang_nhap: lanLay };
      if (op === "dem") return { ok: true, ...dem };
      if (loi || !dn) return { ok: false, loi: loi || "chua_dang_nhap", ...dem };
      if (op === "me") return { ok: true, uid: dn.uid, ten: dn.ten, ...dem };
      if (op === "hosts") return { ok: true, ...dn.hosts, ...dem };
      if (op === "goi") return { ...(await goi(a)), ...dem };
      return { ok: false, loi: "op", ...dem };
    } catch (e) { return { ok: false, loi: String((e && e.message) || e).slice(0, 60) }; }
  };
})()
