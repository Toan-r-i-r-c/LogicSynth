/* LogicSynth Web UI — Auto-detects FastAPI REST or Pyodide WASM fallback.
 * All algorithms run in the single Python core (logicsynth/).
 */

(() => {
  "use strict";

  // ==================== Report MCNC Dataset (Table 6.3) ====================
  const MCNC_TABLE = [
    ["xor5", 5, 1, 80, 80, 80, "16/80", "16/80", 236, 212, 216, false],
    ["rd53", 5, 3, 140, 140, 140, "31/140", "31/140", 420, 362, 374, false],
    ["squar5", 5, 8, 98, 98, 98, "25/85", "25/87", 334, 276, 300, false],
    ["bw", 5, 28, 342, 342, 342, "22/100", "22/102", 778, 632, 728, false],
    ["con1", 7, 2, 23, 23, 23, "9/23", "9/23", 98, 88, 96, false],
    ["rd73", 7, 3, 840, 840, 840, "127/756", "127/756", 2264, 1990, 2002, false],
    ["inc", 7, 9, 180, 180, 180, "29/133", "30/133", 526, 448, 476, false],
    ["5xp1", 7, 10, 293, 293, 293, "65/260", "64/288", 868, 726, 762, false],
    ["misex1", 8, 7, 122, 122, 122, "12/51", "12/51", 280, 244, 268, false],
    ["dist", 8, 5, 829, 829, 835, "121/694", "121/707", 2284, 1990, 2010, true],
    ["f51m", 8, 8, 319, 319, 320, "76/319", "77/324", 966, 818, 846, true],
    ["rd84", 8, 4, 1970, 1970, 1970, "255/1774", "255/1774", 5092, 4540, 4548, false],
    ["clip", 9, 5, 749, 749, 751, "117/612", "117/614", 2106, 1820, 1840, true],
    ["9sym", 9, 1, 510, 504, 522, "85/510", "88/528", 1380, 1226, 1230, true],
    ["sao2", 10, 4, 480, 480, 480, "58/420", "58/422", 1280, 1146, 1158, false],
    ["max46", 9, 1, 395, 395, 395, "46/395", "46/395", 994, 918, 922, false],
    ["dc1", 4, 7, 71, 71, 71, "9/27", "9/27", 178, 144, 172, false],
    ["dekoder", 4, 7, 42, 42, 42, "9/18", "9/18", 126, 104, 128, false],
    ["wim", 4, 7, 36, 36, 36, "9/18", "9/18", 118, 98, 122, false],
    ["p82", 5, 14, 171, 171, 171, "21/93", "21/93", 462, 398, 422, false],
    ["sqn", 7, 3, 201, 201, 201, "38/182", "38/184", 574, 500, 512, false],
    ["m1", 6, 12, 147, 147, 147, "20/94", "20/96", 412, 350, 378, false],
    ["sqr6", 6, 12, 221, 221, 221, "48/191", "49/197", 696, 580, 612, false],
    ["mlp4", 8, 8, 790, 790, 792, "124/718", "127/747", 2180, 1900, 1924, true],
    ["max128", 7, 24, 795, 795, 801, "79/444", "80/450", 2202, 1850, 1918, true],
    ["newtag", 8, 1, 18, 18, 18, "8/18", "8/18", 68, 70, 58, false],
    ["newill", 8, 1, 41, 41, 41, "8/41", "8/41", 122, 120, 128, false],
    ["root", 8, 5, 346, 346, 348, "57/293", "57/298", 994, 860, 880, true],
    ["alu2", 10, 8, 279, 279, 279, "68/268", "68/269", 862, 732, 764, false],
    ["apla", 10, 12, 199, 199, 225, "26/156", "25/163", 616, 530, 562, true],
  ];

  const PY_FILES = [
    "logicsynth/__init__.py",
    "logicsynth/cube.py",
    "logicsynth/boolfunc.py",
    "logicsynth/parser.py",
    "logicsynth/qm.py",
    "logicsynth/cover.py",
    "logicsynth/minimize.py",
    "logicsynth/netlist.py",
    "logicsynth/verify.py",
    "logicsynth/verilog.py",
    "logicsynth/kmap.py",
    "logicsynth/schematic.py",
    "logicsynth/hazard.py",
    "logicsynth/waveform.py",
    "logicsynth/pla.py",
    "logicsynth_api/__init__.py",
    "logicsynth_api/handlers.py",
  ];

  const PRESETS = {
    ex66: {
      mode: "minterms",
      n: 4,
      vars: "w,x,y,z",
      termKind: "minterms",
      terms: "0,1,4-7,13-15",
      dc: "",
      form: "SOP",
      library: "NAND",
    },
    ex67: {
      mode: "minterms",
      n: 3,
      vars: "x,y,z",
      termKind: "minterms",
      terms: "0,1,2,5,6,7",
      dc: "",
      form: "SOP",
      library: "NAND",
    },
    dc4: {
      mode: "minterms",
      n: 4,
      vars: "w,x,y,z",
      termKind: "minterms",
      terms: "1,3,5,7,9",
      dc: "10-15",
      form: "SOP",
      library: "NAND",
    },
    adder: {
      mode: "expr",
      expr: "s = a^b^c\nco = ab+ac+bc",
      singleLetter: true,
      form: "SOP",
      library: "NAND",
    },
    hazard: {
      mode: "expr",
      expr: "x'z + xy",
      singleLetter: true,
      form: "SOP",
      library: "AON",
      simValues: { x: 1, y: 1, z: 1 },
      toggleVar: "x",
      openTab: "hazard",
    },
    rd53: {
      mode: "pla",
      plaPath: "data/mcnc/rd53.pla",
      form: "SOP",
      library: "NAND",
    },
    xor5: {
      mode: "pla",
      plaPath: "data/mcnc/xor5.pla",
      form: "SOP",
      library: "NAND",
    },
  };

  // ==================== Application State ====================
  const state = {
    engine: "detecting", // 'fastapi' | 'pyodide'
    pyodide: null,
    mode: "minterms",
    termKind: "minterms",
    form: "SOP",
    library: "NAND",
    activeOutputIdx: 0,
    lastPayload: null,
    lastResult: null,
    schematicZoom: 1.0,
    simValues: {},
    leanLoaded: false,
    leanCode: "",
  };

  const $ = (id) => document.getElementById(id);
  const esc = (s) =>
    String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  let toastTimer = null;
  function showToast(msg) {
    const el = $("toast");
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 2200);
  }

  function setEngineBadge(status, text) {
    const dot = $("engine-dot");
    dot.className = "engine-dot " + status;
    $("engine-label").textContent = text;
  }

  // ==================== Backend Layer (FastAPI / Pyodide) ====================
  async function initEngine() {
    setEngineBadge("loading", "Đang kết nối…");
    // 1. Try FastAPI REST server first
    try {
      const resp = await fetch("/api/health", { cache: "no-store" });
      if (resp.ok) {
        const data = await resp.json();
        if (data && data.status === "ok") {
          state.engine = "fastapi";
          setEngineBadge("ready", `FastAPI · v${data.version}`);
          return;
        }
      }
    } catch (_) {
      // Static hosting — fall through to Pyodide
    }

    // 2. Fallback: load Pyodide WebAssembly in-browser with the exact Python core
    state.engine = "pyodide";
    setEngineBadge("loading", "Đang tải Pyodide WASM…");
    await loadPyodideScript();
    const pyodide = await window.loadPyodide({
      indexURL: "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/",
    });
    pyodide.FS.mkdirTree("/app/logicsynth");
    pyodide.FS.mkdirTree("/app/logicsynth_api");
    const basePrefix = window.location.pathname.endsWith("/")
      ? window.location.pathname
      : window.location.pathname.replace(/[^/]+$/, "");
    await Promise.all(
      PY_FILES.map(async (rel) => {
        const res = await fetch(`${basePrefix}${rel}`);
        if (!res.ok) throw new Error(`Không tải được ${rel}`);
        const code = await res.text();
        pyodide.FS.writeFile(`/app/${rel}`, code);
      })
    );
    await pyodide.runPythonAsync(`
import sys
sys.path.insert(0, '/app')
from logicsynth_api.handlers import call as ls_call
`);
    state.pyodide = pyodide;
    setEngineBadge("ready", "Pyodide WASM");
  }

  function loadPyodideScript() {
    return new Promise((resolve, reject) => {
      if (window.loadPyodide) return resolve();
      const s = document.createElement("script");
      s.src = "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/pyodide.js";
      s.onload = resolve;
      s.onerror = () => reject(new Error("Không tải được Pyodide từ CDN"));
      document.head.appendChild(s);
    });
  }

  async function invokeService(endpoint, payload) {
    if (state.engine === "fastapi") {
      const resp = await fetch(`/api/${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload || {}),
      });
      const data = await resp.json();
      if (!resp.ok || data.ok === false) {
        throw new Error(data.error || `Lỗi HTTP ${resp.status}`);
      }
      return data;
    }
    if (!state.pyodide) {
      throw new Error("Lõi thuật toán chưa sẵn sàng, vui lòng chờ giây lát.");
    }
    const callFn = state.pyodide.globals.get("ls_call");
    const raw = callFn(endpoint, JSON.stringify(payload || {}));
    const data = JSON.parse(raw);
    if (data.ok === false) {
      throw new Error(data.error || "Lỗi xử lý dữ liệu");
    }
    return data;
  }

  // ==================== Helpers: Code Highlight, Copy, Download ====================
  function highlightVerilog(code) {
    const tokenRe =
      /(\/\/[^\n]*|"(?:[^"\\]|\\.)*"|\b\d+'[bdh][0-9a-fA-FxX_]+\b|\b(?:module|endmodule|input|output|wire|reg|integer|localparam|assign|initial|begin|end|for|if|else|and|or|not|nand|nor|buf|timescale)\b)/g;
    let out = "";
    let last = 0;
    for (const m of code.matchAll(tokenRe)) {
      out += esc(code.slice(last, m.index));
      const tok = m[0];
      if (tok.startsWith("//")) out += `<span class="tok-com">${esc(tok)}</span>`;
      else if (tok.startsWith('"')) out += `<span class="tok-str">${esc(tok)}</span>`;
      else if (/^\d+'/.test(tok)) out += `<span class="tok-num">${esc(tok)}</span>`;
      else out += `<span class="tok-kw">${esc(tok)}</span>`;
      last = m.index + tok.length;
    }
    return out + esc(code.slice(last));
  }

  function highlightLean(code) {
    const tokenRe =
      /(\/-[\s\S]*?-\/|--[^\n]*|\b(?:namespace|end|abbrev|def|inductive|where|theorem|by|induction|cases|simp|simp_all|only|rw|rfl|decide|omega|generalize|intro|subst|have|apply|exact|constructor|unfold|first|match|with|fun|let|deriving|Repr|Prop|Bool|Nat|List|true|false)\b)/g;
    let out = "";
    let last = 0;
    for (const m of code.matchAll(tokenRe)) {
      out += esc(code.slice(last, m.index));
      const tok = m[0];
      if (tok.startsWith("/-") || tok.startsWith("--")) out += `<span class="tok-com">${esc(tok)}</span>`;
      else out += `<span class="tok-kw">${esc(tok)}</span>`;
      last = m.index + tok.length;
    }
    return out + esc(code.slice(last));
  }

  async function copyText(text, label = "Đã sao chép") {
    try {
      await navigator.clipboard.writeText(text);
      showToast(label);
    } catch (_) {
      const ta = document.createElement("textarea");
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
      showToast(label);
    }
  }

  function downloadFile(content, filename, mime = "text/plain;charset=utf-8") {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  // ==================== Truth Table Interactive Grid ====================
  function renderTruthGrid() {
    const wrap = $("tt-grid-wrap");
    const raw = $("inp-truth").value.replace(/[\s,_]/g, "");
    const len = raw.length;
    if (len < 2 || (len & (len - 1)) !== 0 || len > 32) {
      wrap.innerHTML = `<div class="empty-note" style="padding:12px;">Bảng chỉnh sửa tương tác hiển thị cho 2–32 dòng (n ≤ 5). Chuỗi hiện có ${len} ký tự.</div>`;
      return;
    }
    const n = Math.log2(len) | 0;
    const defaultNames = ["w", "x", "y", "z"].slice(4 - Math.min(4, n));
    const names = n <= 4 ? defaultNames : ["a", "b", "c", "d", "e"].slice(0, n);
    let html = `<table class="tt-table"><thead><tr><th>m</th>`;
    for (const v of names) html += `<th>${esc(v)}</th>`;
    html += `<th>f</th></tr></thead><tbody>`;
    for (let m = 0; m < len; m++) {
      const ch = raw[m];
      const bits = m.toString(2).padStart(n, "0");
      const cls = ch === "1" ? "val-1" : ch === "-" || ch === "x" || ch === "X" ? "val-dc" : "";
      const disp = ch === "1" ? "1" : ch === "-" || ch === "x" || ch === "X" ? "-" : "0";
      html += `<tr><td>${m}</td>`;
      for (const b of bits) html += `<td>${b}</td>`;
      html += `<td><button type="button" class="tt-toggle ${cls}" data-m="${m}">${disp}</button></td></tr>`;
    }
    html += `</tbody></table>`;
    wrap.innerHTML = html;

    wrap.querySelectorAll(".tt-toggle").forEach((btn) => {
      btn.addEventListener("click", () => {
        const m = Number(btn.dataset.m);
        const chars = $("inp-truth").value.replace(/[\s,_]/g, "").split("");
        const cur = chars[m];
        chars[m] = cur === "0" ? "1" : cur === "1" ? "-" : "0";
        $("inp-truth").value = chars.join("");
        renderTruthGrid();
      });
    });
  }

  // ==================== Payload Construction ====================
  function buildPayload() {
    const cost = {
      NAND: [Number($("cost-nand-a").value) || 0, Number($("cost-nand-b").value) || 0],
      NOR: [Number($("cost-nor-a").value) || 0, Number($("cost-nor-b").value) || 0],
      AND: [Number($("cost-and-a").value) || 0, Number($("cost-and-b").value) || 0],
      OR: [Number($("cost-or-a").value) || 0, Number($("cost-or-b").value) || 0],
      NOT: [0, 2],
    };
    const faninRaw = $("inp-fanin").value.trim();
    const base = {
      form: state.form,
      method: $("inp-method").value,
      library: state.library,
      max_fanin: faninRaw ? Number(faninRaw) : null,
      hazard: $("inp-hazard").checked,
      cost,
    };
    if (state.mode === "minterms") {
      return {
        ...base,
        mode: state.termKind,
        n: Number($("inp-n").value),
        var_names: $("inp-vars").value.trim(),
        terms: $("inp-terms").value.trim(),
        dont_cares: $("inp-dc").value.trim(),
      };
    }
    if (state.mode === "truth") {
      return {
        ...base,
        mode: "truth",
        truth: $("inp-truth").value.trim(),
      };
    }
    if (state.mode === "expr") {
      return {
        ...base,
        mode: "expr",
        expr: $("inp-expr").value,
        single_letter: $("inp-single-letter").checked,
      };
    }
    return {
      ...base,
      mode: "pla",
      pla: $("inp-pla").value,
    };
  }

  // ==================== Rendering Results ====================
  function showError(msg) {
    const el = $("error-banner");
    el.textContent = msg;
    el.classList.add("show");
  }

  function clearError() {
    $("error-banner").classList.remove("show");
    $("error-banner").textContent = "";
  }

  function renderSynthesis(res) {
    state.lastResult = res;
    if (state.activeOutputIdx >= res.outputs.length) state.activeOutputIdx = 0;

    // 1. Summary expression(s)
    const sumExpr = $("sum-expr");
    if (res.outputs.length === 1) {
      const o = res.outputs[0];
      sumExpr.innerHTML = `<span class="expr-out-name">${esc(o.name)}</span> = ${esc(o.expression)}`;
    } else {
      sumExpr.innerHTML = res.outputs
        .map((o) => `<div class="expr-row"><span class="expr-out-name">${esc(o.name)}</span><span>= ${esc(o.expression)}</span></div>`)
        .join("");
    }

    // 2. Status badges
    const allOpt = res.outputs.every((o) => o.optimal);
    const maxGap = Math.max(...res.outputs.map((o) => o.gap_percent || 0));
    const badges = [];
    if (allOpt) {
      badges.push(`<span class="badge badge-ok">✓ Tối ưu đã chứng nhận</span>`);
    } else {
      badges.push(`<span class="badge badge-warn">≈ Nghiệm khả thi · gap ${maxGap}%</span>`);
    }
    if (res.verified && res.verified.verified) {
      badges.push(`<span class="badge badge-ok">✓ Kiểm chứng ${res.verified.checked_points} điểm</span>`);
    } else {
      badges.push(`<span class="badge badge-danger">✗ Kiểm chứng lỗi</span>`);
    }
    badges.push(`<span class="badge badge-neutral">${esc(res.form)} · ${esc(res.library)}</span>`);
    $("sum-badges").innerHTML = badges.join("");

    // 3. Metrics strip
    const totalLits = res.outputs.reduce((a, o) => a + o.literals, 0);
    const totalCanonLits = res.outputs.reduce((a, o) => a + o.canonical_literals, 0);
    const pctSaved = totalCanonLits > 0 ? Math.round((1 - totalLits / totalCanonLits) * 100) : 0;
    $("met-lits").textContent = `${totalLits}`;
    $("met-lits-sub").textContent =
      totalCanonLits > 0 ? `giảm ${pctSaved}% so với ${totalCanonLits} (chuẩn tắc)` : "hàm hằng";

    const st = res.circuit.stats;
    $("met-gates").textContent = `${st.gates} / ${st.inputs}`;
    $("met-gates-sub").textContent =
      res.m > 1 ? `chia sẻ: ${res.multi.shared_gate_count} tích (độc lập ${res.multi.independent_gate_count})` : "cổng / tổng fan-in";
    $("met-depth").textContent = `${st.depth}`;
    $("met-time").textContent = `${res.elapsed_ms} ms`;
    $("met-cost").textContent = `${st.cost}`;
    $("met-lib-sub").textContent = `transistor (${res.library})`;

    // 4. Library comparison pills (click to switch instantly!)
    const cmp = res.circuit.comparison;
    const minCost = Math.min(cmp.AON.cost, cmp.NAND.cost, cmp.NOR.cost);
    const cmpHtml = ["AON", "NAND", "NOR"]
      .map((lib) => {
        const isBest = cmp[lib].cost === minCost;
        const isAct = lib === res.library;
        return `<button type="button" class="lib-pill ${isAct ? "active" : ""} ${isBest ? "best" : ""}" data-lib-switch="${lib}">${lib}: ${cmp[lib].cost}T (${cmp[lib].gates} cổng)</button>`;
      })
      .join("");
    $("lib-compare").innerHTML = `<span>So sánh thư viện:</span>${cmpHtml}`;
    $("lib-compare").querySelectorAll("[data-lib-switch]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.library = btn.dataset.libSwitch;
        syncLibraryButtons();
        runSynthesize();
      });
    });

    // 5. Multi-output selector
    const sw = $("output-switcher");
    if (res.outputs.length > 1) {
      sw.classList.add("show");
      $("output-chips").innerHTML = res.outputs
        .map(
          (o, idx) =>
            `<button type="button" class="out-chip ${idx === state.activeOutputIdx ? "active" : ""}" data-oidx="${idx}">${esc(o.name)}</button>`
        )
        .join("");
      $("output-chips").querySelectorAll(".out-chip").forEach((b) => {
        b.addEventListener("click", () => {
          state.activeOutputIdx = Number(b.dataset.oidx);
          renderActiveOutputTabs(res);
          $("output-chips").querySelectorAll(".out-chip").forEach((x, i) => x.classList.toggle("active", i === state.activeOutputIdx));
        });
      });
    } else {
      sw.classList.remove("show");
    }

    // 6. Render Schematic & Verilog (whole multi-output circuit)
    $("schematic-title").textContent = `Sơ đồ mạch (${res.library}${res.max_fanin ? `, fan-in ≤ ${res.max_fanin}` : ""})`;
    $("schematic-stage").innerHTML = res.circuit.schematic_svg;
    applySchematicZoom();
    const bd = st.breakdown || {};
    $("gate-breakdown").innerHTML = Object.entries(bd)
      .map(([k, v]) => `<span class="badge badge-neutral">${esc(k)}: ${v}</span>`)
      .join("");

    $("verilog-code").innerHTML = highlightVerilog(res.circuit.verilog);
    $("tb-code").innerHTML = highlightVerilog(res.circuit.testbench);

    // 7. Render per-output tabs (K-map, QM, Cover, Hazard)
    renderActiveOutputTabs(res);
  }

  function renderActiveOutputTabs(res) {
    const out = res.outputs[state.activeOutputIdx];
    if (!out) return;

    // --- Tab 1: Karnaugh Map ---
    const kmStage = $("kmap-stage");
    if (out.kmap_svg) {
      kmStage.innerHTML = out.kmap_svg;
      bindKmapHover(kmStage);
    } else {
      kmStage.innerHTML = `<div class="empty-note">Bìa Karnaugh chỉ hiển thị tối đa 6 biến (hàm hiện có n = ${res.n}). Xem bảng gộp và bảng phủ ở thẻ kế bên.</div>`;
    }

    // --- Tab 2: Quine-McCluskey Steps ---
    $("qm-pi-count").textContent = `${out.primes.length} PI`;
    const qmWrap = $("qm-container");
    if (!out.qm_columns || out.qm_columns.length === 0) {
      qmWrap.innerHTML = `<div class="empty-note">Hàm hằng hoặc vượt ngưỡng hiển thị bảng gộp từng bước (n > 10). Tìm được ${out.primes.length} implicant nguyên tố.</div>`;
    } else {
      let html = `<div class="qm-scroll">`;
      for (const col of out.qm_columns) {
        html += `<div class="qm-col"><div class="qm-col-head"><span>Vòng ${col.round}</span><span>${col.literals} từ tố</span></div>`;
        for (const g of col.groups) {
          html += `<div class="qm-group-sep">Nhóm ${g.ones} bit 1</div>`;
          for (const e of g.entries) {
            const cls = e.is_prime ? "prime" : e.merged ? "merged" : "";
            const mts = e.minterms.slice(0, 6).join(",") + (e.minterms.length > 6 ? "…" : "");
            html += `<div class="qm-row ${cls}"><span class="qm-pat">${esc(e.pattern)}${e.is_prime ? " ★" : ""}</span><span class="qm-mts">${esc(mts)}</span></div>`;
          }
        }
        html += `</div>`;
      }
      html += `</div>`;
      qmWrap.innerHTML = html;
    }

    // --- Tab 3: Cover Table ---
    const certHtml = [
      `<span class="cert-item">Phương pháp: <strong>${esc(out.method)}</strong></span>`,
      `<span class="cert-item">LB / UB: <strong>${out.lower_bound} / ${out.upper_bound}</strong> từ tố</span>`,
      `<span class="cert-item">Gap: <strong>${out.gap_percent}%</strong></span>`,
      out.nodes ? `<span class="cert-item">Nút nhánh cận: <strong>${out.nodes}</strong></span>` : "",
      out.lb_root_lagrangian ? `<span class="cert-item">LB Lagrange: <strong>${out.lb_root_lagrangian}</strong></span>` : "",
      `<span class="cert-item">Thời gian phủ: <strong>${out.cover_elapsed_ms} ms</strong></span>`,
    ]
      .filter(Boolean)
      .join("");
    $("cover-cert").innerHTML = certHtml;

    const tblWrap = $("cover-table-wrap");
    if (out.cover_matrix && out.cover_matrix.length > 0 && out.on_minterms.length > 0) {
      let th = `<thead><tr><th>PI</th><th>Dạng nhị phân</th><th>Biểu thức</th>`;
      for (const m of out.on_minterms) th += `<th class="center">${m}</th>`;
      th += `</tr></thead>`;
      let tb = `<tbody>`;
      for (let r = 0; r < out.primes.length; r++) {
        const p = out.primes[r];
        const cls = p.essential ? "row-essential" : p.selected ? "row-selected" : "";
        const mark = p.essential ? "★" : p.selected ? "✓" : "";
        tb += `<tr class="${cls}">`;
        tb += `<td class="mono-cell" style="white-space:nowrap;">${mark} P${r + 1}</td>`;
        tb += `<td class="mono-cell">${esc(p.pattern)}</td>`;
        tb += `<td class="mono-cell"><strong>${esc(p.expr)}</strong></td>`;
        const row = out.cover_matrix[r] || [];
        for (const v of row) {
          tb += `<td class="center mono-cell">${v ? "×" : ""}</td>`;
        }
        tb += `</tr>`;
      }
      tb += `</tbody>`;
      tblWrap.innerHTML = `<table class="data-table">${th}${tb}</table>`;
    } else if (out.primes.length > 0) {
      tblWrap.innerHTML = `<div class="empty-note">Bảng phủ có ${out.primes.length} hàng × ${out.on_count} cột (ẩn ma trận lớn để giữ giao diện mượt). Đã chọn ${out.terms} hội sơ cấp.</div>`;
    } else {
      tblWrap.innerHTML = `<div class="empty-note">Hàm hằng — không cần bảng phủ.</div>`;
    }

    // Equivalent alternatives (Petrick)
    const altWrap = $("cover-alts-wrap");
    if (out.alternatives && out.alternatives.length > 1) {
      altWrap.innerHTML = `
        <div style="margin-top:14px;font-size:12.5px;font-weight:700;">Các dạng tối thiểu tương đương (${out.alternatives.length} phương án từ Petrick):</div>
        <div class="alts-list">${out.alternatives.map((a) => `<span class="alt-chip">${esc(out.name)} = ${esc(a)}</span>`).join("")}</div>`;
    } else {
      altWrap.innerHTML = "";
    }

    // Reduction log
    const logWrap = $("cover-log-wrap");
    if (out.reduction_log && out.reduction_log.length > 0) {
      logWrap.innerHTML = `
        <div style="margin-top:14px;font-size:12.5px;font-weight:700;">Nhật ký rút gọn bảng phủ (Bổ đề 4.3):</div>
        <ol class="log-list">${out.reduction_log.slice(0, 40).map((s) => `<li>${esc(s)}</li>`).join("")}</ol>`;
    } else {
      logWrap.innerHTML = "";
    }

    // --- Tab 6: Static-1 Hazard & Waveform ---
    renderHazardTab(res, out);
  }

  function bindKmapHover(container) {
    const loops = container.querySelectorAll(".km-loop");
    const items = container.querySelectorAll(".km-leg-item");
    function highlight(groupId) {
      loops.forEach((l) => {
        const match = groupId === null || l.dataset.group === groupId;
        l.style.opacity = match ? "1" : "0.18";
        l.style.strokeWidth = groupId !== null && match ? "3.4" : "2.4";
      });
    }
    items.forEach((el) => {
      el.addEventListener("mouseenter", () => highlight(el.dataset.group));
      el.addEventListener("mouseleave", () => highlight(null));
    });
    loops.forEach((el) => {
      el.addEventListener("mouseenter", () => highlight(el.dataset.group));
      el.addEventListener("mouseleave", () => highlight(null));
    });
  }

  function renderHazardTab(res, out) {
    const hzSum = $("hazard-summary");
    const simCtrls = $("sim-controls");
    const waveGrid = $("wave-grid");
    const listWrap = $("hazard-list-wrap");

    if (res.form !== "SOP") {
      hzSum.innerHTML = `<div class="empty-note">Phân tích chạy đua tĩnh-1 áp dụng cho dạng <strong>SOP</strong>. Hãy chuyển sang SOP để kiểm tra hazard và mô phỏng xung nhiễu.</div>`;
      simCtrls.style.display = "none";
      waveGrid.innerHTML = "";
      listWrap.innerHTML = "";
      return;
    }
    if (!out.hazard) {
      hzSum.innerHTML = `<div class="empty-note">Bật ô “Phân tích chạy đua tĩnh-1” ở cột trái (hỗ trợ n ≤ 8) để kiểm tra.</div>`;
      simCtrls.style.display = "none";
      waveGrid.innerHTML = "";
      listWrap.innerHTML = "";
      return;
    }

    const hz = out.hazard;
    const statusBadge = hz.has_hazard
      ? `<span class="badge badge-danger">Phát hiện ${hz.hazard_count} hazard tĩnh-1</span>`
      : `<span class="badge badge-ok">✓ Không có hazard tĩnh-1</span>`;
    const addedInfo =
      hz.added_terms && hz.added_terms.length > 0
        ? `<div class="field-hint" style="margin-top:6px;">Hội sơ cấp đồng thuận được thêm: <code>${esc(hz.added_terms.join(", "))}</code></div>`
        : "";

    hzSum.innerHTML = `
      <div class="toolbar-row">
        <h3>Phân tích chạy đua tĩnh-1 (Định lý Eichelberger 2.10)</h3>
        ${statusBadge}
      </div>
      <div class="hazard-compare">
        <div class="hz-box">
          <div class="hz-title">Dạng tối thiểu (${out.literals} từ tố, ${out.terms} tích)</div>
          <div class="hz-expr">${esc(out.expression)}</div>
        </div>
        <div class="hz-box">
          <div class="hz-title">Dạng không chạy đua (${hz.hazard_free_literals} từ tố, ${hz.hazard_free_terms} tích)</div>
          <div class="hz-expr" style="color:var(--ok);">${esc(hz.hazard_free_expression)}</div>
          ${addedInfo}
        </div>
      </div>`;

    // Initialize input vector values for waveform simulation
    const vnames = res.var_names;
    if (hz.hazards && hz.hazards.length > 0) {
      const first = hz.hazards[0];
      const needReset = vnames.some((v) => !(v in state.simValues));
      if (needReset) {
        for (let i = 0; i < vnames.length; i++) {
          state.simValues[vnames[i]] = first.b_bits[i] === "1" ? 1 : 0;
        }
      }
    } else {
      for (const v of vnames) {
        if (!(v in state.simValues)) state.simValues[v] = 1;
      }
    }

    simCtrls.style.display = "flex";
    $("sim-vec-btns").innerHTML = vnames
      .map((v) => {
        const val = state.simValues[v] ? 1 : 0;
        return `<button type="button" class="vec-toggle ${val ? "is-1" : ""}" data-vec="${esc(v)}">${esc(v)} = ${val}</button>`;
      })
      .join("");
    $("sim-toggle-btns").innerHTML = vnames
      .map((v) => `<button type="button" class="btn-secondary" data-toggle="${esc(v)}">Đảo ${esc(v)}</button>`)
      .join("");

    $("sim-vec-btns").querySelectorAll(".vec-toggle").forEach((b) => {
      b.addEventListener("click", () => {
        const v = b.dataset.vec;
        state.simValues[v] = state.simValues[v] ? 0 : 1;
        b.textContent = `${v} = ${state.simValues[v]}`;
        b.classList.toggle("is-1", !!state.simValues[v]);
      });
    });
    $("sim-toggle-btns").querySelectorAll("[data-toggle]").forEach((b) => {
      b.addEventListener("click", () => runWaveformSim(b.dataset.toggle));
    });

    if (hz.hazards && hz.hazards.length > 0) {
      listWrap.innerHTML = `
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Cặp minterm kề (a, b)</th><th>Biến chuyển đổi</th><th>Trạng thái nhị phân</th><th></th></tr></thead>
            <tbody>
              ${hz.hazards
                .slice(0, 12)
                .map(
                  (h) => `<tr>
                    <td class="mono-cell">(${h.a}, ${h.b})</td>
                    <td class="mono-cell"><strong>${esc(h.var_name)}</strong></td>
                    <td class="mono-cell">${esc(h.b_bits)} → ${esc(h.a_bits)}</td>
                    <td style="text-align:right;"><button type="button" class="btn-secondary" data-sim-pair="${esc(h.b_bits)}" data-sim-var="${esc(h.var_name)}">Mô phỏng</button></td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>`;
      listWrap.querySelectorAll("[data-sim-pair]").forEach((b) => {
        b.addEventListener("click", () => {
          const bits = b.dataset.simPair;
          for (let i = 0; i < vnames.length; i++) {
            state.simValues[vnames[i]] = bits[i] === "1" ? 1 : 0;
          }
          renderHazardTab(res, out);
          runWaveformSim(b.dataset.simVar);
        });
      });
    } else {
      listWrap.innerHTML = "";
    }
  }

  async function runWaveformSim(toggleVar) {
    if (!state.lastPayload) return;
    try {
      const data = await invokeService("simulate", {
        ...state.lastPayload,
        output_index: state.activeOutputIdx,
        toggle_var: toggleVar,
        values: state.simValues,
      });
      const minBadge = data.minimal.has_glitch
        ? `<span class="badge badge-danger">Có xung nhiễu!</span>`
        : `<span class="badge badge-ok">Không nhiễu</span>`;
      const hfBadge = data.hazard_free.has_glitch
        ? `<span class="badge badge-danger">Có xung nhiễu</span>`
        : `<span class="badge badge-ok">✓ Ổn định</span>`;

      $("wave-grid").innerHTML = `
        <div class="wave-card">
          <div class="wave-card-head">
            <span>Mạch tối thiểu (${esc(toggleVar)}: ${data.from_val} → ${data.to_val})</span>
            ${minBadge}
          </div>
          ${data.minimal.svg}
        </div>
        <div class="wave-card">
          <div class="wave-card-head">
            <span>Mạch không chạy đua</span>
            ${hfBadge}
          </div>
          ${data.hazard_free.svg}
        </div>`;
    } catch (err) {
      showError(err.message);
    }
  }

  function applySchematicZoom() {
    const svg = $("schematic-stage").querySelector("svg");
    if (svg) svg.style.transform = `scale(${state.schematicZoom})`;
    $("btn-zoom-reset").textContent = `${Math.round(state.schematicZoom * 100)}%`;
  }

  // ==================== Core Actions ====================
  async function runSynthesize() {
    clearError();
    const btn = $("btn-synthesize");
    btn.disabled = true;
    const origText = btn.innerHTML;
    btn.innerHTML = "Đang tổng hợp…";
    try {
      const payload = buildPayload();
      state.lastPayload = payload;
      const res = await invokeService("synthesize", payload);
      renderSynthesis(res);
    } catch (err) {
      showError(err.message || String(err));
    } finally {
      btn.disabled = false;
      btn.innerHTML = origText;
    }
  }

  async function applyPreset(key) {
    const p = PRESETS[key];
    if (!p) return;
    setMode(p.mode);
    if (p.mode === "minterms") {
      $("inp-n").value = p.n;
      $("inp-vars").value = p.vars;
      state.termKind = p.termKind || "minterms";
      syncTermKindButtons();
      $("inp-terms").value = p.terms;
      $("inp-dc").value = p.dc || "";
    } else if (p.mode === "expr") {
      $("inp-expr").value = p.expr;
      $("inp-single-letter").checked = !!p.singleLetter;
    } else if (p.mode === "pla") {
      try {
        const resp = await fetch(p.plaPath);
        if (resp.ok) $("inp-pla").value = await resp.text();
      } catch (_) {
        showError("Không tải được tệp mẫu PLA.");
      }
    }
    state.form = p.form || "SOP";
    state.library = p.library || "NAND";
    state.simValues = p.simValues ? { ...p.simValues } : {};
    syncFormButtons();
    syncLibraryButtons();
    await runSynthesize();
    if (p.openTab) switchResultTab(p.openTab);
    if (p.toggleVar) runWaveformSim(p.toggleVar);
  }

  // ==================== Benchmarks & Lean 4 ====================
  function renderMcncTable() {
    let html = `<table class="data-table">
      <thead>
        <tr>
          <th>Mạch</th><th class="center">n</th><th class="center">m</th>
          <th class="center">LS (1-out)</th><th class="center">LB</th><th class="center">ESP</th>
          <th class="center">MO LS</th><th class="center">MO ESP</th>
          <th class="center">AON (T)</th><th class="center">NAND (T)</th><th class="center">NOR (T)</th>
        </tr>
      </thead><tbody>`;
    for (const r of MCNC_TABLE) {
      const [name, n, m, ls, lb, esp, mols, moesp, aon, nand, nor, better] = r;
      html += `<tr>
        <td class="mono-cell"><strong>${esc(name)}</strong></td>
        <td class="center mono-cell">${n}</td><td class="center mono-cell">${m}</td>
        <td class="center mono-cell">${better ? `<strong style="color:var(--ok);">${ls}</strong>` : ls}</td>
        <td class="center mono-cell">${lb}</td><td class="center mono-cell">${esp}</td>
        <td class="center mono-cell">${mols}</td><td class="center mono-cell">${moesp}</td>
        <td class="center mono-cell">${aon}</td><td class="center mono-cell">${nand}</td><td class="center mono-cell">${nor}</td>
      </tr>`;
    }
    html += `</tbody></table>`;
    $("mcnc-table-wrap").innerHTML = html;
  }

  function renderBenchChart(rows) {
    const w = 520, h = 220, padL = 52, padR = 20, padT = 22, padB = 34;
    const maxVal = Math.max(...rows.map((r) => Math.max(r.hash_ms, r.naive_ms || 0)), 0.1);
    const barGroupW = (w - padL - padR) / rows.length;
    const bw = Math.min(20, barGroupW * 0.34);

    let svg = `<svg viewBox="0 0 ${w} ${h}" width="100%" role="img" aria-label="Biểu đồ so sánh hiệu năng QM">`;
    svg += `<line x1="${padL}" y1="${padT}" x2="${padL}" y2="${h - padB}" stroke="#94A3B8"/>`;
    svg += `<line x1="${padL}" y1="${h - padB}" x2="${w - padR}" y2="${h - padB}" stroke="#94A3B8"/>`;
    for (let i = 0; i <= 4; i++) {
      const y = h - padB - (i / 4) * (h - padT - padB);
      const val = ((i / 4) * maxVal).toFixed(maxVal < 2 ? 2 : 1);
      svg += `<line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="#E2E8F0"/>`;
      svg += `<text x="${padL - 6}" y="${y + 4}" text-anchor="end" font-size="10" fill="#64748B" font-family="JetBrains Mono,monospace">${val}</text>`;
    }
    rows.forEach((r, idx) => {
      const gx = padL + idx * barGroupW + barGroupW / 2;
      const fh = (r.hash_ms / maxVal) * (h - padT - padB);
      svg += `<rect x="${gx - bw - 1}" y="${h - padB - fh}" width="${bw}" height="${Math.max(2, fh)}" fill="#1D4ED8" rx="3"/>`;
      if (r.naive_ms != null) {
        const nh = (r.naive_ms / maxVal) * (h - padT - padB);
        svg += `<rect x="${gx + 1}" y="${h - padB - nh}" width="${bw}" height="${Math.max(2, nh)}" fill="#94A3B8" rx="3"/>`;
      }
      svg += `<text x="${gx}" y="${h - 14}" text-anchor="middle" font-size="11" fill="#334155" font-family="JetBrains Mono,monospace">n=${r.n}</text>`;
    });
    svg += `<rect x="${w - 205}" y="6" width="10" height="10" fill="#1D4ED8" rx="2"/><text x="${w - 190}" y="15" font-size="11" fill="#334155">Bảng băm (TT 1)</text>`;
    svg += `<rect x="${w - 95}" y="6" width="10" height="10" fill="#94A3B8" rx="2"/><text x="${w - 80}" y="15" font-size="11" fill="#334155">TT 6.1</text>`;
    svg += `</svg>`;
    $("bench-chart-qm").innerHTML = svg;
  }

  async function runBenchmark() {
    const btn = $("btn-run-bench");
    btn.disabled = true;
    btn.textContent = "Đang chạy thực nghiệm…";
    try {
      const data = await invokeService("benchmark", { max_n: 9, seed: 20261216 });
      renderBenchChart(data.qm_comparison);
      $("bench-table-qm").innerHTML = `
        <table class="data-table">
          <thead><tr><th>n</th><th>Minterm</th><th>|PI|</th><th>Bảng băm (ms)</th><th>TT 6.1 (ms)</th><th>Tăng tốc</th></tr></thead>
          <tbody>${data.qm_comparison
            .map(
              (r) => `<tr>
                <td class="mono-cell">${r.n}</td><td class="mono-cell">${r.minterms}</td><td class="mono-cell">${r.primes}</td>
                <td class="mono-cell"><strong>${r.hash_ms}</strong></td>
                <td class="mono-cell">${r.naive_ms ?? "—"}</td>
                <td class="mono-cell" style="color:var(--ok);font-weight:700;">${r.speedup ? r.speedup + "×" : "—"}</td>
              </tr>`
            )
            .join("")}</tbody>
        </table>`;
      $("bench-table-tn").innerHTML = `
        <table class="data-table">
          <thead><tr><th>n</th><th>|PI| (QM)</th><th>n!/((n/3)!)³</th><th>|PI|/(3ⁿ/n)</th><th>Thời gian</th></tr></thead>
          <tbody>${data.lower_bound_family
            .map(
              (r) => `<tr>
                <td class="mono-cell">${r.n}</td><td class="mono-cell">${r.primes_qm}</td>
                <td class="mono-cell">${r.formula}</td><td class="mono-cell">${r.ratio}</td>
                <td class="mono-cell">${r.time_ms} ms</td>
              </tr>`
            )
            .join("")}</tbody>
        </table>`;
      showToast("Hoàn tất benchmark trực tiếp!");
    } catch (err) {
      showToast("Lỗi benchmark: " + err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "Chạy benchmark trực tiếp (SEED = 20261216)";
    }
  }

  async function loadLeanCode() {
    if (state.leanLoaded) return;
    try {
      let code = "";
      if (state.engine === "fastapi") {
        const r = await fetch("/api/lean");
        if (r.ok) {
          const d = await r.json();
          code = d.code || "";
        }
      }
      if (!code) {
        const r = await fetch("lean/LogicSynth.lean");
        if (r.ok) code = await r.text();
      }
      state.leanCode = code || "// Không tìm thấy lean/LogicSynth.lean";
      $("lean-code").innerHTML = highlightLean(state.leanCode);
      state.leanLoaded = true;
    } catch (err) {
      $("lean-code").textContent = "// Lỗi tải tệp Lean 4: " + err.message;
    }
  }

  // ==================== UI Switching & Event Wiring ====================
  function setMode(mode) {
    state.mode = mode;
    document.querySelectorAll(".mode-tab").forEach((b) => b.classList.toggle("active", b.dataset.mode === mode));
    document.querySelectorAll(".mode-pane").forEach((p) => p.classList.toggle("active", p.id === `pane-${mode}`));
    if (mode === "truth") renderTruthGrid();
  }

  function syncTermKindButtons() {
    document.querySelectorAll("[data-term-kind]").forEach((b) => b.classList.toggle("active", b.dataset.termKind === state.termKind));
    $("lbl-terms").textContent = state.termKind === "minterms" ? "Danh sách minterm" : "Danh sách maxterm";
  }

  function syncFormButtons() {
    document.querySelectorAll("[data-form]").forEach((b) => b.classList.toggle("active", b.dataset.form === state.form));
  }

  function syncLibraryButtons() {
    document.querySelectorAll("[data-lib]").forEach((b) => b.classList.toggle("active", b.dataset.lib === state.library));
  }

  function switchResultTab(tabName) {
    document.querySelectorAll(".res-tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
    document.querySelectorAll(".tab-body").forEach((p) => p.classList.toggle("active", p.id === `pane-${tabName}`));
  }

  function wireEvents() {
    // Top navigation views
    document.querySelectorAll(".nav-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const v = btn.dataset.view;
        document.querySelectorAll(".nav-btn").forEach((x) => x.classList.toggle("active", x === btn));
        document.querySelectorAll(".view-panel").forEach((p) => p.classList.toggle("active", p.id === `view-${v}`));
        if (v === "lean") loadLeanCode();
      });
    });

    // Presets
    document.querySelectorAll(".preset-chip").forEach((chip) => {
      chip.addEventListener("click", () => applyPreset(chip.dataset.preset));
    });

    // Mode tabs
    document.querySelectorAll(".mode-tab").forEach((tab) => {
      tab.addEventListener("click", () => setMode(tab.dataset.mode));
    });

    // Minterm / Maxterm toggle
    document.querySelectorAll("[data-term-kind]").forEach((b) => {
      b.addEventListener("click", () => {
        state.termKind = b.dataset.termKind;
        syncTermKindButtons();
      });
    });

    // Truth string live sync
    $("inp-truth").addEventListener("input", renderTruthGrid);

    // Variable count auto-updates default names
    $("inp-n").addEventListener("change", () => {
      const n = Math.max(1, Math.min(16, Number($("inp-n").value) || 4));
      $("inp-n").value = n;
      if (n <= 4) $("inp-vars").value = ["w", "x", "y", "z"].slice(4 - n).join(",");
      else if (n <= 6) $("inp-vars").value = "abcdef".slice(0, n).split("").join(",");
      else $("inp-vars").value = Array.from({ length: n }, (_, i) => `x${i + 1}`).join(",");
    });

    // Symbol toolbar insertion
    document.querySelectorAll(".sym-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const ta = $("inp-expr");
        const sym = btn.dataset.sym;
        const start = ta.selectionStart || 0;
        const end = ta.selectionEnd || 0;
        ta.value = ta.value.slice(0, start) + sym + ta.value.slice(end);
        ta.focus();
        ta.selectionStart = ta.selectionEnd = start + sym.length;
      });
    });

    // Form & Library toggles
    document.querySelectorAll("[data-form]").forEach((b) => {
      b.addEventListener("click", () => {
        state.form = b.dataset.form;
        syncFormButtons();
        if (state.lastResult) runSynthesize();
      });
    });
    document.querySelectorAll("[data-lib]").forEach((b) => {
      b.addEventListener("click", () => {
        state.library = b.dataset.lib;
        syncLibraryButtons();
        if (state.lastResult) runSynthesize();
      });
    });

    // Result tabs
    document.querySelectorAll(".res-tab").forEach((tab) => {
      tab.addEventListener("click", () => switchResultTab(tab.dataset.tab));
    });

    // Synthesize button + Ctrl+Enter
    $("btn-synthesize").addEventListener("click", runSynthesize);
    document.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        runSynthesize();
      }
    });

    // Zoom & downloads
    $("btn-zoom-in").addEventListener("click", () => {
      state.schematicZoom = Math.min(2.4, state.schematicZoom + 0.15);
      applySchematicZoom();
    });
    $("btn-zoom-out").addEventListener("click", () => {
      state.schematicZoom = Math.max(0.5, state.schematicZoom - 0.15);
      applySchematicZoom();
    });
    $("btn-zoom-reset").addEventListener("click", () => {
      state.schematicZoom = 1.0;
      applySchematicZoom();
    });
    $("btn-dl-kmap").addEventListener("click", () => {
      const out = state.lastResult && state.lastResult.outputs[state.activeOutputIdx];
      if (out && out.kmap_svg) downloadFile(out.kmap_svg, `kmap_${out.name}.svg`, "image/svg+xml");
    });
    $("btn-dl-schematic").addEventListener("click", () => {
      if (state.lastResult) {
        downloadFile(state.lastResult.circuit.schematic_svg, `schematic_${state.lastResult.library.toLowerCase()}.svg`, "image/svg+xml");
      }
    });

    // Verilog Copy / Download
    $("btn-copy-verilog").addEventListener("click", () => {
      if (state.lastResult) copyText(state.lastResult.circuit.verilog, "Đã sao chép Verilog!");
    });
    $("btn-dl-verilog").addEventListener("click", () => {
      if (state.lastResult) downloadFile(state.lastResult.circuit.verilog, "logicsynth_circuit.v");
    });
    $("btn-copy-tb").addEventListener("click", () => {
      if (state.lastResult) copyText(state.lastResult.circuit.testbench, "Đã sao chép testbench!");
    });
    $("btn-dl-tb").addEventListener("click", () => {
      if (state.lastResult) downloadFile(state.lastResult.circuit.testbench, "tb_logicsynth_circuit.v");
    });

    // Lean Copy / Download
    $("btn-copy-lean").addEventListener("click", () => {
      if (state.leanCode) copyText(state.leanCode, "Đã sao chép mã Lean 4!");
    });
    $("btn-dl-lean").addEventListener("click", () => {
      if (state.leanCode) downloadFile(state.leanCode, "LogicSynth.lean");
    });

    // Benchmark
    $("btn-run-bench").addEventListener("click", runBenchmark);
  }

  // ==================== Boot ====================
  async function boot() {
    wireEvents();
    renderTruthGrid();
    renderMcncTable();
    try {
      await initEngine();
      // Auto-synthesize Example 6.6 immediately so the user sees a complete live demo!
      await runSynthesize();
    } catch (err) {
      setEngineBadge("error", "Lỗi khởi tạo");
      showError(err.message || "Không thể khởi tạo lõi LogicSynth");
    }
  }

  boot();
})();
