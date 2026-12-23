/* Interactive Visual Spreadsheet Cell Editor <-> CSV Bidirectional Sync for Scientific Chart Modal */

import { bindImeGuard, escAttr } from "/js/state.js";

export function parseCsvMatrix(rawText) {
  const lines = String(rawText || "")
    .replace(/\r\n/g, "\n")
    .replace(/\r/g, "\n")
    .split("\n")
    .filter((ln) => ln.trim().length > 0);
  if (!lines.length) return [["组别", "数值"], ["对照", "1.0"], ["实验", "2.0"]];
  const sep = lines[0].includes("\t") ? "\t" : ",";
  const rows = lines.map((ln) => ln.split(sep).map((c) => c.trim()));
  const cols = Math.max(2, ...rows.map((r) => r.length));
  return rows.map((r) => {
    const out = [...r];
    while (out.length < cols) out.push("");
    return out;
  });
}

export function serializeCsvMatrix(matrix) {
  return (matrix || [])
    .filter((r) => r.some((c) => String(c || "").trim() !== ""))
    .map((r) => r.map((c) => String(c ?? "").replace(/[\r\n,]+/g, " ").trim()).join(","))
    .join("\n");
}

export function createChartSheetController({
  wrapEl,
  csvEl,
  modeSegEl,
  sheetBtnsEl,
  addRowBtn,
  addColBtn,
  onSync = () => {},
}) {
  let _mode = "sheet"; // "sheet" | "csv"
  let _matrix = [];

  function syncCsvFromMatrix() {
    if (csvEl) csvEl.value = serializeCsvMatrix(_matrix);
    onSync();
  }

  function renderGrid() {
    if (!wrapEl) return;
    _matrix = parseCsvMatrix(csvEl?.value || "");
    const header = _matrix[0] || [];
    const bodyRows = _matrix.slice(1);

    const headHtml = `<tr>${header.map((cell, ci) => `<th><input type="text" data-r="0" data-c="${ci}" value="${escAttr(cell)}" aria-label="列标题 ${ci + 1}" /></th>`).join("")}</tr>`;
    const bodyHtml = bodyRows.map((row, ri) => `<tr>${row.map((cell, ci) => `<td><input type="text" data-r="${ri + 1}" data-c="${ci}" value="${escAttr(cell)}" aria-label="第 ${ri + 1} 行第 ${ci + 1} 列" /></td>`).join("")}</tr>`).join("");

    wrapEl.innerHTML = `<table class="chart-sheet-tbl"><thead>${headHtml}</thead><tbody>${bodyHtml}</tbody></table>`;
    wrapEl.querySelectorAll("input").forEach((inp) => {
      bindImeGuard(inp);
      inp.addEventListener("input", () => {
        const r = Number(inp.dataset.r);
        const c = Number(inp.dataset.c);
        if (_matrix[r]) _matrix[r][c] = inp.value;
        syncCsvFromMatrix();
      });
    });
  }

  function setMode(nextMode) {
    _mode = nextMode === "csv" ? "csv" : "sheet";
    modeSegEl?.querySelectorAll("[data-cdmode]").forEach((b) => {
      b.classList.toggle("active", b.dataset.cdmode === _mode);
    });
    wrapEl?.classList.toggle("is-hidden", _mode !== "sheet");
    sheetBtnsEl?.classList.toggle("is-hidden", _mode !== "sheet");
    csvEl?.classList.toggle("is-hidden", _mode !== "csv");
    if (_mode === "sheet") renderGrid();
  }

  modeSegEl?.querySelectorAll("[data-cdmode]").forEach((b) => {
    b.onclick = () => setMode(b.dataset.cdmode);
  });

  addRowBtn?.addEventListener("click", () => {
    const cols = Math.max(2, _matrix[0]?.length || 2);
    const prev = _matrix[_matrix.length - 1] || [];
    const nextRow = Array.from({ length: cols }, (_, idx) => (idx === 0 ? `项${_matrix.length}` : (prev[idx] || "0")));
    _matrix.push(nextRow);
    syncCsvFromMatrix();
    renderGrid();
  });

  addColBtn?.addEventListener("click", () => {
    const colIdx = (_matrix[0]?.length || 2) + 1;
    _matrix.forEach((row, ri) => row.push(ri === 0 ? `列${colIdx}` : "0"));
    syncCsvFromMatrix();
    renderGrid();
  });

  return {
    refreshFromCsv: () => {
      if (_mode === "sheet") renderGrid();
    },
    setMode,
  };
}
