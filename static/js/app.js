/* Atulya Yatra 2.0 — shared front-end interactions. */
(function () {
  "use strict";

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  const navbar = $(".navbar");
  const navToggle = $(".nav-toggle");
  const navLinks = $(".nav-links");
  if (navToggle && navLinks) {
    const labelEl = $(".nav-toggle-label", navToggle);
    const setNavOpen = (open) => {
      navLinks.classList.toggle("open", open);
      if (navbar) navbar.classList.toggle("nav-open", open);
      navToggle.setAttribute("aria-expanded", String(open));
      if (labelEl) labelEl.textContent = open ? "Close" : "Menu";
    };
    navToggle.addEventListener("click", (e) => {
      e.stopPropagation();
      setNavOpen(!navLinks.classList.contains("open"));
    });
    navLinks.addEventListener("click", (e) => {
      if (e.target.closest("a")) setNavOpen(false);
    });
    document.addEventListener("click", (e) => {
      if (navLinks.classList.contains("open") && navbar && !navbar.contains(e.target)) {
        setNavOpen(false);
      }
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && navLinks.classList.contains("open")) {
        setNavOpen(false);
      }
    });
  }

  $$(".flash").forEach((element) => {
    setTimeout(() => {
      element.style.transition = "opacity .4s, transform .4s";
      element.style.opacity = "0";
      element.style.transform = "translateX(30px)";
      setTimeout(() => element.remove(), 400);
    }, 4200);
  });

  function initSearch(box) {
    const input = $("input", box);
    const dropdown = $(".autocomplete", box);
    if (!input || !dropdown) return;
    const goButton = $(".search-go", box);
    let items = [];
    let active = -1;
    let timer = null;

    const close = () => { dropdown.classList.remove("open"); active = -1; };

    // The hero clips its children (it has to, so the zooming background photos
    // stay inside it), and the sticky section-nav sits just below. Rather than
    // letting the suggestions spill onto the next section — which looks like a
    // different piece of UI over the photograph — keep the panel inside the
    // hero and give it its own scrollbar when the list is long.
    const fitDropdown = () => {
      const anchor = $(".search-field", box) || input;
      const rect = anchor.getBoundingClientRect();
      const frame = box.closest(".hero, .detail-hero, .state-hero");
      const gap = 8;
      const breathingRoom = 18;

      // Glue the fixed panel to the field it belongs to.
      dropdown.style.top = `${Math.round(rect.bottom + gap)}px`;
      dropdown.style.left = `${Math.round(rect.left)}px`;
      dropdown.style.width = `${Math.round(rect.width)}px`;

      // Stay inside the hero, and inside the viewport, whichever ends sooner.
      const bottomBound = Math.min(
        frame ? frame.getBoundingClientRect().bottom : Infinity,
        window.innerHeight
      );
      const available = bottomBound - rect.bottom - gap - breathingRoom;
      // Two rows is the smallest list worth showing; 380px is the design cap.
      dropdown.style.maxHeight = `${Math.max(132, Math.min(380, Math.floor(available)))}px`;
    };
    const go = () => {
      const query = input.value.trim();
      if (!query) { input.focus(); return; }
      if (dropdown.classList.contains("open") && active >= 0 && items[active]) {
        window.location.href = items[active].url;
      } else {
        window.location.href = `/place?q=${encodeURIComponent(query)}`;
      }
    };
    if (goButton) goButton.addEventListener("click", go);
    const render = () => {
      if (!items.length) { close(); return; }
      dropdown.innerHTML = items.map((result, index) => `
        <a class="ac-item ${index === active ? "active" : ""}" href="${result.url}">
          <span>
            <span class="ac-name">${escapeHtml(result.name)}</span><br>
            <span class="ac-sub">${escapeHtml(result.subtitle || "")}</span>
          </span>
          <span class="ac-badge ${result.type}">${labelFor(result.type)}</span>
        </a>`).join("");
      dropdown.classList.add("open");
      fitDropdown();
    };

    // Keep the panel correctly sized while the page moves underneath it.
    const refit = () => { if (dropdown.classList.contains("open")) fitDropdown(); };
    window.addEventListener("resize", refit);
    window.addEventListener("scroll", refit, { passive: true });

    input.addEventListener("input", () => {
      const query = input.value.trim();
      clearTimeout(timer);
      if (query.length < 1) { close(); return; }
      timer = setTimeout(() => {
        fetch(`/api/search?q=${encodeURIComponent(query)}&limit=8`)
          .then((response) => response.json())
          .then((data) => { items = data.results || []; active = -1; render(); })
          .catch(close);
      }, 320);
    });

    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        const query = input.value.trim();
        if (!query) return;
        event.preventDefault();
        if (dropdown.classList.contains("open") && active >= 0 && items[active]) {
          window.location.href = items[active].url;
        } else {
          window.location.href = `/place?q=${encodeURIComponent(query)}`;
        }
        return;
      }
      if (!dropdown.classList.contains("open")) return;
      if (event.key === "ArrowDown") {
        event.preventDefault(); active = Math.min(active + 1, items.length - 1); render();
      } else if (event.key === "ArrowUp") {
        event.preventDefault(); active = Math.max(active - 1, 0); render();
      } else if (event.key === "Escape") close();
    });
    document.addEventListener("click", (event) => { if (!box.contains(event.target)) close(); });
  }
  $$(".search-box").forEach(initSearch);

  const moreButton = $("#view-more-gems");
  if (moreButton) {
    const grid = $("#gems-grid");
    let offset = parseInt(moreButton.dataset.offset || "0", 10);
    moreButton.addEventListener("click", () => {
      moreButton.disabled = true;
      moreButton.textContent = "Loading...";
      fetch(`/api/hidden-gems/${moreButton.dataset.slug}?offset=${offset}&limit=6`)
        .then((response) => response.json())
        .then((data) => {
          (data.results || []).forEach((gem) => grid.insertAdjacentHTML("beforeend", gemCard(gem)));
          offset += (data.results || []).length;
          if (offset >= data.total) moreButton.remove();
          else { moreButton.disabled = false; moreButton.textContent = "View more hidden gems"; }
        })
        .catch(() => { moreButton.disabled = false; moreButton.textContent = "View more hidden gems"; });
    });
  }

  function gemCard(gem) {
    const meta = [gem.region, gem.category].filter(Boolean)
      .map((value) => `<span>${escapeHtml(value)}</span>`).join("");
    const facts = [];
    if (gem.distance_km != null) facts.push(`<span>${gem.distance_km} km away</span>`);
    if (gem.travel_time) facts.push(`<span>${escapeHtml(gem.travel_time)}</span>`);
    if (gem.rating) facts.push(`<span class="rating">Rated ${escapeHtml(gem.rating)}</span>`);
    const href = gem.explore_url ? `href="${gem.explore_url}"` : "";
    const explore = gem.explore_url ? `<a class="btn btn-sm" href="${gem.explore_url}">Explore</a>` : "";
    return `
      <article class="gem-card">
        <a class="gem-thumb" ${href}>
          <span class="badge gem">${escapeHtml(gem.label || "Hidden Gem")}</span>
          <img loading="lazy" src="${gem.image ? mediaUrl(gem.image, gem.name) : placeholder(gem.name)}" alt="${escapeHtml(gem.name)}">
        </a>
        <div class="gem-body">
          <a class="gem-title" ${href}><h3>${escapeHtml(gem.name)}</h3></a>
          <div class="gem-meta">${meta}</div>
          ${gem.description ? `<p class="gem-desc">${escapeHtml(gem.description)}</p>` : ""}
          <div class="gem-facts">${facts.join("")}</div>
          ${gem.why ? `<p class="gem-why">${escapeHtml(gem.why)}</p>` : ""}
          <div class="gem-actions">
            ${explore}
            <a class="btn btn-sm btn-outline directions-link" href="${gem.directions_url}" target="_blank" rel="noopener noreferrer">Get Directions</a>
          </div>
        </div>
      </article>`;
  }

  // ---- Transparent navbar over any page hero, glass on scroll ----
  (function initNavbarOverlay() {
    const nav = $(".navbar");
    const hero = $(".hero.has-media, .detail-hero, .state-hero, .casa-hero");
    if (!nav || !hero) return;
    const update = () => {
      const threshold = hero.offsetHeight - nav.offsetHeight - 12;
      nav.classList.toggle("nav-over-hero", window.scrollY < threshold);
    };
    update();
    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
  })();

  // ---- Wayfare-style rotating homepage hero ----
  (function initHero() {
    const hero = $("[data-hero]");
    if (!hero) return;
    const slides = $$("[data-hero-slide]", hero);
    if (slides.length < 1) return;
    const cards = $$("[data-hero-card]", hero);
    const pinEl = $("[data-hero-pin]", hero);
    const titleEl = $("[data-hero-title]", hero);
    const introEl = $("[data-hero-intro]", hero);
    const planEl = $("[data-hero-plan]", hero);
    const exploreEl = $("[data-hero-explore]", hero);
    const numEl = $("[data-hero-num]", hero);
    const barEl = $("[data-hero-bar]", hero);
    const count = cards.length || slides.length;
    let index = 0;
    let timer = null;

    function show(next) {
      index = (next + count) % count;
      slides.forEach((slide, i) => slide.classList.toggle("active", i === index));
      cards.forEach((card, i) => card.classList.toggle("active", i === index));
      const slide = slides[index] || slides[0];
      if (pinEl && slide.dataset.state) pinEl.textContent = `${slide.dataset.state} · India`;
      if (titleEl && slide.dataset.name) titleEl.textContent = slide.dataset.name;
      if (introEl && slide.dataset.intro) introEl.textContent = slide.dataset.intro;
      if (planEl && slide.dataset.planUrl) planEl.setAttribute("href", slide.dataset.planUrl);
      if (exploreEl && slide.dataset.url) exploreEl.setAttribute("href", slide.dataset.url);
      if (numEl) numEl.textContent = String(index + 1).padStart(2, "0");
      if (barEl) barEl.style.width = `${((index + 1) / count) * 100}%`;
    }
    function step(delta) { show(index + delta); }
    function restart() { if (timer) clearInterval(timer); if (count > 1) timer = setInterval(() => step(1), 6500); }

    const prev = $("[data-hero-prev]", hero);
    const next = $("[data-hero-next]", hero);
    if (prev) prev.addEventListener("click", () => { step(-1); restart(); });
    if (next) next.addEventListener("click", () => { step(1); restart(); });
    // Hovering or focusing a destination card previews it in the hero; clicking opens its guide directly.
    cards.forEach((card, i) => {
      card.addEventListener("mouseenter", () => { show(i); restart(); });
      card.addEventListener("focus", () => { show(i); restart(); });
    });
    hero.addEventListener("mouseenter", () => { if (timer) clearInterval(timer); });
    hero.addEventListener("mouseleave", restart);

    show(0);
    restart();
  })();

  // ---- Tabbed detail pages (compartments instead of one long scroll) ----
  $$("[data-tabscope]").forEach((scope) => {
    const buttons = $$("[data-tab]", scope);
    const panels = $$("[data-panel]", scope);
    if (!buttons.length || !panels.length) return;

    function activate(key, push) {
      let matched = false;
      buttons.forEach((button) => {
        const on = button.dataset.tab === key;
        button.classList.toggle("active", on);
        button.setAttribute("aria-selected", String(on));
        if (on) matched = true;
      });
      panels.forEach((panel) => {
        const show = panel.dataset.panel === key;
        panel.hidden = !show;
        if (show) {
          $$(".reveal", panel).forEach((el) => el.classList.add("in-view"));
        }
      });
      if (matched && push && window.history && window.history.replaceState) {
        window.history.replaceState(null, "", `#${key}`);
      }
      return matched;
    }

    buttons.forEach((button) => {
      button.addEventListener("click", () => activate(button.dataset.tab, true));
    });

    const fromHash = (window.location.hash || "").replace("#", "");
    if (!fromHash || !activate(fromHash, false)) {
      activate(buttons[0].dataset.tab, false);
    }

    // 4-panel dark feature strip jumps smoothly into the matching tab.
    $$("[data-jump-tab]").forEach((link) => {
      link.addEventListener("click", (event) => {
        const targetTab = link.dataset.jumpTab;
        if (!targetTab) return;
        event.preventDefault();
        activate(targetTab, true);
        const detail = $("#detail-content");
        if (detail) detail.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    });

    // The tab strip blends into the page until it actually sticks under the
    // navbar, so it stops reading as a pale box sitting on the content.
    const strip = $("[data-tabs]", scope);
    if (strip && "IntersectionObserver" in window) {
      const sentinel = document.createElement("div");
      sentinel.setAttribute("aria-hidden", "true");
      strip.parentNode.insertBefore(sentinel, strip);
      new IntersectionObserver(
        ([entry]) => strip.classList.toggle("is-stuck", !entry.isIntersecting),
        { rootMargin: "-69px 0px 0px 0px", threshold: 1 }
      ).observe(sentinel);
    }
  });

  // ---- Lightbox for gallery / food / festival / culture photos ----
  (function initLightbox() {
    const triggers = $$("[data-lightbox]");
    if (!triggers.length) return;
    const overlay = document.createElement("div");
    overlay.className = "lightbox";
    overlay.innerHTML = '<button class="lightbox-close" aria-label="Close">Close</button><img alt="">';
    const image = $("img", overlay);
    const closeBtn = $(".lightbox-close", overlay);
    document.body.appendChild(overlay);

    const open = (src, alt) => {
      image.src = src;
      image.alt = alt || "";
      overlay.classList.add("open");
      document.body.style.overflow = "hidden";
    };
    const close = () => {
      overlay.classList.remove("open");
      image.src = "";
      document.body.style.overflow = "";
    };

    triggers.forEach((trigger) => {
      trigger.addEventListener("click", (event) => {
        const src = trigger.getAttribute("href") || trigger.dataset.lightbox;
        if (!src) return;
        event.preventDefault();
        const alt = (trigger.querySelector("img") || {}).alt || "";
        open(src, alt);
      });
    });
    overlay.addEventListener("click", (event) => { if (event.target !== image) close(); });
    closeBtn.addEventListener("click", close);
    document.addEventListener("keydown", (event) => { if (event.key === "Escape") close(); });
  })();

  // ---- Authentic Casa Sol Photo Scrubber (Destinations + States) ----
  // Supports real Unsplash/Pexels Morning-Afternoon-Evening-Night slides when
  // configured (data-tod="1"), or an honest untinted 01/06 photo scrubber.
  (function initCasaSol() {
    const root = $('[data-study="casa-sol"]');
    if (!root) return;
    const find = (part) => root.querySelector(`[data-part="${part}"]`);
    const scene = $(".scene", root);
    const slides = $$("[data-deck-slide]", root);
    const range = find("sunlight");
    const counter = find("time");
    const phaseEl = find("phase");
    const button = find("switch");
    const actionSpan = button ? button.querySelector("span") : null;
    if (!scene || !slides.length || !range || !counter || !button) return;

    const isTod = root.dataset.tod === "1";
    const total = slides.length;
    const clamp = (v) => Math.max(0, Math.min(1, v));
    let progress = 0;
    let currentIdx = 0;

    function render() {
      const idx = total > 1 ? Math.min(total - 1, Math.round(progress * (total - 1))) : 0;
      currentIdx = idx;
      slides.forEach((s, i) => s.classList.toggle("active", i === idx));
      const activeSlide = slides[idx];

      if (isTod && activeSlide && activeSlide.dataset.time) {
        counter.textContent = activeSlide.dataset.time;
        if (phaseEl) {
          const credit = activeSlide.dataset.credit ? ` · ${activeSlide.dataset.credit}` : "";
          phaseEl.textContent = `${activeSlide.dataset.phase || ""}${credit}`;
        }
        range.setAttribute("aria-valuetext", `${activeSlide.dataset.time}, ${activeSlide.dataset.phase || ""}`);
        if (actionSpan) {
          actionSpan.textContent = idx < total - 1 ? "View night" : "View morning";
        }
      } else {
        const label = `${String(idx + 1).padStart(2, "0")} / ${String(total).padStart(2, "0")}`;
        if (counter.textContent !== label) {
          counter.textContent = label;
          range.setAttribute("aria-valuetext", `Photo ${idx + 1} of ${total}`);
        }
      }
      range.value = String(Math.round(progress * 1000));
    }

    function goToIndex(idx) {
      const safe = ((idx % total) + total) % total;
      progress = total > 1 ? safe / (total - 1) : 0;
      render();
    }

    range.addEventListener("input", () => {
      progress = clamp(range.valueAsNumber / 1000);
      render();
    });
    button.addEventListener("click", () => {
      if (isTod) goToIndex(currentIdx < total - 1 ? total - 1 : 0);
      else goToIndex(currentIdx + 1);
    });

    let grip = null;
    scene.addEventListener("pointerdown", (e) => {
      if (e.button !== 0 || !e.isPrimary) return;
      scene.setPointerCapture(e.pointerId);
      grip = { x: e.clientX, y: e.clientY, p: progress, id: e.pointerId, dragged: false };
    });
    scene.addEventListener("pointermove", (e) => {
      if (!grip || grip.id !== e.pointerId) return;
      const dx = e.clientX - grip.x;
      if (!grip.dragged && Math.abs(dx) < Math.max(5, Math.abs(e.clientY - grip.y))) return;
      grip.dragged = true;
      progress = clamp(grip.p + dx / ((scene.clientWidth || 800) * 0.55));
      render();
    });
    scene.addEventListener("pointerup", (e) => {
      if (grip && grip.id === e.pointerId && !grip.dragged && Math.abs(e.clientY - grip.y) < 5) {
        goToIndex(currentIdx + 1);
      }
      grip = null;
    });
    scene.addEventListener("lostpointercapture", () => { grip = null; });
    render();
  })();

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  function labelFor(type) {
    if (type === "external_location") return "Live";
    if (type === "hidden_gem") return "Gem";
    return type === "state" ? "State" : "Place";
  }
  function placeholder(name) { return `/media/placeholder.svg?name=${encodeURIComponent(name || "Atulya Yatra")}`; }
  function mediaUrl(path, name) {
    if (/^https?:\/\//.test(path) || path.startsWith("/")) return path;
    return placeholder(name);
  }
})();
