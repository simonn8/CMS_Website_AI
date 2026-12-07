# Connecting `simonn8/CV_website` to the Content Hub

Once `profiles/simon-nachtergaele.yaml` and `sites/cv-website.yaml` are merged to `main`, GitHub Actions automatically builds and publishes:

- **Bundle JSON:** `https://simonn8.github.io/CMS_Website_AI/cv-website.json`
- **Hub preview:** `https://simonn8.github.io/CMS_Website_AI/cv-website/simon-nachtergaele.html`
- **Status page:** `https://simonn8.github.io/CMS_Website_AI/cv-website/status.html`

Because `CV_website` (`https://simonn8.github.io/CV_website/`) and `CMS_Website_AI` (`https://simonn8.github.io/CMS_Website_AI/`) share the same GitHub Pages origin, `CV_website` can fetch the JSON bundle directly with zero CORS issues, verify its SHA-256 `content_hash` in the browser, and fall back to a cached last-good copy in `localStorage` if offline.

## Drop-In Connector for `CV_website/app.js`

Append the snippet below to the end of `app.js` in `simonn8/CV_website`. It hydrates the existing DOM elements in `CV_website/index.html` using `textContent` (preserving all existing CSS styling and safely avoiding HTML injection):

```javascript
/* ==========================================================================
   Content Hub Connector (fetches cv-website.json + SHA-256 verification + cache)
   ========================================================================== */
(async function hydrateFromContentHub() {
  const BUNDLE_URL = "https://simonn8.github.io/CMS_Website_AI/cv-website.json";
  const CACHE_KEY = "content_hub_cv_website_v1";

  function canonicalize(value) {
    if (Array.isArray(value)) return value.map(canonicalize);
    if (value && typeof value === "object") {
      const sorted = {};
      for (const key of Object.keys(value).sort()) {
        sorted[key] = canonicalize(value[key]);
      }
      return sorted;
    }
    return value;
  }

  async function verifyBundleHash(bundle) {
    if (!bundle || typeof bundle.content_hash !== "string" || !window.crypto?.subtle) {
      return true;
    }
    const body = {};
    for (const [k, v] of Object.entries(bundle)) {
      if (k !== "built_at" && k !== "bundle_version" && k !== "content_hash") {
        body[k] = v;
      }
    }
    const canonical = JSON.stringify(canonicalize(body));
    const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(canonical));
    const hex = Array.from(new Uint8Array(digest))
      .map((b) => b.toString(16).padStart(2, "0"))
      .join("");
    return hex === bundle.content_hash;
  }

  function resolveField(profile, field) {
    const ov = profile.overrides?.[field];
    return ov && ov.overridden && typeof ov.value === "string" ? ov.value : profile[field];
  }

  function applyProfile(profile) {
    const heroLead = document.querySelector(".hero-lead");
    if (heroLead) heroLead.textContent = resolveField(profile, "hero_lead");

    const statusDot = document.querySelector(".status-indicator");
    if (statusDot) {
      statusDot.textContent = "";
      const dot = document.createElement("span");
      dot.className = "status-dot";
      statusDot.append(dot, " ", profile.status_primary);
    }

    const statusSub = document.querySelector(".status-sub");
    if (statusSub) statusSub.textContent = profile.status_secondary;

    const tagRow = document.querySelector(".hero-tagline");
    if (tagRow && Array.isArray(profile.taglines)) {
      tagRow.replaceChildren(
        ...profile.taglines.map((t) => {
          const span = document.createElement("span");
          span.className = "tag-pill";
          span.textContent = t;
          return span;
        })
      );
    }

    const aboutBlock = document.querySelector("#about .editorial-block");
    if (aboutBlock && Array.isArray(profile.about_paragraphs)) {
      const label = aboutBlock.querySelector(".block-label");
      const nodes = label ? [label] : [];
      for (const text of profile.about_paragraphs) {
        const p = document.createElement("p");
        p.className = "paragraph";
        p.textContent = text;
        nodes.push(p);
      }
      aboutBlock.replaceChildren(...nodes);
    }

    const expList = document.querySelector(".experience-list");
    if (expList && Array.isArray(profile.experience)) {
      expList.replaceChildren(
        ...profile.experience.map((role) => {
          const card = document.createElement("article");
          card.className = "experience-card";

          const header = document.createElement("div");
          header.className = "exp-header";
          const left = document.createElement("div");
          const period = document.createElement("span");
          period.className = "exp-period";
          period.textContent = role.period;
          const title = document.createElement("h3");
          title.className = "exp-title";
          title.textContent = role.title;
          const company = document.createElement("div");
          company.className = "exp-company";
          company.textContent = role.company;
          left.append(period, title, company);

          const tag = document.createElement("span");
          tag.className = "exp-tag";
          tag.textContent = role.tag;
          header.append(left, tag);

          const ul = document.createElement("ul");
          ul.className = "exp-bullets";
          for (const b of role.bullets || []) {
            const li = document.createElement("li");
            li.textContent = b;
            ul.append(li);
          }

          const chips = document.createElement("div");
          chips.className = "skills-chips";
          for (const s of role.skills || []) {
            const chip = document.createElement("span");
            chip.textContent = s;
            chips.append(chip);
          }

          card.append(header, ul, chips);
          return card;
        })
      );
    }

    const matrixGrid = document.querySelector(".matrix-grid");
    if (matrixGrid && Array.isArray(profile.competencies)) {
      matrixGrid.replaceChildren(
        ...profile.competencies.map((c) => {
          const col = document.createElement("div");
          col.className = "matrix-col";
          const lbl = document.createElement("span");
          lbl.className = "matrix-label";
          lbl.textContent = c.label;
          const p = document.createElement("p");
          p.textContent = c.summary;
          col.append(lbl, p);
          return col;
        })
      );
    }

    const contactNote = document.querySelector(".contact-note");
    if (contactNote) contactNote.textContent = resolveField(profile, "contact_note");
  }

  try {
    const resp = await fetch(BUNDLE_URL, { cache: "no-cache" });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const bundle = await resp.json();
    const valid = await verifyBundleHash(bundle);
    if (!valid) throw new Error("Bundle SHA-256 content_hash mismatch");
    const profile = bundle.profiles?.["simon-nachtergaele"];
    if (!profile) return;
    localStorage.setItem(CACHE_KEY, JSON.stringify(bundle));
    applyProfile(profile);
    console.info("[ContentHub] Applied verified bundle", bundle.bundle_version, bundle.content_hash.slice(0, 12));
  } catch (err) {
    console.warn("[ContentHub] Falling back to cached bundle:", err);
    try {
      const cached = JSON.parse(localStorage.getItem(CACHE_KEY) || "null");
      const profile = cached?.profiles?.["simon-nachtergaele"];
      if (profile) applyProfile(profile);
    } catch (_) {
      // Keep static fallback HTML in index.html
    }
  }
})();
```
