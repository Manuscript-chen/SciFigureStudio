/* Accessible Custom Styled Dropdown Component (Replaces all native <select> elements — U3) */

let _openDrop = null;

function escHtml(s) {
  return String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

export function closeCustomDropdowns() {
  if (!_openDrop) return;
  _openDrop.wrap.classList.remove("open");
  _openDrop.btn.setAttribute("aria-expanded", "false");
  _openDrop.menu.classList.remove("open");
  _openDrop = null;
}

export function isCustomDropdownOpen() {
  return Boolean(_openDrop);
}

function positionMenu(btn, menu) {
  const r = btn.getBoundingClientRect();
  const minW = Math.max(r.width, 164);
  menu.style.minWidth = `${Math.round(minW)}px`;
  menu.style.maxWidth = `${Math.min(300, window.innerWidth - 16)}px`;
  const mh = Math.min(menu.scrollHeight || 220, 260);
  let left = Math.min(window.innerWidth - minW - 8, Math.max(8, r.left));
  let top = r.bottom + 5;
  if (top + mh > window.innerHeight - 10) {
    top = Math.max(8, r.top - mh - 5);
  }
  menu.style.left = `${Math.round(left)}px`;
  menu.style.top = `${Math.round(top)}px`;
}

/**
 * Mounts a custom styled dropdown inside `hostEl`.
 * Options: [{ value, label, swatches?: string[] }]
 * Returns controller: { getValue, setValue, setOptions, destroy }
 */
export function mountCustomDropdown(hostEl, {
  id = "",
  ariaLabel = "选择项",
  options = [],
  value = "",
  onChange = () => {},
} = {}) {
  if (!hostEl) return null;
  let _opts = Array.isArray(options) ? [...options] : [];
  let _val = value || (_opts[0]?.value ?? "");

  hostEl.innerHTML = "";
  const wrap = document.createElement("div");
  wrap.className = "sfs-drop";
  if (id) wrap.dataset.dropId = id;

  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "sfs-drop-btn";
  if (id) btn.id = id;
  btn.setAttribute("aria-haspopup", "listbox");
  btn.setAttribute("aria-expanded", "false");
  btn.setAttribute("aria-label", ariaLabel);

  const menu = document.createElement("div");
  menu.className = "sfs-drop-menu";
  menu.setAttribute("role", "listbox");
  menu.setAttribute("aria-label", ariaLabel);
  if (id) menu.id = `${id}Menu`;

  wrap.appendChild(btn);
  hostEl.appendChild(wrap);
  document.body.appendChild(menu);

  function renderLabel() {
    const cur = _opts.find((o) => String(o.value) === String(_val)) || _opts[0];
    const swHtml = Array.isArray(cur?.swatches) && cur.swatches.length
      ? `<span class="sfs-drop-sw">${cur.swatches.slice(0, 5).map((c) => `<i style="background:${c}"></i>`).join("")}</span>`
      : "";
    btn.innerHTML = `<span class="sfs-drop-label">${swHtml}<span>${cur ? escHtml(cur.label) : ""}</span></span>
      <svg class="chev" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6l4 4 4-4"/></svg>`;
    btn.dataset.value = cur ? String(cur.value) : "";
  }

  function renderMenu() {
    menu.innerHTML = _opts.map((o) => {
      const act = String(o.value) === String(_val);
      const swHtml = Array.isArray(o.swatches) && o.swatches.length
        ? `<span class="sfs-drop-sw">${o.swatches.slice(0, 5).map((c) => `<i style="background:${c}"></i>`).join("")}</span>`
        : "";
      return `<button type="button" role="option" aria-selected="${act}" class="sfs-drop-opt ${act ? "active" : ""}" data-opt-val="${escHtml(o.value)}">
        <span>${escHtml(o.label)}</span>${swHtml}
      </button>`;
    }).join("");
    menu.querySelectorAll("[data-opt-val]").forEach((el) => {
      el.onclick = (e) => {
        e.stopPropagation();
        const next = el.dataset.optVal;
        const changed = String(next) !== String(_val);
        _val = next;
        renderLabel();
        closeCustomDropdowns();
        if (changed) onChange(_val);
      };
    });
  }

  btn.onclick = (e) => {
    e.stopPropagation();
    const same = _openDrop && _openDrop.btn === btn;
    closeCustomDropdowns();
    if (!same) {
      renderMenu();
      wrap.classList.add("open");
      btn.setAttribute("aria-expanded", "true");
      menu.classList.add("open");
      positionMenu(btn, menu);
      _openDrop = { wrap, btn, menu };
    }
  };

  renderLabel();

  return {
    getValue: () => _val,
    setValue: (v, silent = true) => {
      _val = v;
      renderLabel();
      if (!silent) onChange(_val);
    },
    setOptions: (nextOpts, nextVal) => {
      _opts = Array.isArray(nextOpts) ? [...nextOpts] : [];
      if (nextVal !== undefined) _val = nextVal;
      else if (!_opts.some((o) => String(o.value) === String(_val))) _val = _opts[0]?.value ?? "";
      renderLabel();
    },
    destroy: () => {
      if (_openDrop && _openDrop.btn === btn) closeCustomDropdowns();
      menu.remove();
    },
  };
}

document.addEventListener("pointerdown", (e) => {
  if (!_openDrop) return;
  if (_openDrop.wrap.contains(e.target) || _openDrop.menu.contains(e.target)) return;
  closeCustomDropdowns();
});
window.addEventListener("resize", closeCustomDropdowns);
