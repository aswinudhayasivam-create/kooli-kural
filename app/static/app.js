/* Kooli Kural front end: record, read back, correct, compute. */

(function () {
  "use strict";

  var OPTIONS = JSON.parse(document.getElementById("options").textContent);
  var $ = function (id) { return document.getElementById(id); };

  var state = {
    lang: "ta-IN",
    text: "",
    understood: null,
    result: null
  };

  // ---- helpers ---------------------------------------------------------

  function show(id) { $(id).hidden = false; }
  function hide(id) { $(id).hidden = true; }
  function fail(id, msg) { var el = $(id); el.textContent = msg; el.hidden = false; }
  function clearErr(id) { var el = $(id); el.textContent = ""; el.hidden = true; }

  function rupees(v) {
    var n = Number(v);
    if (!isFinite(n)) { return String(v); }
    var s = n.toFixed(2);
    var parts = s.split(".");
    var whole = parts[0];
    var neg = whole.charAt(0) === "-";
    if (neg) { whole = whole.slice(1); }
    if (whole.length > 3) {
      var head = whole.slice(0, -3);
      var tail = whole.slice(-3);
      var groups = [];
      while (head.length > 2) { groups.unshift(head.slice(-2)); head = head.slice(0, -2); }
      if (head) { groups.unshift(head); }
      whole = groups.join(",") + "," + tail;
    }
    return (neg ? "-" : "") + whole + "." + parts[1];
  }

  function fmtDate(iso) {
    if (!iso) { return ""; }
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso));
    if (!m) { return String(iso); }
    var months = ["January", "February", "March", "April", "May", "June",
                  "July", "August", "September", "October", "November", "December"];
    return Number(m[3]) + " " + months[Number(m[2]) - 1] + " " + m[1];
  }

  function employment(code) {
    for (var i = 0; i < OPTIONS.length; i++) {
      if (OPTIONS[i].code === code) { return OPTIONS[i]; }
    }
    return OPTIONS[0];
  }

  function fillEmployments(keep) {
    var sel = $("f_employment");
    sel.innerHTML = "";
    OPTIONS.forEach(function (emp) {
      var o = document.createElement("option");
      o.value = emp.code;
      o.textContent = emp.name_ta ? emp.name_ta + " — " + emp.name_en : emp.name_en;
      sel.appendChild(o);
    });
    if (keep) { sel.value = keep; }
    if (!sel.value && sel.options.length) { sel.selectedIndex = 0; }
  }

  function fillClasses(code, keep) {
    var emp = employment(code);
    var sel = $("f_class");
    sel.innerHTML = "";
    emp.classes.forEach(function (c) {
      var o = document.createElement("option");
      o.value = c.name_en;
      o.textContent = c.name_ta ? c.name_ta + " — " + c.name_en : c.name_en;
      sel.appendChild(o);
    });
    if (keep) { sel.value = keep; }
    if (!sel.value && sel.options.length) { sel.selectedIndex = 0; }
  }

  function fillZones(code, keep) {
    var emp = employment(code);
    var sel = $("f_zone");
    sel.innerHTML = "";
    emp.zones.forEach(function (z) {
      var o = document.createElement("option");
      o.value = z.code;
      o.textContent = z.label + " — " + z.definition;
      sel.appendChild(o);
    });
    if (keep) { sel.value = keep; }
    if (!sel.value && sel.options.length) { sel.selectedIndex = 0; }
    zoneHint();
  }

  function selectedClass() {
    var emp = employment($("f_employment").value);
    var name = $("f_class").value;
    for (var i = 0; i < emp.classes.length; i++) {
      if (emp.classes[i].name_en === name) {
        return { emp: emp, cls: emp.classes[i] };
      }
    }
    return null;
  }

  /* The rate for the class and zone picked, with the notification it comes
     from. This is the "rate lookup that shows its citation" the deck promises. */
  function zoneHint() {
    var emp = employment($("f_employment").value);
    var z = $("f_zone").value;
    var row = null;
    emp.zones.forEach(function (x) { if (x.code === z) { row = x; } });
    var picked = selectedClass();
    var html = "";
    if (row) {
      html += "மண்டலம்: " + row.definition + ".";
    }
    if (picked && picked.cls.rates[z]) {
      var basic = Number(picked.cls.rates[z]);
      var da = Number(emp.da_monthly);
      html += " <strong>" + picked.cls.name_en + "</strong> — அடிப்படை ₹" + rupees(basic) +
        " + அகவிலைப்படி ₹" + rupees(da) + " = மாதம் <strong>₹" + rupees(basic + da) +
        "</strong>. <span class=\"en\">" + emp.order_no + ".</span>";
    }
    $("zonehint").innerHTML = html;
  }

  // ---- step 1: the note ------------------------------------------------

  var SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  var recog = null;
  var listening = false;
  var startedAt = 0;
  var ticker = null;

  function setMicState(text) { $("micstate").textContent = text; }

  function stopTicker() {
    if (ticker) { clearInterval(ticker); ticker = null; }
  }

  function startListening() {
    if (!SpeechRec) {
      setMicState("இந்த உலாவியில் குரல் பதிவு இல்லை. கீழே தட்டச்சு செய்யுங்கள். " +
                  "(This browser has no speech input. Type below.)");
      $("transcript").focus();
      return;
    }
    clearErr("err1");
    recog = new SpeechRec();
    recog.lang = state.lang;
    recog.continuous = true;
    recog.interimResults = true;

    var base = $("transcript").value.trim();
    var finalText = base ? base + " " : "";

    recog.onresult = function (e) {
      var interim = "";
      for (var i = e.resultIndex; i < e.results.length; i++) {
        var r = e.results[i];
        if (r.isFinal) { finalText += r[0].transcript.trim() + " "; }
        else { interim += r[0].transcript; }
      }
      $("transcript").value = (finalText + interim).replace(/\s+/g, " ").trim();
    };
    recog.onerror = function (e) {
      var msg = {
        "not-allowed": "மைக்கிற்கு அனுமதி தேவை. உலாவியின் அமைப்புகளில் மைக்கை அனுமதிக்கவும். (Microphone permission is needed.)",
        "service-not-allowed": "குரல் சேவை இந்த இணைப்பில் இல்லை. தட்டச்சு செய்யுங்கள். (Speech service unavailable.)",
        "no-speech": "எதுவும் கேட்கவில்லை. மீண்டும் முயற்சிக்கவும். (Nothing was heard.)",
        "audio-capture": "மைக் கிடைக்கவில்லை. (No microphone found.)",
        "network": "இணைப்பு தேவை. (Network error.)"
      }[e.error] || ("குரல் பிழை: " + e.error);
      setMicState(msg);
    };
    recog.onend = function () {
      if (!listening) { return; }
      // Chrome stops after a pause; start again while the button is on.
      try { recog.start(); } catch (err) { /* ignore */ }
    };

    try {
      recog.start();
    } catch (err) {
      setMicState("குரல் பதிவைத் தொடங்க முடியவில்லை. (Could not start recording.)");
      return;
    }

    listening = true;
    startedAt = Date.now();
    $("mic").classList.add("listening");
    $("mic").querySelector(".label").textContent = "நிறுத்து";
    $("mic").querySelector(".sub").textContent = "Tap to stop";
    ticker = setInterval(function () {
      var s = Math.floor((Date.now() - startedAt) / 1000);
      setMicState("கேட்டுக்கொண்டிருக்கிறது… " + Math.floor(s / 60) + ":" +
                  ("0" + (s % 60)).slice(-2));
    }, 250);
  }

  function stopListening() {
    listening = false;
    stopTicker();
    if (recog) { try { recog.stop(); } catch (err) { /* ignore */ } }
    $("mic").classList.remove("listening");
    $("mic").querySelector(".label").textContent = "பேசுங்கள்";
    $("mic").querySelector(".sub").textContent = "Tap and speak";
    setMicState("");
    state.text = $("transcript").value.trim();
    if (state.text) { readNote(state.text); }
  }

  $("mic").addEventListener("click", function () {
    if (listening) { stopListening(); } else { startListening(); }
  });

  document.querySelectorAll(".chip").forEach(function (b) {
    b.addEventListener("click", function () {
      document.querySelectorAll(".chip").forEach(function (x) { x.classList.remove("on"); });
      b.classList.add("on");
      state.lang = b.dataset.lang;
      if (listening) { stopListening(); }
    });
  });

  $("transcript").addEventListener("input", function () {
    state.text = $("transcript").value.trim();
    if (!listening) { setMicState(""); }
  });

  // ---- step 2: read it back -------------------------------------------

  function readNote(text) {
    clearErr("err1");
    var btn = $("tostep2");
    btn.disabled = true;
    fetch("/api/understand", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: text })
    }).then(function (r) {
      if (!r.ok) { throw new Error("read"); }
      return r.json();
    }).then(function (u) {
      state.understood = u;
      applyUnderstanding(u, text);
      show("step2");
      $("step2").scrollIntoView({ behavior: "smooth", block: "start" });
    }).catch(function () {
      fail("err1", "சொன்னதைப் புரிந்துகொள்ள முடியவில்லை. மீண்டும் முயற்சிக்கவும். (Could not read that.)");
    }).then(function () {
      btn.disabled = false;
    });
  }

  function applyUnderstanding(u, text) {
    var notes = [];

    fillEmployments(u.employment);
    fillClasses(u.employment, u.job_class);
    fillZones(u.employment, u.zone || "");
    $("f_hours").value = u.hours_week !== null ? u.hours_week : "";
    $("f_paid").value = u.paid_amount !== null ? u.paid_amount : "";
    $("f_period").value = u.paid_period || "day";

    var days = u.days_worked;
    if (days === null && u.hours_week !== null && $("f_period").value === "day") {
      days = Math.min(6, Math.max(1, Math.round(Number(u.hours_week) / 8)));
      notes.push("வேலை நாட்கள் சொல்லவில்லை — " + days +
        " நாட்கள் என வைத்துள்ளோம், தவறென்றால் மாற்றுங்கள். (No days were said, so " +
        days + " is filled in from the hours.)");
    }
    $("f_days").value = days !== null ? days : "";

    var rb = $("readback");
    rb.innerHTML = '<span class="lbl">நீங்கள் சொன்னது / What we heard</span>';
    var p = document.createElement("p");
    p.style.margin = "0";
    p.textContent = text;
    rb.appendChild(p);
    rb.hidden = false;

    if (u.notes.indexOf("class_default") !== -1) {
      notes.push("பணி தெளிவாகத் தெரியவில்லை — பொதுவான பணியாக வைத்துள்ளோம். மாற்றலாம். " +
                 "(The job was not clear, so a general class is selected. You can change it.)");
    }
    if (u.notes.indexOf("rate_period_guessed") !== -1) {
      notes.push("ஊதியம் எந்தக் காலத்திற்கு என்று சொல்லவில்லை — நாள் ஊதியமாக எடுத்துக்கொண்டோம். " +
                 "(No period was said, so it is read as a daily rate.)");
    }
    if (!u.zone) {
      notes.push("இடம் சொல்லவில்லை — மண்டலத்தை நீங்கள் தேர்ந்தெடுக்க வேண்டும். " +
                 "(No place was said, so choose the zone.)");
    }
    if (u.hours_week === null) {
      notes.push("மணி நேரம் சொல்லவில்லை. (No hours were given.)");
    }
    if (notes.length) {
      var ul = document.createElement("ul");
      ul.className = "hint";
      ul.style.paddingLeft = "18px";
      notes.forEach(function (n) {
        var li = document.createElement("li");
        li.textContent = n;
        ul.appendChild(li);
      });
      rb.appendChild(ul);
    }
  }

  $("f_employment").addEventListener("change", function () {
    fillClasses(this.value, "");
    fillZones(this.value, "");
  });
  $("f_zone").addEventListener("change", zoneHint);
  $("f_class").addEventListener("change", zoneHint);

  $("tostep2").addEventListener("click", function () {
    var text = $("transcript").value.trim();
    if (!text) {
      fail("err1", "முதலில் வேலையைச் சொல்லுங்கள், அல்லது தட்டச்சு செய்யுங்கள். (Say or type the note first.)");
      return;
    }
    if (listening) { stopListening(); return; }
    state.text = text;
    readNote(text);
  });

  $("back1").addEventListener("click", function () {
    hide("step2");
    $("step1").scrollIntoView({ behavior: "smooth", block: "start" });
  });

  // ---- step 3: compute -------------------------------------------------

  function formBody() {
    return {
      employment: $("f_employment").value,
      job_class: $("f_class").value,
      zone: $("f_zone").value,
      hours_week: $("f_hours").value || "0",
      days_worked: $("f_days").value || "0",
      paid_amount: $("f_paid").value || "0",
      paid_period: $("f_period").value,
      employer: $("f_employer").value.trim(),
      transcript: state.text
    };
  }

  function renderResult(d) {
    var host = $("result");
    host.innerHTML = "";

    var sum = document.createElement("div");
    sum.className = "summary";

    function cell(k, v, cls) {
      var div = document.createElement("div");
      if (cls) { div.className = cls; }
      var kk = document.createElement("span");
      kk.className = "k";
      kk.textContent = k;
      var vv = document.createElement("span");
      vv.className = "v";
      vv.innerHTML = (v === null || v === undefined)
        ? "இல்லை <small>none</small>"
        : "₹" + rupees(v);
      div.appendChild(kk);
      div.appendChild(vv);
      return div;
    }

    sum.appendChild(cell("சட்டப்படி குறைந்தபட்சம் / Minimum", d.weekly_minimum));
    sum.appendChild(cell("கொடுத்தது / Paid", d.paid_weekly));
    sum.appendChild(cell("பற்றாக்குறை / Shortfall",
                        d.has_shortfall ? d.shortfall : null,
                        d.has_shortfall ? "short" : "clear"));
    host.appendChild(sum);

    var verdict = document.createElement("p");
    verdict.className = "verdict";
    if (d.has_shortfall) {
      verdict.innerHTML = "இந்த வாரத்திற்கு <strong>₹" + rupees(d.shortfall) +
        "</strong> குறைவாகக் கொடுக்கப்பட்டுள்ளது. " +
        "<span class=\"en\">Short by ₹" + rupees(d.shortfall) +
        " against the notified minimum for " + d.job_class + ", " + d.zone_label + ".</span>";
    } else {
      verdict.innerHTML = "குறைந்தபட்ச ஊதியம் கொடுக்கப்பட்டுள்ளது. பற்றாக்குறை இல்லை. " +
        "<span class=\"en\">No shortfall against the notified minimum.</span>";
    }
    host.appendChild(verdict);

    var table = document.createElement("table");
    table.className = "calc";
    d.lines.forEach(function (line) {
      var tr = document.createElement("tr");
      if (line.total) { tr.className = "total"; }
      var td1 = document.createElement("td");
      td1.innerHTML = line.label_ta + '<span class="d">' + line.label_en +
        " · " + line.detail + "</span>";
      var td2 = document.createElement("td");
      td2.className = "amt";
      td2.textContent = "₹" + rupees(line.amount);
      tr.appendChild(td1);
      tr.appendChild(td2);
      table.appendChild(tr);
    });
    host.appendChild(table);

    var cite = document.createElement("div");
    cite.className = "cite";
    cite.innerHTML =
      "<strong>" + d.order.number + "</strong>, " + d.order.department +
      ", " + fmtDate(d.order.date) + ". " + d.order.gazette + ". In force from " +
      fmtDate(d.order.effective_from) + ".<br>" +
      "Dearness allowance: Statement No." + d.da.statement + ", " +
      d.da.authority + ", dated " + fmtDate(d.da.date) + ", effective " +
      fmtDate(d.da.effective_from) + " — ₹" + d.da.per_point + " a month for each of the " +
      d.da.points + " points by which the 2025 average Chennai consumer price index " +
      "exceeds the base of " + d.da.base_points + " (₹" + rupees(d.da.monthly) +
      " a month).<br>" +
      "இது ஒரு கணக்கீடு மட்டுமே. சட்ட ஆலோசனை அல்ல. " +
      "<span class=\"en\">A computation against the cited notification, not legal advice.</span>";
    host.appendChild(cite);
  }

  $("compute").addEventListener("click", function () {
    clearErr("err2");
    var body = formBody();
    if (!body.hours_week || Number(body.hours_week) <= 0) {
      fail("err2", "வாரத்தில் எத்தனை மணி நேரம் வேலை செய்தீர்கள் என்று போடுங்கள். (Enter the hours worked this week.)");
      $("f_hours").focus();
      return;
    }
    if (body.paid_period === "day" && Number(body.days_worked) <= 0) {
      fail("err2", "ஒரு நாள் ஊதியம் என்றால், எத்தனை நாட்கள் வேலை செய்தீர்கள் என்று போடுங்கள். " +
                   "(A daily rate needs the number of days worked.)");
      $("f_days").focus();
      return;
    }
    if (!body.paid_amount || Number(body.paid_amount) < 0 || $("f_paid").value === "") {
      fail("err2", "எவ்வளவு கொடுத்தார்கள் என்று போடுங்கள். (Enter the amount paid.)");
      $("f_paid").focus();
      return;
    }
    var btn = $("compute");
    btn.disabled = true;
    fetch("/api/compute", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    }).then(function (r) {
      if (!r.ok) { return r.json().then(function (e) { throw new Error(e.detail || "compute"); }); }
      return r.json();
    }).then(function (d) {
      state.result = d;
      renderResult(d);
      hide("intro");
      hide("step1");
      hide("step2");
      show("step3");
      $("step3").scrollIntoView({ behavior: "smooth", block: "start" });
    }).catch(function (e) {
      fail("err2", "கணக்கிட முடியவில்லை: " + e.message + " (Could not compute.)");
    }).then(function () {
      btn.disabled = false;
    });
  });

  $("mkslip").addEventListener("click", function () {
    clearErr("err3");
    var btn = $("mkslip");
    btn.disabled = true;
    btn.querySelector("em").textContent = "தயாராகிறது… / preparing…";
    fetch("/api/slip", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(formBody())
    }).then(function (r) {
      if (!r.ok) { throw new Error("slip"); }
      return r.json();
    }).then(function (d) {
      window.location.href = d.url;
    }).catch(function () {
      fail("err3", "ரசீது தயாரிக்க முடியவில்லை. மீண்டும் முயற்சிக்கவும். (Could not make the slip.)");
    }).then(function () {
      btn.disabled = false;
      btn.querySelector("em").textContent = "Download the rate slip";
    });
  });

  $("edit").addEventListener("click", function () {
    hide("step3");
    show("intro");
    show("step2");
    $("step2").scrollIntoView({ behavior: "smooth", block: "start" });
  });

  $("again").addEventListener("click", function () {
    hide("step2");
    hide("step3");
    show("intro");
    show("step1");
    $("transcript").value = "";
    state.text = "";
    $("step1").scrollIntoView({ behavior: "smooth", block: "start" });
  });

  // ---- start -----------------------------------------------------------

  fillEmployments("shops");
  fillClasses("shops", "");
  fillZones("shops", "");
})();
