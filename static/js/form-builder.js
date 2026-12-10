/* Registration form builder (control room › Event › Registration tab).
   Works like Google Forms: a header card, then question cards; click a card to edit it, the
   floating toolbar adds questions after the one being edited, cards can be dragged or moved
   with the arrows. English and Bangla are edited with the language switch. The whole form is
   kept as JSON in a hidden textarea; the server checks it again (apps/registrations/schema.py). */
(function () {
  "use strict";

  const CHOICE = ["multiple_choice", "checkboxes", "dropdown"];
  const SVG = {
    plus: "M12 5v14M5 12h14",
    title: "M5 6h14M12 6v13M9 19h6",
    spark: "M12 3l1.9 5.6L19.5 10l-5.6 1.9L12 17.5l-1.9-5.6L4.5 10l5.6-1.4z",
    copy: "M9 9h10v10H9zM5 15V5h10",
    trash: "M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3",
    up: "M12 19V5M6 11l6-6 6 6",
    down: "M12 5v14M6 13l6 6 6-6",
    x: "M6 6l12 12M18 6L6 18",
    drag: "M9 6h.01M15 6h.01M9 12h.01M15 12h.01M9 18h.01M15 18h.01",
    lock: "M7 11V8a5 5 0 0 1 10 0v3M5 11h14v10H5z",
    calendar: "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4",
    clock: "M12 7v5l3 2M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z",
    upload: "M12 16V4M7 9l5-5 5 5M5 20h14",
    open: "M14 4h6v6M20 4l-9 9M19 14v6H4V5h6",
    chev: "M6 9l6 6 6-6",
  };

  function icon(name, cls) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("class", "fb-icon " + (cls || ""));
    const path = document.createElementNS(ns, "path");
    path.setAttribute("d", SVG[name]);
    svg.appendChild(path);
    return svg;
  }

  function h(tag, attrs, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "class") el.className = v;
      else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else if (k === "text") el.textContent = v;
      else if (v === true) el.setAttribute(k, "");
      else el.setAttribute(k, v);
    }
    for (const kid of kids.flat()) {
      if (kid === null || kid === undefined || kid === false) continue;
      el.appendChild(typeof kid === "string" ? document.createTextNode(kid) : kid);
    }
    return el;
  }

  function uid(prefix) {
    const bytes = new Uint8Array(4);
    (window.crypto || window.msCrypto).getRandomValues(bytes);
    return prefix + "_" + Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
  }

  const pair = (v) => ({ en: (v && v.en) || (typeof v === "string" ? v : ""), bn: (v && v.bn) || "" });
  const clone = (v) => JSON.parse(JSON.stringify(v));

  class Builder {
    constructor(root) {
      this.root = root;
      this.input = document.getElementById(root.dataset.input);
      this.cfg = JSON.parse(document.getElementById(root.dataset.config).textContent);
      this.t = this.cfg.i18n;
      let data = {};
      try { data = JSON.parse(this.input.value || "{}") || {}; } catch (_) { data = {}; }
      this.form = {
        title: pair(data.title),
        description: pair(data.description),
        questions: (data.questions || []).map((q) => this.complete(q)),
      };
      this.lang = "en";
      this.active = null; // id of the card being edited, or "head"
      this.build();
      this.render();
      this.watchKind();
    }

    /* Every key the builder edits, so switching a question's type never loses what was typed. */
    complete(q) {
      q = Object.assign({}, q);
      q.id = q.id || uid("q");
      q.type = q.type || "short_text";
      q.label = pair(q.label);
      q.help = pair(q.help);
      q.required = !!q.required;
      q.for_options = (q.for_options || []).map(Number);
      q.options = (q.options || []).map((o) => ({ id: o.id || uid("o"), label: pair(o.label) }));
      q.other = !!q.other;
      q.validation = q.validation || "";
      const s = q.scale || {};
      q.scale = { min: s.min === 0 ? 0 : 1, max: s.max || 5, min_label: pair(s.min_label), max_label: pair(s.max_label) };
      const f = q.file || {};
      q.file = { kinds: f.kinds && f.kinds.length ? f.kinds.slice() : ["image", "pdf"], max_mb: f.max_mb || 5 };
      return q;
    }

    /* Only the keys that matter for each type go back to the server. */
    serialize() {
      return {
        version: 1,
        title: this.form.title,
        description: this.form.description,
        questions: this.form.questions.map((q) => {
          const out = { id: q.id, type: q.type, label: q.label, help: q.help, for_options: q.for_options };
          if (q.type !== "section") out.required = q.required;
          if (CHOICE.includes(q.type)) {
            out.options = q.options.filter((o) => o.label.en.trim() || o.label.bn.trim());
            if (q.type !== "dropdown") out.other = q.other;
          }
          if (q.type === "short_text") out.validation = q.validation;
          if (q.type === "linear_scale") out.scale = q.scale;
          if (q.type === "file") out.file = q.file;
          return out;
        }),
      };
    }

    save() {
      this.input.value = JSON.stringify(this.serialize());
      this.input.dispatchEvent(new Event("change", { bubbles: true }));
      this.updateCount();
    }

    // --- page frame ----------------------------------------------------------------------
    build() {
      const t = this.t;
      this.offNote = h("div", { class: "fb-off", role: "note" },
        h("p", { text: t.off }),
        h("button", { type: "button", class: "fb-btn fb-btn-primary", onclick: () => this.switchOn() }, t.switch_on));
      this.count = h("span", { class: "fb-count" });
      this.langButtons = ["en", "bn"].map((code) =>
        h("button", { type: "button", class: "fb-seg", "aria-pressed": "false", onclick: () => this.setLang(code) },
          code === "en" ? t.editing_en : t.editing_bn));
      this.bnNote = h("p", { class: "fb-bn-note", hidden: true, text: t.bn_note });
      const preview = this.cfg.preview
        ? h("a", { class: "fb-btn", href: this.cfg.preview, target: "_blank", rel: "noopener", title: t.preview_note },
          icon("open"), t.preview)
        : null;
      const bar = h("div", { class: "fb-bar" },
        h("div", { class: "fb-segs", role: "group" }, this.langButtons), this.count, h("span", { class: "fb-grow" }), preview);
      this.list = h("div", { class: "fb-list" });
      this.tools = h("div", { class: "fb-tools", role: "toolbar", "aria-label": t.add_question },
        this.toolButton("plus", t.add_question, () => this.add({ type: "multiple_choice", options: [{ label: { en: t.option + " 1" } }] })),
        this.toolButton("title", t.add_title, () => this.add({ type: "section" })),
        this.presetMenu());
      this.toast = h("div", { class: "fb-toast", role: "status", hidden: true });
      this.root.append(this.offNote, bar, this.bnNote, h("div", { class: "fb-main" }, this.list, this.tools), this.toast);
      this.setLang("en", true);
    }

    toolButton(name, label, onclick) {
      return h("button", { type: "button", class: "fb-tool", title: label, "aria-label": label, onclick }, icon(name));
    }

    presetMenu() {
      const t = this.t;
      const menu = h("details", { class: "fb-menu fb-menu-tools" },
        h("summary", { class: "fb-tool", title: t.common, "aria-label": t.common }, icon("spark")),
        h("div", { class: "fb-menu-panel" },
          h("p", { class: "fb-menu-title", text: t.common }),
          this.cfg.presets.map((p) => h("button", {
            type: "button", class: "fb-menu-item",
            onclick: () => { menu.open = false; this.add(clone(p)); },
          }, p.label[this.lang] || p.label.en))));
      this.presetDetails = menu;
      return menu;
    }

    setLang(code, quiet) {
      this.lang = code;
      this.langButtons.forEach((b, i) => b.setAttribute("aria-pressed", String(["en", "bn"][i] === code)));
      this.bnNote.hidden = code !== "bn";
      this.root.classList.toggle("fb-is-bn", code === "bn");
      if (!quiet) this.render();
    }

    watchKind() {
      this.kindInputs = Array.from(document.querySelectorAll('input[name="kind"]'));
      const sync = () => {
        const picked = this.kindInputs.find((i) => i.checked);
        const off = this.kindInputs.length && picked && picked.value !== "registration";
        this.root.classList.toggle("fb-is-off", !!off);
      };
      this.kindInputs.forEach((i) => i.addEventListener("change", sync));
      sync();
    }

    switchOn() {
      const reg = this.kindInputs.find((i) => i.value === "registration");
      if (reg) { reg.checked = true; reg.dispatchEvent(new Event("change", { bubbles: true })); }
    }

    updateCount() {
      const n = this.form.questions.filter((q) => q.type !== "section").length;
      this.count.textContent = n === 1 ? this.t.questions_one : this.t.questions_many.replace("%s", n);
    }

    // --- editing helpers -----------------------------------------------------------------
    /* A text box bound to obj[key][language]; in Bangla mode the English text is the placeholder. */
    textInput(obj, key, placeholder, opts) {
      opts = opts || {};
      const lang = this.lang;
      const el = h(opts.multiline ? "textarea" : "input", {
        class: "fb-input " + (opts.cls || ""),
        type: opts.multiline ? null : "text",
        rows: opts.multiline ? 1 : null,
        value: opts.multiline ? null : obj[key][lang],
        placeholder: (lang === "bn" && obj[key].en) || placeholder,
        "aria-label": opts.label || placeholder,
        maxlength: opts.max || 300,
        lang: lang,
        "data-focus": opts.focus || null,
      });
      if (opts.multiline) { el.value = obj[key][lang]; requestAnimationFrame(() => this.grow(el)); }
      el.addEventListener("input", () => {
        obj[key][lang] = el.value;
        if (opts.multiline) this.grow(el);
        if (opts.onchange) opts.onchange();
        this.save();
      });
      return el;
    }

    grow(el) { el.style.height = "auto"; el.style.height = el.scrollHeight + "px"; }

    find(id) { return this.form.questions.findIndex((q) => q.id === id); }

    add(seed) {
      const q = this.complete(Object.assign({ type: "short_text" }, seed || {}));
      const at = this.active && this.active !== "head" ? this.find(this.active) + 1 : this.form.questions.length;
      this.form.questions.splice(at, 0, q);
      this.active = q.id;
      this.focusNext = `[data-q="${q.id}"] [data-focus="label"]`;
      this.save();
      this.render(true);
    }

    move(id, by) {
      const i = this.find(id), j = i + by;
      if (i < 0 || j < 0 || j >= this.form.questions.length) return;
      const list = this.form.questions;
      [list[i], list[j]] = [list[j], list[i]];
      this.save();
      this.render(true);
    }

    duplicate(id) {
      const i = this.find(id);
      const copy = clone(this.form.questions[i]);
      copy.id = uid("q");
      copy.options = copy.options.map((o) => Object.assign(o, { id: uid("o") }));
      this.form.questions.splice(i + 1, 0, copy);
      this.active = copy.id;
      this.save();
      this.render(true);
    }

    remove(id) {
      const i = this.find(id);
      const [gone] = this.form.questions.splice(i, 1);
      this.active = this.form.questions[Math.max(0, i - 1)] ? this.form.questions[Math.max(0, i - 1)].id : null;
      this.save();
      this.render();
      this.showToast(this.t.deleted, () => {
        this.form.questions.splice(i, 0, gone);
        this.active = gone.id;
        this.save();
        this.render(true);
      });
    }

    showToast(text, undo) {
      clearTimeout(this.toastTimer);
      this.toast.replaceChildren(h("span", { text }),
        h("button", { type: "button", class: "fb-link", onclick: () => { this.toast.hidden = true; undo(); } }, this.t.undo));
      this.toast.hidden = false;
      this.toastTimer = setTimeout(() => { this.toast.hidden = true; }, 7000);
    }

    activate(id) {
      if (this.active === id) return;
      this.active = id;
      this.focusNext = `[data-q="${id}"] [data-focus="label"]`;
      this.render();
    }

    problem(q) {
      if (q.type === "section") return "";
      if (!q.label.en.trim() && !q.label.bn.trim()) return this.t.needs_text;
      if (CHOICE.includes(q.type) && !q.options.some((o) => o.label.en.trim() || o.label.bn.trim())) return this.t.needs_options;
      return "";
    }

    // --- rendering -----------------------------------------------------------------------
    render(scroll) {
      const cards = [this.headCard(), this.lockedCard()];
      if (!this.form.questions.length) cards.push(this.emptyCard());
      this.form.questions.forEach((q, i) => cards.push(this.active === q.id ? this.editCard(q, i) : this.viewCard(q)));
      this.list.replaceChildren(...cards);
      this.updateCount();
      if (this.presetDetails) {
        this.presetDetails.querySelectorAll(".fb-menu-item").forEach((b, i) => {
          const p = this.cfg.presets[i];
          b.textContent = p.label[this.lang] || p.label.en;
        });
      }
      const target = this.focusNext && this.list.querySelector(this.focusNext);
      this.focusNext = null;
      if (target) target.focus({ preventScroll: !scroll });
      const card = this.active && this.list.querySelector(`[data-q="${this.active}"]`);
      if (card) {
        this.positionTools(card);
        if (scroll) card.scrollIntoView({ block: "nearest", behavior: "smooth" });
      } else this.positionTools(null);
    }

    /* The toolbar floats beside the card being edited, as in Google Forms (wide screens only). */
    positionTools(card) {
      if (!card || window.innerWidth < 1100) { this.tools.style.transform = ""; return; }
      const top = card.offsetTop - this.list.offsetTop;
      this.tools.style.transform = `translateY(${Math.max(0, top)}px)`;
    }

    headCard() {
      const t = this.t, active = this.active === "head";
      return h("div", {
        class: "fb-card fb-head" + (active ? " is-active" : ""),
        onfocusin: (e) => this.focusHead(e.currentTarget),
      },
      this.textInput(this.form, "title", t.title_placeholder, { cls: "fb-title", label: t.form_title, max: 200 }),
      this.textInput(this.form, "description", t.form_description, { multiline: true, cls: "fb-desc", label: t.form_description, max: 2000 }));
    }

    /* Editing the title: the question being edited folds back into its preview, without
       rebuilding the header (which would lose the cursor). */
    focusHead(head) {
      if (this.active === "head") return;
      const before = this.active;
      this.active = "head";
      head.classList.add("is-active");
      const card = before && this.list.querySelector(`[data-q="${before}"]`);
      const i = before ? this.find(before) : -1;
      if (card && i >= 0) card.replaceWith(this.viewCard(this.form.questions[i]));
      this.positionTools(head);
    }

    lockedCard() {
      const t = this.t;
      return h("div", { class: "fb-card fb-locked" },
        h("p", { class: "fb-locked-title" }, icon("lock"), t.always_asked),
        h("div", { class: "fb-chips" }, [t.name, t.phone, t.email].map((x) => h("span", { class: "fb-chip", text: x + " *" }))),
        h("p", { class: "fb-hint", text: t.always_note }));
    }

    emptyCard() {
      const t = this.t;
      return h("div", { class: "fb-card fb-empty" },
        h("p", { text: t.empty }),
        h("div", { class: "fb-chips" },
          h("button", { type: "button", class: "fb-btn fb-btn-primary", onclick: () => this.add({ type: "short_text" }) }, icon("plus"), t.add_question),
          this.cfg.presets.slice(0, 5).map((p) => h("button", { type: "button", class: "fb-btn", onclick: () => this.add(clone(p)) },
            p.label[this.lang] || p.label.en))));
    }

    forOptionsText(q) {
      if (!q.for_options.length) return "";
      const names = this.cfg.options.filter((o) => q.for_options.includes(o.id)).map((o) => o.name);
      return names.length ? this.t.only_for.replace("%s", names.join(", ")) : "";
    }

    /* A card not being edited: looks like the question will look to people. */
    viewCard(q) {
      const t = this.t, label = q.label[this.lang] || q.label.en || q.label.bn;
      const help = q.help[this.lang] || q.help.en || q.help.bn;
      const issue = this.problem(q);
      const card = h("div", {
        class: "fb-card fb-q" + (q.type === "section" ? " fb-section" : "") + (issue ? " has-problem" : ""),
        "data-q": q.id, tabindex: "0", role: "button",
        onclick: () => this.activate(q.id),
        onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); this.activate(q.id); } },
      },
      this.dragHandle(q),
      h("p", { class: q.type === "section" ? "fb-view-section" : "fb-view-label" },
        label || (q.type === "section" ? t.section_title : t.untitled),
        q.required && q.type !== "section" ? h("span", { class: "fb-req", text: " *" }) : null),
      help ? h("p", { class: "fb-view-help", text: help }) : null,
      this.preview(q),
      this.forOptionsText(q) ? h("p", { class: "fb-only", text: this.forOptionsText(q) }) : null,
      issue ? h("p", { class: "fb-issue", text: issue }) : null);
      this.dragTarget(card, q);
      return card;
    }

    preview(q) {
      const t = this.t;
      const optLabel = (o, i) => o.label[this.lang] || o.label.en || o.label.bn || `${t.option} ${i + 1}`;
      switch (q.type) {
        case "short_text": return h("p", { class: "fb-line", text: t.short_answer });
        case "paragraph": return h("p", { class: "fb-line fb-line-long", text: t.long_answer });
        case "date": return h("p", { class: "fb-line" }, icon("calendar"), t.day_month_year);
        case "time": return h("p", { class: "fb-line" }, icon("clock"), t.time_hint);
        case "file": return h("p", { class: "fb-filebtn" }, icon("upload"), t.add_file);
        case "linear_scale": {
          const nums = [];
          for (let n = q.scale.min; n <= q.scale.max; n++) nums.push(h("span", { class: "fb-dot-n" }, String(n), h("i", { class: "fb-dot" })));
          return h("div", { class: "fb-scale" }, h("span", { class: "fb-scale-l", text: q.scale.min_label[this.lang] || q.scale.min_label.en }),
            nums, h("span", { class: "fb-scale-l", text: q.scale.max_label[this.lang] || q.scale.max_label.en }));
        }
        case "section": return null;
        default: {
          const mark = q.type === "checkboxes" ? "fb-mark fb-mark-box" : q.type === "dropdown" ? "fb-mark fb-mark-num" : "fb-mark";
          const rows = q.options.map((o, i) => h("li", null, h("span", { class: mark, text: q.type === "dropdown" ? `${i + 1}.` : "" }), optLabel(o, i)));
          if (q.other && q.type !== "dropdown") rows.push(h("li", null, h("span", { class: mark }), t.other));
          return h("ul", { class: "fb-opts-view" }, rows);
        }
      }
    }

    dragHandle(q) {
      const arm = (e) => {
        const card = e.currentTarget.closest(".fb-card");
        card.draggable = true; // only while the handle is held, so text in the card stays selectable
        document.addEventListener("mouseup", () => { card.draggable = false; }, { once: true });
      };
      return h("span", { class: "fb-drag", title: this.t.drag, "aria-hidden": "true", onmousedown: arm }, icon("drag"));
    }

    dragTarget(card, q) {
      card.addEventListener("dragstart", (e) => {
        this.dragging = q.id;
        card.classList.add("is-dragging");
        e.dataTransfer.effectAllowed = "move";
        try { e.dataTransfer.setData("text/plain", q.id); } catch (_) { /* old browsers */ }
      });
      card.addEventListener("dragend", () => {
        card.draggable = false;
        this.dragging = null;
        this.list.querySelectorAll(".is-over-top,.is-over-bottom,.is-dragging").forEach((el) => el.classList.remove("is-over-top", "is-over-bottom", "is-dragging"));
      });
      card.addEventListener("dragover", (e) => {
        if (!this.dragging || this.dragging === q.id) return;
        e.preventDefault();
        const r = card.getBoundingClientRect(), top = e.clientY < r.top + r.height / 2;
        card.classList.toggle("is-over-top", top);
        card.classList.toggle("is-over-bottom", !top);
      });
      card.addEventListener("dragleave", () => card.classList.remove("is-over-top", "is-over-bottom"));
      card.addEventListener("drop", (e) => {
        if (!this.dragging || this.dragging === q.id) return;
        e.preventDefault();
        const r = card.getBoundingClientRect(), below = e.clientY >= r.top + r.height / 2;
        const list = this.form.questions;
        const [moved] = list.splice(this.find(this.dragging), 1);
        list.splice(this.find(q.id) + (below ? 1 : 0), 0, moved);
        this.active = moved.id;
        this.dragging = null;
        this.save();
        this.render();
      });
    }

    /* The card being edited. */
    editCard(q, index) {
      const t = this.t;
      const typeSelect = h("select", { class: "fb-select fb-type", "aria-label": t.question },
        this.cfg.types.map((ty) => h("option", { value: ty.value, selected: ty.value === q.type }, ty.label)));
      typeSelect.addEventListener("change", () => {
        q.type = typeSelect.value;
        if (CHOICE.includes(q.type) && !q.options.length) q.options.push({ id: uid("o"), label: { en: t.option + " 1", bn: "" } });
        this.save();
        this.render();
      });
      const isSection = q.type === "section";
      const issue = this.problem(q);
      const card = h("div", { class: "fb-card fb-q is-active" + (isSection ? " fb-section" : "") + (issue ? " has-problem" : ""), "data-q": q.id },
        this.dragHandle(q),
        h("div", { class: "fb-row fb-row-top" }, this.labelInput(q, isSection), typeSelect),
        this.textInput(q, "help", t.description, { multiline: true, cls: "fb-help", label: t.description, max: 1000 }),
        this.body(q),
        issue ? h("p", { class: "fb-issue", text: issue }) : null,
        this.footer(q, index));
      this.dragTarget(card, q);
      return card;
    }

    labelInput(q, isSection) {
      const t = this.t;
      const el = this.textInput(q, "label", isSection ? t.section_title : t.question,
        { cls: "fb-label", label: t.question, focus: "label", onchange: () => this.refreshIssue(q) });
      return el;
    }

    refreshIssue(q) {
      const card = this.list.querySelector(`[data-q="${q.id}"]`);
      if (!card) return;
      const issue = this.problem(q);
      card.classList.toggle("has-problem", !!issue);
      const p = card.querySelector(".fb-issue");
      if (p && !issue) p.remove();
    }

    body(q) {
      const t = this.t;
      if (CHOICE.includes(q.type)) return this.optionsEditor(q);
      if (q.type === "short_text") {
        const sel = h("select", { class: "fb-select", "aria-label": t.validation },
          this.cfg.validations.map((v) => h("option", { value: v.value, selected: v.value === q.validation }, v.label)));
        sel.addEventListener("change", () => { q.validation = sel.value; this.save(); });
        return h("div", null, h("p", { class: "fb-line", text: t.short_answer }),
          h("label", { class: "fb-inline" }, h("span", { text: t.validation }), sel));
      }
      if (q.type === "paragraph") return h("p", { class: "fb-line fb-line-long", text: t.long_answer });
      if (q.type === "date") return h("p", { class: "fb-line" }, icon("calendar"), t.day_month_year);
      if (q.type === "time") return h("p", { class: "fb-line" }, icon("clock"), t.time_hint);
      if (q.type === "linear_scale") return this.scaleEditor(q);
      if (q.type === "file") return this.fileEditor(q);
      return null;
    }

    optionsEditor(q) {
      const t = this.t;
      const mark = q.type === "checkboxes" ? "fb-mark fb-mark-box" : q.type === "dropdown" ? "fb-mark fb-mark-num" : "fb-mark";
      const rows = q.options.map((o, i) => {
        const input = this.textInput(o, "label", `${t.option} ${i + 1}`, { cls: "fb-opt", label: `${t.option} ${i + 1}`, max: 200, focus: `opt-${o.id}`, onchange: () => this.refreshIssue(q) });
        input.addEventListener("keydown", (e) => {
          if (e.key === "Enter") { e.preventDefault(); this.addOption(q, i + 1); }
          if (e.key === "Backspace" && !input.value && q.options.length > 1) { e.preventDefault(); this.removeOption(q, i, true); }
        });
        input.addEventListener("paste", (e) => {
          const text = (e.clipboardData || window.clipboardData).getData("text");
          const lines = text.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
          if (lines.length < 2) return;
          e.preventDefault(); // pasting a list makes one option per line, as in Google Forms
          o.label[this.lang] = lines[0];
          const more = lines.slice(1).map((l) => ({ id: uid("o"), label: this.lang === "bn" ? { en: "", bn: l } : { en: l, bn: "" } }));
          q.options.splice(i + 1, 0, ...more);
          this.save();
          this.render();
        });
        return h("li", { class: "fb-opt-row" },
          h("span", { class: mark, text: q.type === "dropdown" ? `${i + 1}.` : "" }), input,
          q.options.length > 1 ? h("button", { type: "button", class: "fb-icon-btn", title: t.remove, "aria-label": t.remove, onclick: () => this.removeOption(q, i) }, icon("x")) : null);
      });
      if (q.other && q.type !== "dropdown") {
        rows.push(h("li", { class: "fb-opt-row" }, h("span", { class: mark }), h("span", { class: "fb-other", text: t.other }),
          h("button", { type: "button", class: "fb-icon-btn", title: t.remove, "aria-label": t.remove, onclick: () => { q.other = false; this.save(); this.render(); } }, icon("x"))));
      }
      rows.push(h("li", { class: "fb-opt-row fb-opt-add" }, h("span", { class: mark, text: q.type === "dropdown" ? `${q.options.length + 1}.` : "" }),
        h("button", { type: "button", class: "fb-link", onclick: () => this.addOption(q, q.options.length) }, t.add_option),
        !q.other && q.type !== "dropdown" ? h("span", { class: "fb-muted" }, " " + t.or + " ",
          h("button", { type: "button", class: "fb-link fb-link-accent", onclick: () => { q.other = true; this.save(); this.render(); } }, t.add_other)) : null));
      return h("ul", { class: "fb-opts" }, rows);
    }

    addOption(q, at) {
      const o = { id: uid("o"), label: { en: "", bn: "" } };
      q.options.splice(at, 0, o);
      this.focusNext = `[data-focus="opt-${o.id}"]`;
      this.save();
      this.render();
    }

    removeOption(q, i, focusPrevious) {
      q.options.splice(i, 1);
      const prev = q.options[Math.max(0, i - 1)];
      if (focusPrevious && prev) this.focusNext = `[data-focus="opt-${prev.id}"]`;
      this.save();
      this.render();
    }

    scaleEditor(q) {
      const t = this.t;
      const lo = h("select", { class: "fb-select", "aria-label": "min" }, [0, 1].map((n) => h("option", { value: n, selected: q.scale.min === n }, String(n))));
      const hi = h("select", { class: "fb-select", "aria-label": "max" }, [2, 3, 4, 5, 6, 7, 8, 9, 10].map((n) => h("option", { value: n, selected: q.scale.max === n }, String(n))));
      lo.addEventListener("change", () => { q.scale.min = Number(lo.value); this.save(); this.render(); });
      hi.addEventListener("change", () => { q.scale.max = Number(hi.value); this.save(); this.render(); });
      return h("div", { class: "fb-scale-edit" },
        h("div", { class: "fb-inline" }, lo, h("span", { text: t.scale_to }), hi),
        h("label", { class: "fb-inline" }, h("span", { class: "fb-scale-n", text: String(q.scale.min) }),
          this.textInput(q.scale, "min_label", t.label_optional, { cls: "fb-opt", label: t.label_optional, max: 60 })),
        h("label", { class: "fb-inline" }, h("span", { class: "fb-scale-n", text: String(q.scale.max) }),
          this.textInput(q.scale, "max_label", t.label_optional, { cls: "fb-opt", label: t.label_optional, max: 60 })));
    }

    fileEditor(q) {
      const t = this.t;
      const kind = (key, label) => {
        const box = h("input", { type: "checkbox", checked: q.file.kinds.includes(key) });
        box.addEventListener("change", () => {
          const kinds = new Set(q.file.kinds);
          box.checked ? kinds.add(key) : kinds.delete(key);
          if (!kinds.size) { box.checked = true; return; } // at least one kind
          q.file.kinds = ["image", "pdf"].filter((k) => kinds.has(k));
          this.save();
        });
        return h("label", { class: "fb-check" }, box, h("span", { text: label }));
      };
      const size = h("select", { class: "fb-select", "aria-label": t.max_size }, this.cfg.sizes.map((n) => h("option", { value: n, selected: q.file.max_mb === n }, n + " MB")));
      size.addEventListener("change", () => { q.file.max_mb = Number(size.value); this.save(); });
      return h("div", { class: "fb-file-edit" },
        h("div", { class: "fb-inline" }, h("span", { text: t.allow }), kind("image", t.images), kind("pdf", t.pdf)),
        h("label", { class: "fb-inline" }, h("span", { text: t.max_size }), size));
    }

    footer(q, index) {
      const t = this.t, last = this.form.questions.length - 1;
      const btn = (name, label, onclick, disabled) => h("button", { type: "button", class: "fb-icon-btn", title: label, "aria-label": label, onclick, disabled: !!disabled }, icon(name));
      const parts = [this.audience(q), h("span", { class: "fb-grow" }),
        btn("up", t.move_up, () => this.move(q.id, -1), index === 0),
        btn("down", t.move_down, () => this.move(q.id, 1), index === last),
        btn("copy", t.duplicate, () => this.duplicate(q.id)),
        btn("trash", t.delete, () => this.remove(q.id))];
      if (q.type !== "section") {
        const box = h("input", { type: "checkbox", checked: q.required });
        box.addEventListener("change", () => { q.required = box.checked; this.save(); });
        parts.push(h("span", { class: "fb-divider" }), h("label", { class: "fb-switch" }, h("span", { text: t.required }), box, h("i", { "aria-hidden": "true" })));
      }
      return h("div", { class: "fb-foot" }, parts);
    }

    /* "Ask: Everyone / only people who chose these options". */
    audience(q) {
      const t = this.t, opts = this.cfg.options;
      if (!opts.length) return h("span", { class: "fb-muted fb-small", text: t.save_first });
      if (opts.length < 2 && !q.for_options.length) return null;
      const label = () => (q.for_options.length ? this.forOptionsText(q) : `${t.ask}: ${t.everyone}`);
      const text = h("span", { text: label() });
      const details = h("details", { class: "fb-menu" },
        h("summary", { class: "fb-btn fb-btn-sm" }, text, icon("chev", "fb-chev")),
        h("div", { class: "fb-menu-panel" },
          h("p", { class: "fb-menu-title", text: t.options_note }),
          opts.map((o) => {
            const box = h("input", { type: "checkbox", checked: q.for_options.includes(o.id) });
            box.addEventListener("change", () => {
              const set = new Set(q.for_options);
              box.checked ? set.add(o.id) : set.delete(o.id);
              q.for_options = Array.from(set).sort((a, b) => a - b);
              this.save();
              text.textContent = label();
            });
            return h("label", { class: "fb-check" }, box, h("span", { text: o.name }));
          })));
      return details;
    }
  }

  function boot() {
    document.querySelectorAll(".fb[data-input]").forEach((root) => {
      if (!root.dataset.ready) { root.dataset.ready = "1"; root.builder = new Builder(root); }
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot); else boot();
  window.addEventListener("resize", () => document.querySelectorAll(".fb[data-input]").forEach((root) => {
    const b = root.builder, card = b && b.active && b.list.querySelector(`[data-q="${b.active}"]`);
    if (b) b.positionTools(card || null);
  }));
})();
