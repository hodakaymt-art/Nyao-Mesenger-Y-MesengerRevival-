/* サインイン用の別ウィンドウ。ES5 のみ。
   成功すると、開いたもとのウィンドウ(window.opener.ymLoginDone)へ結果を渡して閉じる。 */
(function () {
  var TXT = {
    ja: {
      help: "ヘルプ", h1: "メッセンジャー ウェブ版にログインしよう",
      b1: "ブラウザからIM(ダウンロード不要)", b2: "職場のPCやネットカフェ、おばあちゃんのノートPCからでも友だちとつながれます",
      b3: "プライバシーも安心 ― オンライン状態(ログインを隠す・取り込み中など)を自分で選べます",
      signin_to: "メッセンジャーにサインイン", idlabel: "ID", eg: "(例: nyao_taro)", pwlabel: "パスワード",
      keep: "サインインを維持する", keepsub: "サインアウトするまで、このブラウザではサインイン画面を表示しません。[共有のパソコンではチェックを外してください]",
      signin: "サインイン", cant: "アカウントにアクセスできない", noid: "IDをお持ちでない場合", noid2: "登録は簡単です。", signup: "新規登録",
      unofficial: "非公式のファンによる復活版です。Yahoo! Inc. とは関係ありません。自宅サーバー用のログインで、実在のサービスのパスワードは入力しないでください。",
      e_badpw: "IDまたはパスワードが違います。", e_nopw: "パスワードを入力してください。", e_badid: "IDには英数字と _ . - が使えます(32文字まで)。",
      e_notweb: "このIDは携帯アプリ用のアカウントです。ブラウザ用の別のIDでサインインしてください。", e_noacct: "このIDは登録されていません。",
      e_net: "サーバーに接続できません。",
      i_signup: "このサーバーでは、新しいIDとパスワードで初めてサインインすると、そのIDが作られます。",
      i_cant: "パスワードを忘れた場合は、サーバーの管理者(あなた)が ym_data.json からそのIDを削除すると、作り直せます。",
      i_help: "友だちの携帯アプリ(iOS / Android)とメッセージを送り合えます。パスワードは、このサーバーの中だけで使われます。"
    },
    en: {
      help: "Help", h1: "Log in to enjoy Messenger for the Web",
      b1: "IM through web browsers (no download)", b2: "Stay in touch from work PCs, Internet cafés, and Grandma's laptop",
      b3: "Control your privacy - show an online status (invisible, busy, etc.) to everyone",
      signin_to: "Sign in to Messenger", idlabel: "ID", eg: "(e.g. nyao_taro)", pwlabel: "Password",
      keep: "Keep me signed in", keepsub: "until I sign out on this browser. [Uncheck if on a shared computer]",
      signin: "Sign In", cant: "I can't access my account", noid: "Don't have an ID?", noid2: "Signing up is easy.", signup: "Sign Up",
      unofficial: "Unofficial fan revival. Not affiliated with Yahoo! Inc. This is a login for your own home server - never enter the password of a real online service.",
      e_badpw: "The ID or password is incorrect.", e_nopw: "Please enter your password.", e_badid: "IDs may use letters, digits and _ . - (up to 32 characters).",
      e_notweb: "This ID belongs to a mobile app account. Sign in with a different, browser-only ID.", e_noacct: "This ID is not registered.",
      e_net: "Cannot reach the server.",
      i_signup: "On this server, the ID is created the first time you sign in with a new ID and password.",
      i_cant: "If you forgot the password, the server owner (you) can delete that ID from ym_data.json and create it again.",
      i_help: "You can exchange messages with friends on the mobile apps (iOS / Android). Passwords are only used inside this server."
    }
  };
  var lang = "ja";
  function $(id) { return document.getElementById(id); }
  function store(k, v) { try { if (v === undefined) return window.localStorage.getItem(k); window.localStorage.setItem(k, v); } catch (e) {} return null; }
  function T(k) { var d = TXT[lang]; return d.hasOwnProperty(k) ? d[k] : TXT.en[k]; }
  function setText(e, t) { while (e.firstChild) e.removeChild(e.firstChild); e.appendChild(document.createTextNode(t)); }
  function stop(e) { e = e || window.event; if (e.preventDefault) e.preventDefault(); e.returnValue = false; return false; }
  function param(n) { var m = new RegExp("[?&]" + n + "=([^&]*)").exec(location.search); return m ? decodeURIComponent(m[1]) : ""; }

  function apply() {
    var all = document.getElementsByTagName("*");
    for (var i = 0; i < all.length; i++) { var k = all[i].getAttribute && all[i].getAttribute("data-t"); if (k) setText(all[i], T(k)); }
    document.documentElement.lang = lang;
    document.title = T("signin_to");
  }
  function setLang(l) { lang = l; store("ymweb_lang", l); apply(); }
  function note(t, isErr) { var e = $(isErr ? "lperr" : "lpnote"); $("lperr").innerHTML = ""; $("lpnote").innerHTML = ""; setText(e, t); }

  function xhr(method, url, data, cb) {
    var x = window.XMLHttpRequest ? new XMLHttpRequest() : new ActiveXObject("Microsoft.XMLHTTP");
    url += (url.indexOf("?") < 0 ? "?" : "&") + "_=" + new Date().getTime();
    x.open(method, url, true);
    if (data !== null) x.setRequestHeader("Content-Type", "application/json");
    x.onreadystatechange = function () {
      if (x.readyState !== 4) return;
      var j = null; try { j = JSON.parse(x.responseText); } catch (e) {}
      cb(x.status, j);
    };
    try { x.send(data === null ? null : JSON.stringify(data)); } catch (e) { cb(0, null); }
  }

  function done(j) {
    var inv = param("inv") === "1";
    j.invisible = inv;
    try {
      if (window.opener && !window.opener.closed && window.opener.ymLoginDone) {
        window.opener.ymLoginDone(j, inv); window.close(); return;
      }
    } catch (e) {}
    try { window.sessionStorage.setItem("ymweb_pending", JSON.stringify(j)); } catch (e2) {}   // 別ウィンドウにできなかったとき
    location.href = "/";
  }

  function submit() {
    var id = $("uid").value.replace(/^\s+|\s+$/g, ""), pw = $("pw").value;
    if (!pw) { note(T("e_nopw"), true); $("pw").focus(); return; }
    $("go").disabled = true; note("", true);
    xhr("POST", "/web/api/login", { id: id, password: pw, remember: $("keep").checked }, function (st, j) {
      $("go").disabled = false;
      if (st === 200 && j && j.sid) { done(j); return; }
      if (st === 0) { note(T("e_net"), true); return; }
      note(T("e_" + ((j && j.code) || "badpw")), true);
      $("pw").value = ""; $("pw").focus();
    });
  }

  function init() {
    lang = param("lang") || store("ymweb_lang") || ((navigator.language || navigator.userLanguage || "ja").indexOf("ja") === 0 ? "ja" : "en");
    if (lang !== "ja" && lang !== "en") lang = "ja";
    apply();
    $("go").onclick = function (e) { submit(); return stop(e); };
    $("lpbox").onsubmit = function () { submit(); return false; };
    $("lpsignup").onclick = function (e) { note(T("i_signup"), false); return stop(e); };
    $("cant").onclick = function (e) { note(T("i_cant"), false); return stop(e); };
    $("lphelp").onclick = $("lphelp2").onclick = function (e) { note(T("i_help"), false); return stop(e); };
    $("langja").onclick = function (e) { setLang("ja"); return stop(e); };
    $("langen").onclick = function (e) { setLang("en"); return stop(e); };
    if (param("signup") === "1") note(T("i_signup"), false);
    var pre = param("id");
    if (pre) $("uid").value = pre;
    else xhr("GET", "/web/api/config", null, function (st, j) { if (j && j.defaultId && !$("uid").value) $("uid").value = j.defaultId; });
    setTimeout(function () { try { ($("uid").value ? $("pw") : $("uid")).focus(); } catch (e) {} }, 100);
  }
  init();
})();
