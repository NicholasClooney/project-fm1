/* Listening queue: everything waiting for the ear, answered with buttons.
   Answers go to the page's own server (POST api/verdict), which appends them to a file.
   If that fails, the answer stays in this browser and Copy all still carries it. */
(function () {
  "use strict";
  var UNSENT_KEY = "listening-queue-unsent-v1";
  var $ = function (id) { return document.getElementById(id); };
  var state = { items: [], entrances: {} };
  var unsent = {};
  var view = "queue";
  var trackId = null;
  try { unsent = JSON.parse(localStorage.getItem(UNSENT_KEY)) || {}; } catch (e) { unsent = {}; }

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (key) {
      if (key === "text") node.textContent = attrs[key];
      else if (key === "class") node.className = attrs[key];
      else node.setAttribute(key, attrs[key]);
    });
    (children || []).forEach(function (child) { if (child) node.appendChild(child); });
    return node;
  }
  function clock(seconds) {
    var m = Math.floor(seconds / 60), s = seconds - m * 60;
    return m + ":" + (s < 10 ? "0" : "") + s.toFixed(2);
  }
  function verdictOf(target, saved) { return unsent[target] || saved || null; }
  function saveUnsent() { try { localStorage.setItem(UNSENT_KEY, JSON.stringify(unsent)); } catch (e) {} }

  function send(payload, stateNode) {
    stateNode.className = "state";
    stateNode.textContent = "Saving...";
    return fetch("api/verdict", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload)
    }).then(function (response) {
      if (!response.ok) throw new Error("status " + response.status);
      return response.json();
    }).then(function (body) {
      delete unsent[payload.target];
      saveUnsent();
      return body.saved;
    }, function () {
      payload.unsent = true;
      unsent[payload.target] = payload;
      saveUnsent();
      return payload;
    });
  }
  function describe(verdict) {
    if (!verdict) return "";
    var said = verdict.verdict;
    if (said === "new") said = "new instrument";
    if (said === "not-new") said = "not new";
    if (said === "same-as") said = "same as " + verdict.same_as;
    if (verdict.unsent) return "Not saved to the file. Kept in this browser: " + said + ". Use Copy all.";
    return "Saved: " + said + (verdict.at ? " at " + verdict.at.slice(11, 16) + " UTC" : "");
  }
  function showState(node, verdict) {
    node.textContent = describe(verdict);
    node.className = "state" + (verdict ? (verdict.unsent ? " unsent" : " saved") : "");
  }
  function player(key, file, base) {
    var title = el("span", {}, [el("b", { text: key ? key + "  " : "" })]);
    title.appendChild(document.createTextNode(file.label || key));
    return el("div", { class: "play" }, [title, el("audio", { controls: "", preload: "none", src: base + file.src })]);
  }

  function itemCard(item) {
    var verdict = verdictOf(item.id, item.verdict);
    var failed = item.check && item.check.status === "fail";
    var card = el("article", { class: "card" + (verdict ? " answered" : "") + (failed ? " failed" : "") +
      (item.superseded ? " superseded" : ""), "data-item": item.id });
    card.appendChild(el("div", { class: "meta" }, [
      el("span", { class: "chip", text: item.mission }), el("span", { text: item.id })
    ]));
    card.appendChild(el("p", { class: "q", text: item.question }));
    if (item.superseded) card.appendChild(el("p", { class: "check", text: "Superseded: " + (item.superseded.reason || "a newer round replaced this") }));
    if (item.check && (item.check.text || item.check.status !== "none")) {
      var word = failed ? "Automatic check failed" : item.check.status === "pass" ? "Automatic check passed" : "Automatic check";
      card.appendChild(el("p", { class: "check " + item.check.status, text: word + (item.check.text ? ": " + item.check.text : "") }));
    }
    [["", item.files.ref], ["A", item.files.a], ["B", item.files.b]].forEach(function (pair) {
      if (pair[1]) card.appendChild(player(pair[0], pair[1], "queue-data/"));
    });
    var note = el("textarea", { class: "note", rows: "1", placeholder: "note (optional)", "aria-label": "note for " + item.id });
    note.value = verdict && verdict.note || "";
    var stateNode = el("p", { class: "state" });
    showState(stateNode, verdict);
    var buttons = el("div", { class: "answers" });
    var current = verdict && verdict.verdict;
    function answer(value) {
      current = value;
      Array.prototype.forEach.call(buttons.children, function (b) { b.setAttribute("aria-pressed", String(b.value === value)); });
      send({ target: item.id, verdict: value, note: note.value }, stateNode).then(function (saved) {
        item.verdict = saved.unsent ? item.verdict : saved;
        card.classList.add("answered");
        showState(stateNode, saved);
        count();
      });
    }
    ["A", "B", "same"].forEach(function (value) {
      if (value === "B" && !item.files.b) return;
      var button = el("button", { type: "button", value: value, "aria-pressed": String(current === value), text: value });
      button.addEventListener("click", function () { answer(value); });
      buttons.appendChild(button);
    });
    note.addEventListener("change", function () { if (current) answer(current); });
    card.appendChild(buttons);
    card.appendChild(note);
    card.appendChild(el("p", { class: "default", text: "If no answer comes: " + item.default }));
    card.appendChild(stateNode);
    return card;
  }

  function renderItems() {
    var root = $("items"), showAnswered = $("show-answered").checked, lastGroup = null, shown = 0;
    root.textContent = "";
    state.items.forEach(function (item) {
      if (item.superseded && !$("show-superseded").checked) return;
      if (!showAnswered && verdictOf(item.id, item.verdict)) return;
      var group = item.mission + (item.group ? " · " + item.group : "");
      if (group !== lastGroup) { root.appendChild(el("h2", { class: "group", text: group })); lastGroup = group; }
      root.appendChild(itemCard(item));
      shown++;
    });
    if (!shown) root.appendChild(el("p", { class: "empty", text: state.items.length ? "Everything here has an answer." : "Nothing is waiting." }));
  }

  function entranceLabel(entrance) {
    var verdict = verdictOf(trackId + "/" + entrance.id, entrance.verdict);
    return "#" + entrance.number + " " + clock(entrance.seconds) + (verdict && verdict.name ? " " + verdict.name : "");
  }
  function entranceCard(track, entrance, index) {
    var target = trackId + "/" + entrance.id, base = "queue-data/entrances/" + trackId + "/";
    var verdict = verdictOf(target, entrance.verdict);
    var card = el("article", { class: "card" + (verdict ? " answered" : ""), "data-entrance": entrance.id, id: "entrance-" + entrance.id });
    card.appendChild(el("div", { class: "meta" }, [
      el("span", { class: "chip", text: "#" + entrance.number }), el("span", { text: clock(entrance.seconds) }),
      entrance.bar ? el("span", { text: "bar " + entrance.bar }) : null,
      el("span", { text: entrance.bands.join(", ") }), el("span", { text: "strength " + entrance.strength }),
      entrance.folded ? el("span", { text: "+" + entrance.folded + " later notes folded in" }) : null
    ]));
    card.appendChild(el("p", { class: "q", text: "Does a new sound enter at " + clock(entrance.seconds) + "?" }));
    card.appendChild(player("", { label: "The moment in the mix", src: entrance.clip }, base));
    if (entrance.band_clip) card.appendChild(player("", { label: "Only the new part of the spectrum (" + entrance.bands.join(", ") + ")", src: entrance.band_clip }, base));
    var name = el("input", { class: "name", type: "text", placeholder: "name (optional), for example shaker", "aria-label": "name for entrance " + entrance.number });
    name.value = verdict && verdict.name || "";
    var note = el("textarea", { class: "note", rows: "1", placeholder: "note (optional)", "aria-label": "note for entrance " + entrance.number });
    note.value = verdict && verdict.note || "";
    var stateNode = el("p", { class: "state" });
    showState(stateNode, verdict);
    var earlier = el("select", { "aria-label": "which earlier entrance" });
    track.entrances.slice(0, index).forEach(function (other) {
      earlier.appendChild(el("option", { value: other.id, text: entranceLabel(other) }));
    });
    if (verdict && verdict.same_as) earlier.value = verdict.same_as;
    var buttons = el("div", { class: "answers" });
    var current = verdict && verdict.verdict;
    function answer(value) {
      current = value;
      Array.prototype.forEach.call(buttons.querySelectorAll("button"), function (b) { b.setAttribute("aria-pressed", String(b.value === value)); });
      var payload = { target: target, verdict: value, name: name.value, note: note.value };
      if (value === "same-as") payload.same_as = earlier.value;
      send(payload, stateNode).then(function (saved) {
        if (!saved.unsent) entrance.verdict = saved;
        card.classList.add("answered");
        showState(stateNode, saved);
        renderTimeline(track);
        count();
      });
    }
    [["new", "New instrument"], ["same-as", "Same as an earlier one"], ["not-new", "Not new"]].forEach(function (pair) {
      if (pair[0] === "same-as" && !index) return;
      var button = el("button", { type: "button", value: pair[0], "aria-pressed": String(current === pair[0]), text: pair[1] });
      button.addEventListener("click", function () { answer(pair[0]); });
      buttons.appendChild(button);
      if (pair[0] === "same-as") buttons.appendChild(earlier);
    });
    earlier.addEventListener("change", function () { if (current === "same-as") answer(current); });
    name.addEventListener("change", function () { if (current) answer(current); });
    note.addEventListener("change", function () { if (current) answer(current); });
    card.appendChild(buttons);
    card.appendChild(name);
    card.appendChild(note);
    card.appendChild(stateNode);
    return card;
  }
  function renderTimeline(track) {
    var line = $("timeline");
    line.textContent = "";
    track.entrances.forEach(function (entrance, index) {
      var verdict = verdictOf(trackId + "/" + entrance.id, entrance.verdict);
      var kind = verdict ? (verdict.verdict === "new" ? " new" : " not") : "";
      var flag = el("button", { type: "button", class: "flag" + (index % 2 ? " odd" : "") + kind, text: String(entrance.number),
        title: clock(entrance.seconds), "aria-label": "entrance " + entrance.number + " at " + clock(entrance.seconds) });
      flag.style.left = (100 * entrance.seconds / track.duration) + "%";
      flag.addEventListener("click", function () {
        var card = $("entrance-" + entrance.id), whole = $("whole");
        whole.currentTime = Math.max(0, entrance.seconds - 0.5);
        if (card && card.scrollIntoView) card.scrollIntoView({ behavior: "smooth", block: "center" });
      });
      line.appendChild(flag);
    });
    line.appendChild(el("div", { class: "head", id: "head" }));
  }
  function renderEntrances() {
    var select = $("track"), ids = Object.keys(state.entrances), root = $("entrances");
    select.textContent = "";
    ids.forEach(function (id) { select.appendChild(el("option", { value: id, text: id })); });
    if (ids.indexOf(trackId) < 0) trackId = ids[0] || null;
    root.textContent = "";
    $("timeline").textContent = "";
    if (!trackId) { root.appendChild(el("p", { class: "empty", text: "No track has entrance marks yet." })); $("whole").hidden = true; return; }
    select.value = trackId;
    var track = state.entrances[trackId];
    $("whole").hidden = !track.audio;
    if (track.audio) $("whole").setAttribute("src", "queue-data/entrances/" + trackId + "/" + track.audio);
    renderTimeline(track);
    track.entrances.forEach(function (entrance, index) { root.appendChild(entranceCard(track, entrance, index)); });
  }

  function count() {
    var live = state.items.filter(function (item) { return !item.superseded; });
    var waiting = live.filter(function (item) { return !verdictOf(item.id, item.verdict); }).length;
    var old = state.items.length - live.length;
    $("count").textContent = waiting + " waiting, " + (live.length - waiting) + " answered" + (old ? ", " + old + " superseded" : "");
    var track = trackId && state.entrances[trackId];
    if (track) {
      var done = track.entrances.filter(function (e) { return verdictOf(trackId + "/" + e.id, e.verdict); }).length;
      var fresh = track.entrances.filter(function (e) { var v = verdictOf(trackId + "/" + e.id, e.verdict); return v && v.verdict === "new"; }).length;
      $("entrance-count").textContent = done + " of " + track.entrances.length + " answered, " + fresh + " new instruments";
    } else $("entrance-count").textContent = "";
  }
  function copyText() {
    var lines = ["Listening queue verdicts"];
    state.items.forEach(function (item) {
      var v = verdictOf(item.id, item.verdict);
      if (item.superseded && !v) return;
      lines.push((item.superseded ? "(superseded) " : "") + item.mission + " " + item.id + ": " + (v ? v.verdict : "no answer (default " + item.default + ")") +
        (v && v.note ? " | " + v.note.replace(/\s+/g, " ") : ""));
    });
    Object.keys(state.entrances).forEach(function (id) {
      state.entrances[id].entrances.forEach(function (entrance) {
        var v = verdictOf(id + "/" + entrance.id, entrance.verdict);
        var said = !v ? "no answer" : v.verdict === "new" ? "new instrument" : v.verdict === "not-new" ? "not new" : "same as " + v.same_as;
        lines.push(id + " entrance " + entrance.id + " at " + clock(entrance.seconds) + ": " + said +
          (v && v.name ? ", named \"" + v.name + "\"" : "") + (v && v.note ? " | " + v.note.replace(/\s+/g, " ") : ""));
      });
    });
    return lines.join("\n");
  }
  function show(next) {
    view = next;
    $("view-queue").hidden = view !== "queue";
    $("view-entrances").hidden = view !== "entrances";
    $("tab-queue").setAttribute("aria-pressed", String(view === "queue"));
    $("tab-entrances").setAttribute("aria-pressed", String(view === "entrances"));
    if (location.hash !== "#" + view) { try { history.replaceState(null, "", "#" + view); } catch (e) {} }
  }
  function load() {
    return fetch("api/queue").then(function (response) {
      if (!response.ok) throw new Error("status " + response.status);
      return response.json();
    }).then(function (body) {
      state = body;
      renderItems();
      renderEntrances();
      count();
    }, function () {
      $("items").textContent = "";
      $("items").appendChild(el("p", { class: "empty", text: "The queue server is not answering. Start tools/queue_server.py." }));
    });
  }

  $("tab-queue").addEventListener("click", function () { show("queue"); });
  $("tab-entrances").addEventListener("click", function () { show("entrances"); });
  $("show-answered").addEventListener("change", renderItems);
  $("show-superseded").addEventListener("change", renderItems);
  $("track").addEventListener("change", function () { trackId = this.value; renderEntrances(); count(); });
  $("whole").addEventListener("timeupdate", function () {
    var head = $("head"), track = trackId && state.entrances[trackId];
    if (head && track) head.style.left = (100 * this.currentTime / track.duration) + "%";
  });
  document.addEventListener("play", function (event) {
    Array.prototype.forEach.call(document.querySelectorAll("audio"), function (audio) { if (audio !== event.target) audio.pause(); });
  }, true);
  $("copy").addEventListener("click", function () {
    var out = $("out"), button = this, ok = false;
    out.hidden = false; out.value = copyText(); out.focus(); out.select();
    try { ok = document.execCommand("copy"); } catch (e) {}
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(out.value);
    button.textContent = ok ? "Copied" : "Select and copy the text above";
    setTimeout(function () { button.textContent = "Copy all"; }, 2500);
  });
  show(location.hash === "#entrances" ? "entrances" : "queue");
  window.listeningQueue = { ready: load() };
})();
