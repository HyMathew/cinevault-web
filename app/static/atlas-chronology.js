(() => {
  const section = document.querySelector("#liens-de-film");
  const details = section?.querySelector("[data-atlas-chronology]");
  if (!section || !details) return;

  const stage = details.querySelector("[data-chronology-stage]");
  const readout = details.querySelector("[data-chronology-readout]");
  const caption = details.querySelector("[data-chronology-caption]");
  const fallback = details.querySelector("[data-chronology-fallback]");
  if (!stage || !readout || !caption || !fallback) return;

  const reducedMotion = globalThis.matchMedia
    ? globalThis.matchMedia("(prefers-reduced-motion: reduce)")
    : { matches: false };
  const coarsePointer = globalThis.matchMedia("(any-pointer: coarse)");

  let d3Promise;
  let loadedD3 = null;
  let model = null;
  let activeKey = null;
  let lastWidth = 0;
  let resizeObserver = null;
  let mounting = false;

  function parseYear(raw) {
    const text = String(raw ?? "").trim();
    if (!/^\d{4}$/.test(text)) return null;
    const value = Number.parseInt(text, 10);
    return Number.isInteger(value) && value >= 1800 && value <= 2200 ? value : null;
  }

  function truncate(text, maxChars) {
    const chars = Array.from(text);
    return chars.length > maxChars ? `${chars.slice(0, maxChars - 1).join("")}…` : text;
  }

  function formatDeltaShort(delta) {
    if (delta === 0) return "même année";
    const abs = Math.abs(delta);
    return `${delta > 0 ? "+" : "−"}${abs} an${abs > 1 ? "s" : ""}`;
  }

  function formatDeltaLong(delta, pivotYear) {
    if (delta === 0) return `même année que le film de départ (${pivotYear})`;
    const abs = Math.abs(delta);
    const unit = abs > 1 ? "ans" : "an";
    return delta < 0
      ? `${abs} ${unit} plus ancien que ${pivotYear}`
      : `${abs} ${unit} plus récent que ${pivotYear}`;
  }

  function formatCue(node) {
    if (node.role === "pivot") return "◆ Départ";
    if (node.category === "older") return `■ ${formatDeltaShort(node.delta)}`;
    if (node.category === "same") return "◎ même année";
    return `● ${formatDeltaShort(node.delta)}`;
  }

  function readModel(root) {
    const pivotEl = root.querySelector('[data-chronology-role="pivot"]');
    if (!pivotEl) return null;
    const pivotYear = parseYear(pivotEl.dataset.chronologyYear);
    const pivotTitle = (pivotEl.dataset.chronologyTitle || "").trim();
    if (pivotYear === null || !pivotTitle) return null;

    const pivot = {
      key: pivotEl.dataset.chronologyKey || "pivot",
      role: "pivot",
      category: "pivot",
      title: pivotTitle,
      year: pivotYear,
      delta: 0,
      index: -1,
      element: pivotEl,
      targetLink: pivotEl.querySelector("a[href]"),
    };

    const neighbors = [];
    const undated = [];
    root.querySelectorAll('[data-chronology-role="neighbor"]').forEach((el, index) => {
      const title = (el.dataset.chronologyTitle || "").trim();
      const year = parseYear(el.dataset.chronologyYear);
      const key = el.dataset.chronologyKey || `neighbor:${index}`;
      if (year === null) {
        undated.push({ key, title, element: el });
        return;
      }
      const delta = year - pivotYear;
      neighbors.push({
        key,
        role: "neighbor",
        category: delta < 0 ? "older" : delta > 0 ? "newer" : "same",
        title,
        year,
        delta,
        index,
        element: el,
        targetLink: el.querySelector("h4 a[href]") || el.querySelector("a[href]"),
      });
    });

    return neighbors.length ? { pivot, neighbors, undated } : null;
  }

  function loadD3(rawUrl) {
    if (globalThis.d3 && typeof globalThis.d3.scaleLinear === "function") {
      return Promise.resolve(globalThis.d3);
    }
    if (!d3Promise) {
      d3Promise = new Promise((resolve, reject) => {
        let src;
        try {
          const parsed = new URL(rawUrl || "", location.href);
          if (parsed.origin !== location.origin) {
            reject(new Error("Source D3 hors origine."));
            return;
          }
          src = parsed.href;
        } catch {
          reject(new Error("Adresse D3 invalide."));
          return;
        }
        const script = document.createElement("script");
        script.src = src;
        script.async = true;
        script.addEventListener("load", () => {
          if (globalThis.d3 && typeof globalThis.d3.scaleLinear === "function") {
            resolve(globalThis.d3);
          } else {
            script.remove();
            reject(new Error("Module D3 incomplet."));
          }
        }, { once: true });
        script.addEventListener("error", () => {
          script.remove();
          reject(new Error("Échec de chargement D3."));
        }, { once: true });
        document.head.append(script);
      }).catch(error => {
        d3Promise = undefined;
        throw error;
      });
    }
    return d3Promise;
  }

  function clearListHighlights() {
    section.querySelectorAll(".is-chronology-highlighted").forEach(el => {
      el.classList.remove("is-chronology-highlighted");
    });
  }

  function highlightNode(node, announce = true) {
    if (!node) return;
    activeKey = node.key;
    clearListHighlights();
    if (node.role === "neighbor" && node.element) {
      node.element.classList.add("is-chronology-highlighted");
    }
    const svg = stage.querySelector("svg");
    if (svg) {
      svg.querySelectorAll(".atlas-chrono-node").forEach(group => {
        const isCurrent = group.dataset.nodeKey === node.key;
        group.setAttribute("tabindex", isCurrent ? "0" : "-1");
        group.classList.toggle("is-active", isCurrent);
      });
      svg.querySelectorAll(".atlas-chrono-gap").forEach(line => {
        line.classList.toggle("is-active", line.dataset.nodeKey === node.key);
      });
    }
    if (announce) {
      readout.dataset.activeCategory = node.category;
      readout.dataset.activeKey = node.key;
      readout.textContent = node.role === "pivot"
        ? `${formatCue(node)} · ${node.title} (${node.year}) — Entrée : carte du film de départ.`
        : `${formatCue(node)} · ${node.title} (${node.year}) — ${formatDeltaLong(node.delta, model.pivot.year)}. Entrée : carte du film.`;
    }
  }

  function jumpToNode(node) {
    highlightNode(node, true);
    if (!node.element) return;
    node.element.scrollIntoView({
      behavior: reducedMotion.matches ? "auto" : "smooth",
      block: "nearest",
    });
    if (node.targetLink) {
      node.targetLink.focus({ preventScroll: true });
    }
  }

  function computeTicks(d3, domainMin, domainMax, pivotYear, sameYearOnly, plotWidth) {
    if (sameYearOnly) return [domainMin, pivotYear, domainMax];
    const span = domainMax - domainMin;
    const measure = d3.scaleLinear().domain([domainMin, domainMax]).range([0, plotWidth]);
    const minGap = 48;
    const kept = [pivotYear];
    const canKeep = year => (
      !kept.includes(year) &&
      kept.every(existing => Math.abs(measure(year) - measure(existing)) >= minGap)
    );

    if (canKeep(domainMin)) kept.push(domainMin);
    if (canKeep(domainMax)) kept.push(domainMax);
    if (kept.length < 2) {
      const other = Math.abs(domainMax - pivotYear) >= Math.abs(pivotYear - domainMin)
        ? domainMax
        : domainMin;
      if (other !== pivotYear) kept.push(other);
    }

    const desired = Math.min(span + 1, Math.max(2, Math.floor(plotWidth / 64)), 8);
    const pool = span <= 8
      ? d3.range(domainMin, domainMax + 1, 1)
      : d3.ticks(domainMin, domainMax, desired).filter(Number.isInteger);
    for (const year of pool) {
      if (canKeep(year)) kept.push(year);
    }
    return kept.sort((a, b) => a - b);
  }

  function boxesOverlap(a, b, pad = 6) {
    return !(a.x2 + pad <= b.x1 || b.x2 + pad <= a.x1 || a.y2 + pad <= b.y1 || b.y2 + pad <= a.y1);
  }

  function estimateWidth(text, isBold = false) {
    return Array.from(text).length * (isBold ? 7.8 : 7.3) + 10;
  }

  function hitsObstacle(box, state) {
    if (box.x1 < 6 || box.x2 > state.width - 6 || box.y1 < state.minY || box.y2 > state.maxY) return true;
    if (state.occupied.some(other => boxesOverlap(box, other, 6))) return true;
    if (state.pivotX >= box.x1 - 9 && state.pivotX <= box.x2 + 9 && state.ruleBottom >= box.y1 - 4 && state.ruleTop <= box.y2 + 4) return true;
    if (state.connectors.some(s => s.y >= box.y1 - 7 && s.y <= box.y2 + 7 && s.x2 >= box.x1 - 5 && s.x1 <= box.x2 + 5)) return true;
    return state.nodes.some(n => n.x + 11 >= box.x1 && n.x - 11 <= box.x2 && n.y + 11 >= box.y1 && n.y - 11 <= box.y2);
  }

  function candidatePositions(item, width, w) {
    const out = [];
    if (item.category === "older") {
      out.push({ anchor: "end", x: item.x - 12, y: item.y + 4, box: { x1: item.x - 12 - w, x2: item.x - 12, y1: item.y - 8, y2: item.y + 6 } });
      if (item.lane === 0) {
        const sx = Math.max(6, item.x - 4);
        out.push({ anchor: "start", x: sx, y: item.y - 16, box: { x1: sx, x2: sx + w, y1: item.y - 28, y2: item.y - 13 } });
      }
    } else if (item.category === "newer") {
      out.push({ anchor: "start", x: item.x + 12, y: item.y + 4, box: { x1: item.x + 12, x2: item.x + 12 + w, y1: item.y - 8, y2: item.y + 6 } });
      if (item.lane === 0) {
        const ex = Math.min(width - 6, item.x + 4);
        out.push({ anchor: "end", x: ex, y: item.y - 16, box: { x1: ex - w, x2: ex, y1: item.y - 28, y2: item.y - 13 } });
      }
    } else {
      out.push(
        { anchor: "start", x: item.x + 13, y: item.y + 4, box: { x1: item.x + 13, x2: item.x + 13 + w, y1: item.y - 8, y2: item.y + 6 } },
        { anchor: "end", x: item.x - 13, y: item.y + 4, box: { x1: item.x - 13 - w, x2: item.x - 13, y1: item.y - 8, y2: item.y + 6 } }
      );
    }
    // Place edge labels above their marks without crossing the pivot rule.
    if (item.category === "older") {
      const x = Math.min(width - 6, item.x + 24);
      out.push({ anchor: "end", x, y: item.y - 16,
        box: { x1: x - w, x2: x, y1: item.y - 28, y2: item.y - 13 } });
    } else if (item.category === "newer") {
      const x = Math.max(6, item.x - 24);
      out.push({ anchor: "start", x, y: item.y - 16,
        box: { x1: x, x2: x + w, y1: item.y - 28, y2: item.y - 13 } });
    }
    const center = Math.max(6 + w / 2, Math.min(width - 6 - w / 2, item.x));
    out.push({ anchor: "middle", x: center, y: item.y - 16,
      box: { x1: center - w / 2, x2: center + w / 2, y1: item.y - 28, y2: item.y - 13 } });
    return out;
  }

  function buildCaption(visible, total) {
    const hint = "Flèches ←/→ pour lire un repère. Entrée ou toucher pour rejoindre sa carte.";
    return visible < total
      ? `Libellés affichés sur le graphique : ${visible}/${total}. ${hint}`
      : hint;
  }

  function stageWidth() {
    const style = getComputedStyle(stage);
    return Math.max(120, Math.floor(
      stage.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight)
    ));
  }

  function render(d3) {
    if (!model) return;
    const width = stageWidth();
    lastWidth = width;
    const touch = coarsePointer.matches;
    const hitSize = touch ? 44 : 26;

    const { pivot, neighbors } = model;
    const sorted = [...neighbors].sort((a, b) => (a.year - b.year) || (a.index - b.index));
    const years = [pivot.year, ...sorted.map(item => item.year)];
    const minYear = d3.min(years);
    const maxYear = d3.max(years);
    const sameYearOnly = minYear === maxYear;
    const domainMin = sameYearOnly ? minYear - 1 : minYear;
    const domainMax = sameYearOnly ? maxYear + 1 : maxYear;

    const pad = width >= 600 && sorted.length <= 5
      ? Math.min(138, Math.floor(width * .18))
      : width < 400 ? 24 : 28;
    const plotWidth = Math.max(120, width - pad * 2);
    const xScale = d3.scaleLinear().domain([domainMin, domainMax]).range([pad, width - pad]);
    const yearFormat = d3.format("d");
    const ticks = computeTicks(d3, domainMin, domainMax, pivot.year, sameYearOnly, plotWidth);

    const pivotX = xScale(pivot.year);
    const pivotMaxChars = Math.min(30, Math.max(8, Math.floor((width - 20) / 8.8) - 16));
    const pivotText = `Départ · ${truncate(pivot.title, pivotMaxChars)} (${pivot.year})`;
    const pivotW = Math.min(width - 12, estimateWidth(pivotText, true));

    let pivotY = 24;
    let pivotLabel;
    if (pivotX + 14 + pivotW <= width - 10) {
      pivotLabel = { x: pivotX + 14, y: 28, anchor: "start", box: { x1: pivotX + 14, x2: pivotX + 14 + pivotW, y1: 15, y2: 30 } };
    } else if (pivotX - 14 - pivotW >= 10) {
      pivotLabel = { x: pivotX - 14, y: 28, anchor: "end", box: { x1: pivotX - 14 - pivotW, x2: pivotX - 14, y1: 15, y2: 30 } };
    } else {
      pivotY = 36;
      const cx = Math.max(pivotW / 2 + 6, Math.min(width - pivotW / 2 - 6, pivotX));
      pivotLabel = { x: cx, y: 15, anchor: "middle", box: { x1: cx - pivotW / 2, x2: cx + pivotW / 2, y1: 3, y2: 18 } };
    }

    const firstLaneY = pivotY + 46;
    // Keep neighboring touch targets distinct, even when years share an axis position.
    const laneStep = touch ? hitSize + 2 : 28;
    const minDotGap = touch ? laneStep : width < 420 ? 24 : 28;
    const laneLastX = [];
    const positionedNeighbors = sorted.map((item, idx) => {
      const x = xScale(item.year);
      let lane = idx;
      if (sorted.length > 5) {
        lane = 0;
        while (lane < laneLastX.length && x - laneLastX[lane] < minDotGap) lane += 1;
        laneLastX[lane] = x;
      }
      return { ...item, x, y: firstLaneY + lane * laneStep, lane };
    });

    const laneCount = sorted.length <= 5 ? sorted.length : laneLastX.length;
    const axisY = firstLaneY + Math.max(0, laneCount - 1) * laneStep + 34;
    const height = axisY + 32;
    const pivotNode = { ...pivot, x: pivotX, y: pivotY };
    const orderedNodes = [pivotNode, ...positionedNeighbors].sort(
      (a, b) => (a.year - b.year) || (a.role === "pivot" ? -1 : b.role === "pivot" ? 1 : a.index - b.index)
    );
    if (!activeKey || !orderedNodes.some(node => node.key === activeKey)) activeKey = pivotNode.key;

    const connectors = positionedNeighbors
      .filter(item => Math.abs(item.x - pivotX) > 1)
      .map(item => ({ x1: Math.min(pivotX, item.x), x2: Math.max(pivotX, item.x), y: item.y }));

    const occupied = [pivotLabel.box];
    const placedLabels = [{ key: pivot.key, text: pivotText, role: "pivot", ...pivotLabel }];
    const maxChars = width < 480 ? 16 : width < 720 ? 22 : 26;
    const maxNeighborLabels = width < 480 && positionedNeighbors.length > 4 ? 0 : width < 480 ? 2 : width < 720 ? 5 : 8;
    const obstacleState = {
      width,
      minY: pivotY + 11,
      maxY: axisY - 10,
      pivotX,
      ruleTop: pivotY + 8,
      ruleBottom: axisY,
      occupied,
      connectors,
      nodes: orderedNodes,
    };

    const order = [];
    const seen = new Set();
    const pushIdx = idx => {
      if (idx >= 0 && idx < positionedNeighbors.length && !seen.has(idx)) {
        seen.add(idx);
        order.push(idx);
      }
    };
    pushIdx(positionedNeighbors.findIndex(item => item.delta === 0));
    pushIdx(0);
    pushIdx(positionedNeighbors.length - 1);
    pushIdx(Math.floor(positionedNeighbors.length / 2));
    for (let i = 0; i < positionedNeighbors.length; i += 1) pushIdx(i);

    let neighborLabelsPlaced = 0;
    for (const idx of order) {
      if (neighborLabelsPlaced >= maxNeighborLabels) break;
      const item = positionedNeighbors[idx];
      for (const chars of [maxChars, Math.min(maxChars, 12)]) {
        const text = `${truncate(item.title, chars)} (${formatDeltaShort(item.delta)})`;
        const attempt = candidatePositions(item, width, estimateWidth(text))
          .find(option => !hitsObstacle(option.box, obstacleState));
        if (!attempt) continue;
        placedLabels.push({ key: item.key, text, x: attempt.x, y: attempt.y, anchor: attempt.anchor, role: item.category });
        occupied.push(attempt.box);
        neighborLabelsPlaced += 1;
        break;
      }
    }

    const root = d3.select(stage);
    const svg = root
      .selectAll("svg.atlas-chrono-svg")
      .data([pivot.key])
      .join("svg")
      .attr("class", "atlas-chrono-svg")
      .attr("viewBox", `0 0 ${width} ${height}`)
      .attr("width", width)
      .attr("height", height)
      .attr("role", "group")
      .attr("aria-label", `Chronologie proportionnée autour de ${pivot.title} (${pivot.year})`);

    const gridLayer = svg.selectAll("g.atlas-chrono-grid").data([0]).join("g").attr("class", "atlas-chrono-grid");
    const stemsLayer = svg.selectAll("g.atlas-chrono-stems").data([0]).join("g").attr("class", "atlas-chrono-stems");
    const axisLayer = svg.selectAll("g.atlas-chrono-axis").data([0]).join("g").attr("class", "atlas-chrono-axis");
    const labelsLayer = svg.selectAll("g.atlas-chrono-labels").data([0]).join("g").attr("class", "atlas-chrono-labels");
    const nodesLayer = svg.selectAll("g.atlas-chrono-nodes").data([0]).join("g").attr("class", "atlas-chrono-nodes");

    gridLayer
      .selectAll("line.atlas-chrono-pivot-rule")
      .data([pivot.year])
      .join("line")
      .attr("class", "atlas-chrono-pivot-rule")
      .attr("x1", pivotX)
      .attr("x2", pivotX)
      .attr("y1", pivotY + 10)
      .attr("y2", axisY);

    axisLayer
      .selectAll("line.atlas-chrono-baseline")
      .data([0])
      .join("line")
      .attr("class", "atlas-chrono-baseline")
      .attr("x1", pad)
      .attr("x2", width - pad)
      .attr("y1", axisY)
      .attr("y2", axisY);

    const tickGroups = axisLayer
      .selectAll("g.atlas-chrono-tick")
      .data(ticks, d => d)
      .join(enter => {
        const g = enter.append("g").attr("class", "atlas-chrono-tick");
        g.append("line").attr("class", "atlas-chrono-tick-mark");
        g.append("text").attr("class", "atlas-chrono-tick-label");
        return g;
      })
      .attr("data-tick-year", d => String(d))
      .attr("transform", d => `translate(${xScale(d)},${axisY})`)
      .classed("is-pivot-year", d => d === pivot.year);

    tickGroups.select("line").attr("y1", 0).attr("y2", 6);
    tickGroups.select("text").attr("y", 22).attr("text-anchor", "middle").text(d => yearFormat(d));

    stemsLayer
      .selectAll("line.atlas-chrono-gap")
      .data(positionedNeighbors, d => d.key)
      .join("line")
      .attr("class", d => `atlas-chrono-gap atlas-chrono-gap--${d.category}${d.key === activeKey ? " is-active" : ""}`)
      .attr("data-node-key", d => d.key)
      .attr("x1", pivotX)
      .attr("x2", d => d.x)
      .attr("y1", d => d.y)
      .attr("y2", d => d.y);

    labelsLayer
      .selectAll("text.atlas-chrono-label")
      .data(placedLabels, d => d.key)
      .join("text")
      .attr("class", d => `atlas-chrono-label atlas-chrono-label--${d.role}`)
      .attr("data-label-key", d => d.key)
      .attr("x", d => d.x)
      .attr("y", d => d.y)
      .attr("text-anchor", d => d.anchor)
      .attr("aria-hidden", "true")
      .text(d => d.text);

    // Post-render real-font SVG bounding-box guard
    let visibleLabels = neighborLabelsPlaced;
    const realOccupied = [];
    const realState = { ...obstacleState, occupied: realOccupied };
    let checked = 0;
    let kept = 0;
    for (const el of labelsLayer.node().querySelectorAll("text.atlas-chrono-label")) {
      if (typeof el.getBBox !== "function") continue;
      try {
        const b = el.getBBox();
        if (b.width <= 0 || b.height <= 0) continue;
        const box = { x1: b.x, x2: b.x + b.width, y1: b.y, y2: b.y + b.height };
        if (el.dataset.labelKey === pivot.key) {
          if (b.x < 6 || b.x + b.width > width - 6) {
            if (b.width > width - 12 || pivotY === 24) {
              el.textContent = `Départ (${pivot.year})`;
            }
            const nb = el.getBBox();
            if (pivotY > 24) {
              if (nb.x < 6) {
                el.setAttribute("text-anchor", "start");
                el.setAttribute("x", "6");
              } else if (nb.x + nb.width > width - 6) {
                el.setAttribute("text-anchor", "end");
                el.setAttribute("x", String(width - 6));
              }
            }
            const fb = el.getBBox();
            realOccupied.push({ x1: fb.x, x2: fb.x + fb.width, y1: fb.y, y2: fb.y + fb.height });
          } else {
            realOccupied.push(box);
          }
          continue;
        }
        checked += 1;
        if (hitsObstacle(box, realState)) {
          el.remove();
        } else {
          realOccupied.push(box);
          kept += 1;
        }
      } catch {
        // Ignore when SVG is not laid out
      }
    }
    if (checked > 0) visibleLabels = kept;

    const nodeGroups = nodesLayer
      .selectAll("g.atlas-chrono-node")
      .data(orderedNodes, d => d.key)
      .join(enter => {
        const g = enter.append("g").attr("role", "button");
        g.append("title");
        g.append("rect").attr("class", "atlas-chrono-hit");
        g.append("circle").attr("class", "atlas-chrono-ring").attr("r", 9);
        g.append("path").attr("class", "atlas-chrono-mark");
        return g;
      })
      .attr("class", d => `atlas-chrono-node atlas-chrono-node--${d.category}${d.key === activeKey ? " is-active" : ""}`)
      .attr("data-node-key", d => d.key)
      .attr("data-node-year", d => String(d.year))
      .attr("data-node-role", d => d.role)
      .attr("transform", d => `translate(${d.x},${d.y})`)
      .attr("tabindex", d => (d.key === activeKey ? "0" : "-1"))
      .attr("aria-label", d => (
        d.role === "pivot"
          ? `Film de départ : ${d.title}, ${d.year}`
          : `${d.title}, ${d.year}, ${formatDeltaLong(d.delta, pivot.year)}`
      ));

    nodeGroups.select(".atlas-chrono-hit")
      .attr("x", -hitSize / 2)
      .attr("y", -hitSize / 2)
      .attr("width", hitSize)
      .attr("height", hitSize)
      .attr("rx", touch ? 0 : hitSize / 2);

    nodeGroups.select("title").text(d => (
      d.role === "pivot"
        ? `Départ · ${d.title} (${d.year})`
        : `${d.title} (${d.year}) · ${formatDeltaShort(d.delta)}`
    ));

    // Distinct non-color shapes: diamond = pivot, square = older, double-ring circle = same, circle = newer
    nodeGroups.select("path.atlas-chrono-mark").attr("d", d => (
      d.role === "pivot"
        ? "M0,-7 L7,0 L0,7 L-7,0 Z"
        : d.category === "older"
          ? "M-5,-5 H5 V5 H-5 Z"
          : "M0,-5.5 A5.5,5.5 0 1,0 0,5.5 A5.5,5.5 0 1,0 0,-5.5 Z"
    ));

    // Click covers mouse and touch. Hover does not move the selection.
    nodeGroups
      .on("focus", (_event, d) => highlightNode(d, true))
      .on("click", (_event, d) => jumpToNode(d))
      .on("keydown", (event, d) => {
        const currentIdx = orderedNodes.findIndex(item => item.key === d.key);
        let nextIdx = null;
        if (event.key === "ArrowRight" || event.key === "ArrowDown") {
          nextIdx = Math.min(orderedNodes.length - 1, currentIdx + 1);
        } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
          nextIdx = Math.max(0, currentIdx - 1);
        } else if (event.key === "Home") {
          nextIdx = 0;
        } else if (event.key === "End") {
          nextIdx = orderedNodes.length - 1;
        } else if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          jumpToNode(d);
          return;
        }
        if (nextIdx !== null) {
          event.preventDefault();
          if (nextIdx !== currentIdx) {
            const target = orderedNodes[nextIdx];
            const nextEl = Array.from(nodesLayer.node().querySelectorAll(".atlas-chrono-node"))
              .find(el => el.dataset.nodeKey === target.key);
            nextEl?.focus();
          }
        }
      });

    caption.textContent = buildCaption(visibleLabels, positionedNeighbors.length);
    highlightNode(orderedNodes.find(item => item.key === activeKey) || pivotNode, true);
  }

  function showFailure() {
    stage.hidden = true;
    readout.hidden = true;
    caption.hidden = true;
    fallback.hidden = false;
    fallback.textContent =
      "La vue graphique chronologique n’a pas pu être chargée. Le résumé temporel ci-dessus et la liste complète des films ci-dessous restent disponibles.";
    details.dataset.chronologyState = "fallback";
  }

  function ensureResizeObserver() {
    if (!resizeObserver && typeof globalThis.ResizeObserver === "function") {
      resizeObserver = new ResizeObserver(() => {
        if (!details.open || !loadedD3) return;
        const nextWidth = stageWidth();
        if (nextWidth !== lastWidth) {
          render(loadedD3);
        }
      });
      resizeObserver.observe(stage);
    }
  }

  async function mount() {
    if (mounting) return;
    if (!model) {
      model = readModel(section);
      if (!model) {
        showFailure();
        return;
      }
    }
    if (loadedD3) {
      stage.hidden = false;
      readout.hidden = false;
      caption.hidden = false;
      fallback.hidden = true;
      render(loadedD3);
      details.dataset.chronologyState = "ready";
      ensureResizeObserver();
      return;
    }

    mounting = true;
    fallback.hidden = false;
    fallback.textContent = "Chargement de la chronologie…";
    details.dataset.chronologyState = "loading";
    try {
      const d3 = await loadD3(details.dataset.d3Src);
      loadedD3 = d3;
      if (!details.open) return;
      stage.hidden = false;
      readout.hidden = false;
      caption.hidden = false;
      fallback.hidden = true;
      render(d3);
      details.dataset.chronologyState = "ready";
      ensureResizeObserver();
    } catch {
      showFailure();
    } finally {
      mounting = false;
    }
  }

  details.addEventListener("toggle", () => {
    if (details.open) {
      mount();
    } else {
      clearListHighlights();
      resizeObserver?.disconnect();
      resizeObserver = null;
    }
  });

  coarsePointer.addEventListener("change", () => {
    if (details.open && loadedD3) render(loadedD3);
  });

  if (details.open) {
    mount();
  }
})();
