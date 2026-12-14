/* Messenger for the Web (fan revival) クライアント
   古いブラウザ(IE / 旧Chrome / 旧Android・iOSのブラウザ)でも動くよう ES5 だけで書いています。 */
(function () {
  var API = "/web/api/";
  var S = { sid: "", me: "", buddies: {}, chats: {}, av: {}, active: "", hideOff: false, sound: true, filter: "", lang: "ja", invisible: false };
  var EMPTY = document.getElementById("empty");   // チャット領域を空にしても参照できるよう保持

  /* ---------- 文言 (ja / en) ---------- */
  var TXT = {
    ja: {
      title: "Nyao! Messenger for the Web", forweb: "ウェブ版 - BETA", help: "ヘルプ", history: "会話履歴",
      tag1: "どのブラウザからでも、どこからでもIM。", tag2: "自宅サーバーの友だちとつながろう",
      cardtext: "メッセンジャーにサインインするには、IDが必要です。", signin: "サインイン", signin_inv: "ログインを隠してサインイン",
      noid: "IDをお持ちでない場合も、登録は簡単で無料です。", signup: "新規登録",
      copyright: "非公式のファンによる復活版です。Yahoo! Inc. とは関係ありません。",
      as_: "%s としてサインインします", welcome: "ようこそ、", welcome_suffix: " さん", signout: "サインアウト",
      find: "友だちを探す", friends: "友だち", add: "追加", view: "表示", viewhist: "履歴を見る", send: "送信",
      empty: "左の友だち一覧から、話したい相手を選んでください。",
      st0: "使用中", st2: "取り込み中", st1: "すぐ戻ります", st9: "席をはずしています", st8: "食事中", st12: "ログインを隠す", offline: "オフライン",
      sys_off: "相手はオフラインです。相手がログインしたときにメッセージが届きます。", sys_prev: "ここまでが以前の会話です",
      sys_fail: "メッセージを送信できませんでした。", expired: "セッションの有効期限が切れました。もう一度サインインしてください。",
      loginfail: "サインインできませんでした(サーバーに接続できません)", nohist: "このブラウザには会話の記録がありません。",
      hideoff: "オフラインの友だちを隠す", close: "閉じる", about_add: "友だちの追加について", add_title: "友だちの追加",
      add_info: "このサーバーでは、ログインしたことのあるユーザーが自動的に友だち一覧に表示されます。",
      signup_title: "新規登録", signup_info: "このサーバーでは、サインインするとIDが自動的に作られます。ブラウザ用のID(既定は nyao_taro)でサインインしてください。",
      help_body: "友だち一覧をクリックするとチャットが始まります。Enterで送信、Shift+Enterで改行です。\necho bot に話しかけると、同じ内容を返します。会話の履歴はこのブラウザにだけ保存されます。"
    },
    en: {
      title: "Nyao! Messenger for the Web", forweb: "For the Web - BETA", help: "Help", history: "History",
      tag1: "IM from any browser. Anywhere.", tag2: "Connect with friends on your home server",
      cardtext: "To sign into Messenger, you need to have an ID.", signin: "Sign In", signin_inv: "Sign In as Invisible",
      noid: "Don't have an ID? Signing up is easy and free.", signup: "Sign Up",
      copyright: "Unofficial fan revival. Not affiliated with Yahoo! Inc.",
      as_: "Signing in as %s", welcome: "Welcome, ", welcome_suffix: "", signout: "Sign Out",
      find: "Find contacts", friends: "Friends", add: "Add", view: "View", viewhist: "View more history", send: "Send",
      empty: "Pick a friend from the list on the left to start chatting.",
      st0: "Available", st2: "Busy", st1: "Be right back", st9: "Stepped out", st8: "Out to lunch", st12: "Invisible", offline: "Offline",
      sys_off: "This contact is offline. Your message will be delivered when they sign in.", sys_prev: "Earlier messages above",
      sys_fail: "The message could not be sent.", expired: "Your session has expired. Please sign in again.",
      loginfail: "Could not sign in (cannot reach the server).", nohist: "No saved conversation in this browser.",
      hideoff: "Hide offline contacts", close: "Close", about_add: "About adding contacts", add_title: "Add a contact",
      add_info: "On this server, every user who has signed in is listed as a friend automatically.",
      signup_title: "Sign Up", signup_info: "On this server an ID is created the first time you sign in. Sign in with the browser ID (default: nyao_taro).",
      help_body: "Click a friend to start a chat. Enter sends, Shift+Enter inserts a new line.\nTalk to echobot and it repeats what you say. Conversation history is stored in this browser only."
    }
  };
  function T(k, a) {
    var d = TXT[S.lang] || TXT.en, s = d.hasOwnProperty(k) ? d[k] : (TXT.en.hasOwnProperty(k) ? TXT.en[k] : k);   // 空文字も有効な文言
    return a === undefined ? s : s.replace("%s", a);
  }

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.appendChild(document.createTextNode(text));
    return e;
  }
  function clear(e) { while (e.firstChild) e.removeChild(e.firstChild); }
  function show(e, on) { e.style.display = on ? "block" : "none"; }
  function setText(e, t) { clear(e); e.appendChild(document.createTextNode(t)); }
  function store(k, v) { try { if (v === undefined) return window.localStorage.getItem(k); window.localStorage.setItem(k, v); } catch (e) {} return null; }

  function applyLang() {
    var all = document.getElementsByTagName("*"), i, k;
    for (i = 0; i < all.length; i++) { k = all[i].getAttribute && all[i].getAttribute("data-t"); if (k) setText(all[i], T(k)); }
    document.title = T("title");
    document.documentElement.lang = S.lang;
    var sel = $("mystatus"), cur = sel.value || "0"; clear(sel);
    var codes = [0, 2, 1, 9, 8, 12];
    for (i = 0; i < codes.length; i++) { var o = el("option", "", T("st" + codes[i])); o.value = codes[i]; sel.appendChild(o); }
    sel.value = cur;
    var send = document.getElementsByTagName("button"), j;
    for (j = 0; j < send.length; j++) if (send[j].className.indexOf("send") >= 0) setText(send[j], T("send"));
    if (S.sid) { renderBuddies(); for (var id in S.chats) updateHead(id); }
  }
  function setLang(l) { S.lang = l; store("ymweb_lang", l); applyLang(); }

  /* ---------- 通信 (XMLHttpRequest) ---------- */
  function xhr(method, url, data, cb) {
    var x = window.XMLHttpRequest ? new XMLHttpRequest() : new ActiveXObject("Microsoft.XMLHTTP");
    url += (url.indexOf("?") < 0 ? "?" : "&") + "_=" + new Date().getTime();
    x.open(method, url, true);
    if (data !== null) x.setRequestHeader("Content-Type", "application/json");
    x.onreadystatechange = function () {
      if (x.readyState !== 4) return;
      var j = null;
      try { j = JSON.parse(x.responseText); } catch (e) {}
      cb(x.status, j);
    };
    try { x.send(data === null ? null : JSON.stringify(data)); } catch (e) { cb(0, null); }
    return x;
  }
  function post(name, data, cb) { xhr("POST", API + name, data, cb || function () {}); }

  /* ---------- 表示用の小道具 ---------- */
  var EMO = [[":-)", "😊"], [":)", "😊"], [":-(", "😞"], [":(", "😞"], [";-)", "😉"], [";)", "😉"],
             [":-D", "😀"], [":D", "😀"], [":-P", "😛"], [":P", "😛"], [":-/", "😕"],
             [":'(", "😢"], [":-*", "😘"], [":-x", "😘"], [":-O", "😮"], ["B-)", "😎"],
             [":-h", "👋"], [">:)", "😈"], [":-B", "🤓"]];
  var EMO_PICK = [":)", ":(", ";)", ":D", ":P", ":-/", ":'(", ":-*", ":-O", "B-)", ":-h", ">:)"];
  function emoji(code) { for (var i = 0; i < EMO.length; i++) if (EMO[i][0] === code) return EMO[i][1]; return code; }

  function cleanText(t) {                 // ANSI / HTMLタグ / 実体参照を普通の文字にする
    t = String(t || "").replace(/\x1b\[[0-9;]*m/g, "").replace(/<[^>]*>/g, "");
    return t.replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, "&");
  }
  function addEmoticons(parent, text) {   // 顔文字を絵文字に(安全のため DOM で組み立てる)
    var re = /(^|[\s])(:-\)|:\)|:-\(|:\(|;-\)|;\)|:-D|:D|:-P|:P|:-\/|:'\(|:-\*|:-x|:-O|B-\)|:-h|>:\)|:-B)(?=$|[\s])/g;
    var last = 0, m;
    while ((m = re.exec(text)) !== null) {
      parent.appendChild(document.createTextNode(text.substring(last, m.index) + m[1]));
      parent.appendChild(document.createTextNode(emoji(m[2])));
      last = m.index + m[0].length;
    }
    parent.appendChild(document.createTextNode(text.substring(last)));
  }
  function fillText(parent, raw) {        // URL をリンクに、改行を <br> に
    var lines = cleanText(raw).split(/\r?\n/);
    for (var i = 0; i < lines.length; i++) {
      if (i) parent.appendChild(document.createElement("br"));
      var parts = lines[i].split(/(https?:\/\/[^\s<>"]+)/);
      for (var j = 0; j < parts.length; j++) {
        if (!parts[j]) continue;
        if (j % 2) { var a = el("a", "", parts[j]); a.href = parts[j]; a.target = "_blank"; parent.appendChild(a); }
        else addEmoticons(parent, parts[j]);
      }
    }
  }
  function hhmm(ts) { var d = new Date(ts * 1000); function z(n) { return (n < 10 ? "0" : "") + n; } return z(d.getHours()) + ":" + z(d.getMinutes()); }
  function avatar(id) {                   // 画像を登録していない人は、汎用のグレーのアイコン
    var v = S.av[id];
    return v ? "/img/" + encodeURIComponent(id) + ".png?v=" + v : "/web/noavatar.png";
  }
  function beep() {
    if (!S.sound) return;
    try {
      var C = window.AudioContext || window.webkitAudioContext; if (!C) return;
      S.ac = S.ac || new C(); var o = S.ac.createOscillator(), g = S.ac.createGain();
      o.connect(g); g.connect(S.ac.destination); o.frequency.value = 880; g.gain.value = 0.08;
      o.start ? o.start(0) : o.noteOn(0); setTimeout(function () { o.stop ? o.stop(0) : o.noteOff(0); }, 120);
    } catch (e) {}
  }

  /* 状態コード → 表示 */
  function isOnline(p) { return p !== undefined && p !== null && p >= 0 && p !== 12; }
  function dotClass(p) {
    if (!isOnline(p)) return "dot";
    if (p === 2) return "dot busy";
    if (p === 0) return "dot on";
    return "dot away";
  }
  function stName(b) { return isOnline(b.presence) ? (b.message || T("st" + b.presence)) : T("offline"); }

  /* ---------- サインイン ----------
     「サインイン」を押すと別ウィンドウ(login.html)が開き、成功すると window.ymLoginDone が呼ばれる。
     「サインインを維持」にチェックしていれば、記憶トークンを保存して、次回からサインイン画面を飛ばす。 */
  var loginWin = null;
  function openLogin(invisible, signup) {
    var url = "/web/login.html?lang=" + S.lang + (invisible ? "&inv=1" : "") + (signup ? "&signup=1" : "");
    loginWin = window.open(url, "ymweb_login", "width=560,height=560,resizable=yes,scrollbars=yes,menubar=no,toolbar=no,location=no");
    if (!loginWin) { location.href = url; return; }       // ポップアップがブロックされたら同じウィンドウで開く
    try { loginWin.focus(); } catch (e) {}
  }
  window.ymLoginDone = function (j, invisible) {
    if (S.sid) return;
    if (j.remember) { store("ymweb_remember", j.remember); store("ymweb_inv", invisible ? "1" : "0"); }
    else { store("ymweb_remember", ""); }
    try { if (loginWin && !loginWin.closed) loginWin.close(); } catch (e) {}
    startApp(j, invisible);
    try { window.focus(); } catch (e2) {}
  };
  function resume(onfail) {              // 記憶トークンで、サインイン画面を出さずに入る
    var tok = store("ymweb_remember");
    if (!tok) { onfail(); return; }
    post("resume", { token: tok }, function (st, j) {
      if (st === 200 && j && j.sid) { startApp(j, store("ymweb_inv") === "1"); }
      else { if (st === 403) store("ymweb_remember", ""); onfail(); }
    });
  }

  function startApp(j, invisible) {
    S.sid = j.sid; S.me = j.user; S.buddies = {}; S.chats = {}; S.av = {}; S.active = "";
    clear($("tabs")); clear($("chatarea")); $("chatarea").appendChild(EMPTY); show(EMPTY, true);
    if (j.av) S.av[S.me] = j.av;
    setContacts(j.contacts);
    setText($("hdme"), S.me); setText($("mename"), S.me);
    $("meimg").src = avatar(S.me);
    $("mystatus").value = invisible ? "12" : "0"; setMyDot();
    if (invisible) post("presence", { sid: S.sid, presenceState: 12 });
    show($("login"), false); show($("app"), true);
    S.sound = store("ymweb_sound") !== "0"; $("soundbtn").className = S.sound ? "" : "off";
    S.hideOff = store("ymweb_hideoff") === "1";
    renderBuddies();
    poll(S.sid); refreshLoop(S.sid);
  }
  function setMyDot() {
    var v = parseInt($("mystatus").value, 10);
    $("mydot").className = v === 12 ? "dot" : dotClass(v);
  }

  function backToLogin(msg) {
    S.sid = "";
    show($("app"), false);
    document.title = T("title");
    if (msg && store("ymweb_remember")) {   // セッション切れでも、サインインを維持していれば黙って入り直す
      resume(function () { show($("login"), true); });
      return;
    }
    show($("login"), true);
  }
  function logout() {
    var sid = S.sid; post("logout", { sid: sid }, function () {});
    store("ymweb_remember", "");            // サインアウトしたら、次回はまたサインイン画面から
    backToLogin("");
  }

  /* ---------- 通知の受信(ロングポーリング) ---------- */
  function poll(sid) {
    if (sid !== S.sid) return;
    xhr("GET", API + "poll?idle=20&sid=" + encodeURIComponent(sid), null, function (st, j) {
      if (sid !== S.sid) return;
      if (st === 403) { backToLogin(T("expired")); return; }
      if (st === 200 && j && j.responses) { for (var i = 0; i < j.responses.length; i++) handleEvent(j.responses[i]); }
      setTimeout(function () { poll(sid); }, st === 200 ? 50 : 3000);
    });
  }
  function refreshLoop(sid) {             // 新しいアカウントや状態の取りこぼしを30秒ごとに補う
    setTimeout(function () {
      if (sid !== S.sid) return;
      xhr("GET", API + "contacts?sid=" + encodeURIComponent(sid), null, function (st, j) {
        if (sid === S.sid && j && j.contacts) { setContacts(j.contacts); renderBuddies(); }
        refreshLoop(sid);
      });
    }, 30000);
  }
  function handleEvent(ev) {
    if (ev.message) onMessage(ev.message);
    else if (ev.buddyStatus) {
      var b = ensureBuddy(ev.buddyStatus.sender);
      b.presence = ev.buddyStatus.presenceState; b.message = ev.buddyStatus.presenceMessage || "";
      afterPresence(b.id);
    } else if (ev.logOff) {
      var b2 = ensureBuddy(ev.logOff.buddy); b2.presence = -1; b2.message = "";
      afterPresence(b2.id);
    }
  }
  function afterPresence(id) { renderBuddies(); var c = S.chats[id]; if (c) updateHead(id); }

  /* ---------- 友だち一覧 ---------- */
  function ensureBuddy(id) { if (!S.buddies[id]) S.buddies[id] = { id: id, presence: -1, message: "" }; return S.buddies[id]; }
  function setContacts(list) {
    var seen = {}, i;
    for (i = 0; i < list.length; i++) {
      var c = list[i], b = ensureBuddy(c.id); b.presence = c.presence; b.message = c.message; seen[c.id] = 1;
      if (c.av) S.av[c.id] = c.av;
    }
    for (var id in S.buddies) if (!seen[id] && !S.chats[id]) delete S.buddies[id];
  }
  function sortedBuddies() {
    var a = [], id;
    for (id in S.buddies) a.push(S.buddies[id]);
    a.sort(function (x, y) {
      var ox = isOnline(x.presence) ? 0 : 1, oy = isOnline(y.presence) ? 0 : 1;
      if (ox !== oy) return ox - oy;
      return x.id < y.id ? -1 : x.id > y.id ? 1 : 0;
    });
    return a;
  }
  function renderBuddies() {
    var box = $("buddies"), keep = box.scrollTop; clear(box);
    var g = el("div", "grp", (S.groupClosed ? "▶ " : "▼ ") + T("friends")); g.onclick = function () { S.groupClosed = !S.groupClosed; renderBuddies(); };
    box.appendChild(g);
    if (!S.groupClosed) {
      var list = sortedBuddies(), f = S.filter.toLowerCase();
      for (var i = 0; i < list.length; i++) {
        (function (b) {
          if (f && b.id.toLowerCase().indexOf(f) < 0) return;
          if (S.hideOff && !isOnline(b.presence)) return;
          var row = el("div", "buddy" + (isOnline(b.presence) ? "" : " off") + (S.active === b.id ? " sel" : ""));
          row.appendChild(el("span", dotClass(b.presence)));
          row.appendChild(document.createTextNode(b.id));
          if (isOnline(b.presence) && b.message) row.appendChild(el("span", "st", " - " + b.message));
          var c = S.chats[b.id]; if (c && c.unread) row.appendChild(el("span", "new", String(c.unread)));
          row.title = b.id + " (" + stName(b) + ")";
          row.onclick = function () { openChat(b.id, true); };
          box.appendChild(row);
        })(list[i]);
      }
    }
    box.scrollTop = keep;
  }

  /* ---------- チャット ---------- */
  function histKey(id) { return "ymweb_h_" + S.me + "_" + id; }
  function loadHist(id) { var s = store(histKey(id)); try { return s ? JSON.parse(s) : []; } catch (e) { return []; } }
  function saveHist(id, who, ts, text) {
    var h = loadHist(id); h.push({ m: who, t: ts, x: text }); if (h.length > 300) h = h.slice(h.length - 300);
    store(histKey(id), JSON.stringify(h));
  }

  function openChat(id, focus) {
    ensureBuddy(id);
    var c = S.chats[id];
    if (!c) {
      c = S.chats[id] = { id: id, unread: 0 };
      var tab = el("li", ""), img = el("img"); img.src = avatar(id); tab.appendChild(img);
      tab.appendChild(document.createTextNode(id));
      var x = el("a", "x", "×"); x.href = "#"; x.title = T("close");
      x.onclick = function (e) { closeChat(id); return stop(e); };
      tab.appendChild(x); tab.onclick = function () { openChat(id, true); };
      c.tab = tab; $("tabs").appendChild(tab);
      buildChat(c);
      var h = loadHist(id), start = h.length > 20 ? h.length - 20 : 0;
      for (var i = start; i < h.length; i++) addBubble(c, h[i].m ? S.me : id, h[i].x, h[i].t, h[i].m);
      if (h.length) addSys(c, T("sys_prev"));
    }
    if (focus) activate(id);
    return c;
  }
  function stop(e) { e = e || window.event; if (e.preventDefault) e.preventDefault(); if (e.stopPropagation) e.stopPropagation(); e.returnValue = false; e.cancelBubble = true; return false; }

  function buildChat(c) {
    var id = c.id, root = el("div", "chat");
    var hd = el("div", "chhd"); c.head = hd; root.appendChild(hd);
    var log = el("div", "log"); c.log = log; root.appendChild(log);

    var tool = el("div", "tool");
    var emo = el("button", "", "😊 ▾"); emo.type = "button";
    emo.onclick = function (e) { showEmo(c, emo); return stop(e); };
    var font = el("select"); var fonts = ["MS Pゴシック", "MS ゴシック", "メイリオ", "Arial", "Verdana"];
    for (var i = 0; i < fonts.length; i++) { var o = el("option", "", fonts[i]); o.value = fonts[i]; font.appendChild(o); }
    var size = el("select"); var sizes = [9, 10, 11, 12, 14, 16, 18];
    for (var j = 0; j < sizes.length; j++) { var o2 = el("option", "", String(sizes[j])); o2.value = sizes[j]; size.appendChild(o2); }
    size.value = "10";
    var bold = el("button", "", "B"); bold.type = "button"; bold.style.fontWeight = "bold";
    var ital = el("button", "", "I"); ital.type = "button"; ital.style.fontStyle = "italic";
    var col = el("div", "col");
    tool.appendChild(emo); tool.appendChild(font); tool.appendChild(size); tool.appendChild(bold); tool.appendChild(ital); tool.appendChild(col);
    root.appendChild(tool);

    var inp = el("div", "inp"), ta = el("textarea"); c.ta = ta;
    var send = el("button", "send", T("send")); send.type = "button";
    inp.appendChild(ta); inp.appendChild(send); root.appendChild(inp);

    function applyStyle() {   // 書式は入力欄の見た目だけに反映(相手の古いアプリでは文字化けするため送信はしません)
      ta.style.fontFamily = font.value; ta.style.fontSize = (parseInt(size.value, 10) + 4) + "px";
      ta.style.fontWeight = bold.className === "on" ? "bold" : "normal"; ta.style.fontStyle = ital.className === "on" ? "italic" : "normal";
    }
    font.onchange = size.onchange = applyStyle;
    bold.onclick = function () { bold.className = bold.className === "on" ? "" : "on"; applyStyle(); };
    ital.onclick = function () { ital.className = ital.className === "on" ? "" : "on"; applyStyle(); };
    applyStyle();

    send.onclick = function () { sendMsg(c); };
    ta.onkeydown = function (e) {
      e = e || window.event; var k = e.keyCode || e.which;
      if (k === 13 && !e.shiftKey && !e.isComposing && k !== 229) { sendMsg(c); return stop(e); }
    };
    root.onclick = function () { hidePopups(); };
    c.root = root; $("chatarea").appendChild(root);
    updateHead(id);
  }

  function updateHead(id) {
    var c = S.chats[id], b = S.buddies[id]; if (!c || !b) return;
    clear(c.head);
    c.head.appendChild(el("span", dotClass(b.presence)));
    c.head.appendChild(el("b", "", id));
    c.head.appendChild(el("span", "stt", "  " + stName(b)));
    var h = el("a", "hist", T("viewhist")); h.href = "#"; h.onclick = function (e) { showHistory(id); return stop(e); };
    c.head.appendChild(h);
  }

  function activate(id) {
    S.active = id;
    for (var k in S.chats) {
      var c = S.chats[k], on = (k === id);
      c.root.className = "chat" + (on ? " act" : "");
      c.tab.className = on ? "act" : (c.unread ? "unread" : "");
    }
    var c2 = S.chats[id]; if (c2) { c2.unread = 0; c2.tab.className = "act"; c2.log.scrollTop = c2.log.scrollHeight; try { c2.ta.focus(); } catch (e) {} }
    show(EMPTY, false);
    updateTitle(); renderBuddies();
  }
  function closeChat(id) {
    var c = S.chats[id]; if (!c) return;
    $("tabs").removeChild(c.tab); $("chatarea").removeChild(c.root); delete S.chats[id];
    if (S.active === id) {
      S.active = ""; var next = null; for (var k in S.chats) next = k;
      if (next) activate(next); else { show(EMPTY, true); updateTitle(); renderBuddies(); }
    } else { updateTitle(); renderBuddies(); }
  }

  function addSys(c, text) { var d = el("div", "sys", text); c.log.appendChild(d); c.log.scrollTop = c.log.scrollHeight; }
  function addBubble(c, who, text, ts, mine) {
    var m = el("div", "msg " + (mine ? "me" : "them"));
    var img = el("img"); img.src = avatar(who); m.appendChild(img);
    var bub = el("div", "bub");
    bub.appendChild(el("div", "who", who));
    bub.appendChild(el("span", "time", hhmm(ts)));
    var t = el("div", "txt"); fillText(t, text); bub.appendChild(t);
    m.appendChild(bub); c.log.appendChild(m);
    c.log.scrollTop = c.log.scrollHeight;
  }

  function sendMsg(c) {
    var text = c.ta.value.replace(/^\s+|\s+$/g, "");
    if (!text) return;
    var now = Math.floor(new Date().getTime() / 1000);
    c.ta.value = "";
    addBubble(c, S.me, text, now, true);
    saveHist(c.id, 1, now, text);
    var b = S.buddies[c.id];
    if (b && !isOnline(b.presence) && !/bot$/.test(c.id)) addSys(c, T("sys_off"));
    post("send", { sid: S.sid, to: c.id, message: text }, function (st) {
      if (st === 403) backToLogin(T("expired"));
      else if (st !== 200) addSys(c, T("sys_fail"));
    });
    try { c.ta.focus(); } catch (e) {}
  }

  function onMessage(m) {
    var from = String(m.sender || "").toLowerCase(), text = m.msg || "", ts = m.timeStamp || Math.floor(new Date().getTime() / 1000);
    if (!from) return;
    var c = openChat(from, false);
    addBubble(c, from, text, ts, false);
    saveHist(from, 0, ts, cleanText(text));
    if (S.active !== from) { c.unread++; c.tab.className = "unread"; }
    if (S.active !== from || (document.hasFocus && !document.hasFocus())) { beep(); }
    if (!S.active) activate(from);
    updateTitle(); renderBuddies();
  }
  function updateTitle() {
    var n = 0; for (var k in S.chats) n += S.chats[k].unread;
    document.title = (n ? "(" + n + ") " : "") + T("title");
  }

  /* ---------- ポップアップ ---------- */
  function hidePopups() { show($("menu"), false); show($("emopop"), false); }
  function showEmo(c, anchor) {
    var p = $("emopop"); clear(p);
    for (var i = 0; i < EMO_PICK.length; i++) (function (code) {
      var s = el("span", "", emoji(code)); s.title = code;
      s.onclick = function (e) { c.ta.value += (c.ta.value && !/\s$/.test(c.ta.value) ? " " : "") + code + " "; hidePopups(); try { c.ta.focus(); } catch (x) {} return stop(e); };
      p.appendChild(s);
    })(EMO_PICK[i]);
    var r = anchor.getBoundingClientRect();
    p.style.left = r.left + "px"; p.style.top = (r.top - 108) + "px"; show(p, true);
  }
  function showMenu(anchor, items, up) {
    var m = $("menu"); clear(m);
    for (var i = 0; i < items.length; i++) (function (it) {
      var d = el("div", "", it[0]); d.onclick = function (e) { hidePopups(); it[1](); return stop(e); }; m.appendChild(d);
    })(items[i]);
    show(m, true);
    var r = anchor.getBoundingClientRect();
    m.style.left = r.left + "px"; m.style.top = (up ? r.top - m.offsetHeight - 2 : r.bottom + 2) + "px";
  }
  function modal(title, build) {
    setText($("modaltitle"), title);
    var b = $("modalbody"); clear(b); build(b); show($("modalbg"), true);
  }
  function textModal(title, text) {
    modal(title, function (b) {
      var parts = text.split("\n");
      for (var i = 0; i < parts.length; i++) { if (i) b.appendChild(document.createElement("br")); b.appendChild(document.createTextNode(parts[i])); }
    });
  }
  function showHistory(id) {
    modal(T("history"), function (body) {
      var ids = [], k, i;
      for (k in S.buddies) ids.push(k);
      var sel = el("select");
      for (i = 0; i < ids.length; i++) { var o = el("option", "", ids[i]); o.value = ids[i]; sel.appendChild(o); }
      if (id) sel.value = id;
      var pre = el("pre");
      function draw() {
        var h = loadHist(sel.value), out = [];
        for (var j = 0; j < h.length; j++) {
          var d = new Date(h[j].t * 1000);
          out.push("[" + (d.getMonth() + 1) + "/" + d.getDate() + " " + hhmm(h[j].t) + "] " + (h[j].m ? S.me : sel.value) + ": " + h[j].x);
        }
        setText(pre, out.length ? out.join("\n") : T("nohist"));
      }
      sel.onchange = draw; body.appendChild(sel); body.appendChild(pre); draw();
    });
  }

  /* ---------- イベント登録 ---------- */
  function init() {
    var q = /[?&]lang=(ja|en)/.exec(location.search);
    S.lang = q ? q[1] : (store("ymweb_lang") || ((navigator.language || navigator.userLanguage || "ja").indexOf("ja") === 0 ? "ja" : "en"));
    applyLang();
    $("loginbtn").onclick = function () { openLogin(false, false); };
    $("invbtn").onclick = function (e) { openLogin(true, false); return stop(e); };
    $("signupbtn").onclick = function () { openLogin(false, true); };
    $("langja").onclick = function (e) { setLang("ja"); return stop(e); };
    $("langen").onclick = function (e) { setLang("en"); return stop(e); };
    $("lghelp").onclick = $("helpbtn").onclick = function (e) { textModal(T("help"), T("help_body")); return stop(e); };
    $("logout").onclick = function (e) { logout(); return stop(e); };
    $("soundbtn").onclick = function (e) { S.sound = !S.sound; store("ymweb_sound", S.sound ? "1" : "0"); this.className = S.sound ? "" : "off"; return stop(e); };
    $("histbtn").onclick = function (e) { showHistory(S.active); return stop(e); };
    $("modalx").onclick = function (e) { show($("modalbg"), false); return stop(e); };
    $("modalbg").onclick = function (e) { e = e || window.event; var t = e.target || e.srcElement; if (t === $("modalbg")) show($("modalbg"), false); };
    $("mystatus").onchange = function () { setMyDot(); post("presence", { sid: S.sid, presenceState: parseInt(this.value, 10) }); };
    var s = $("search");
    s.onkeyup = s.onchange = s.oninput = function () { S.filter = s.value; $("searchhint").style.display = s.value ? "none" : "block"; renderBuddies(); };
    $("addbtn").onclick = function (e) {
      showMenu(this, [[T("about_add"), function () { textModal(T("add_title"), T("add_info")); }]], true);
      return stop(e);
    };
    $("viewbtn").onclick = function (e) {
      showMenu(this, [[(S.hideOff ? "✓ " : "") + T("hideoff"), function () { S.hideOff = !S.hideOff; store("ymweb_hideoff", S.hideOff ? "1" : "0"); renderBuddies(); }]], true);
      return stop(e);
    };
    document.onclick = hidePopups;
    // 起動: 別ウィンドウにできなかったときの結果 → 記憶トークン → サインイン画面、の順
    var pend = null;
    try { pend = window.sessionStorage.getItem("ymweb_pending"); window.sessionStorage.removeItem("ymweb_pending"); } catch (e) {}
    if (pend) {
      try { var pj = JSON.parse(pend); window.ymLoginDone(pj, !!pj.invisible); return; } catch (e2) {}
    }
    resume(function () { show($("login"), true); });
  }
  init();
})();
