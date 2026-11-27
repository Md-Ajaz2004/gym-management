function filterTableLive(query, tableId) {
  const q = (query || "").trim().toLowerCase();
  const table = document.getElementById(tableId);
  if (!table) return;

  const rows = table.querySelectorAll("tbody tr:not(.no-match-row)");
  let visibleCount = 0;
  rows.forEach((tr) => {
    const cells = tr.querySelectorAll("td");
    if (cells.length === 1 && cells[0].hasAttribute("colspan")) return;
    // Search across first two cells (name/phone) or entire row text
    const text = tr.textContent.toLowerCase();
    const match = !q || text.includes(q);
    tr.style.display = match ? "" : "none";
    if (match) visibleCount++;
  });

  const noMatch = table.querySelector("tbody tr.no-match-row");
  if (noMatch) {
    noMatch.style.display = visibleCount === 0 && rows.length > 0 ? "" : "none";
  }
}

function toggleMobileNav() {
  const sidebar = document.getElementById("appSidebar");
  const backdrop = document.getElementById("mobileNavBackdrop");
  if (!sidebar || !backdrop) return;
  sidebar.classList.toggle("open");
  backdrop.classList.toggle("open");
}

function closeMobileNav() {
  const sidebar = document.getElementById("appSidebar");
  const backdrop = document.getElementById("mobileNavBackdrop");
  if (sidebar) sidebar.classList.remove("open");
  if (backdrop) backdrop.classList.remove("open");
}

window.addEventListener("resize", () => {
  if (window.innerWidth > 900) closeMobileNav();
});

function openModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.add("open");
}

function closeModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.remove("open");
}

function openMarkPaidModal(memberId, memberName, planDuration, defaultTotalFee, options = {}) {
  const form = document.getElementById("markPaidForm");
  const title = document.getElementById("markPaidMemberName");
  const planSelect = document.getElementById("markPaidPlan");
  const totalFeeInput = document.getElementById("markPaidTotalFee");
  const amountInput = document.getElementById("markPaidAmount");
  const paymentIdInput = document.getElementById("markPaidPaymentId");
  const addExistingInput = document.getElementById("markPaidAddExisting");
  const promiseInput = document.getElementById("markPaidPromiseDate");

  form.action = `/payments/mark-paid/${memberId}`;
  title.textContent = memberName;
  if (planSelect) planSelect.value = String(planDuration);
  if (totalFeeInput) totalFeeInput.value = options.totalFee || defaultTotalFee;
  if (amountInput) amountInput.value = options.paidNow !== undefined ? options.paidNow : defaultTotalFee;
  if (paymentIdInput) paymentIdInput.value = options.paymentId || "";
  if (addExistingInput) addExistingInput.value = options.addToExisting ? "1" : "0";
  if (promiseInput) promiseInput.value = "";
  updateBalancePreview();
  openModal("markPaidModal");
}

function updateBalancePreview() {
  const totalEl = document.getElementById("markPaidTotalFee");
  const paidEl = document.getElementById("markPaidAmount");
  const previewEl = document.getElementById("markPaidBalancePreview");
  const addExistingEl = document.getElementById("markPaidAddExisting");
  if (!totalEl || !paidEl || !previewEl) return;

  if (addExistingEl && addExistingEl.value === "1") {
    previewEl.textContent = "Collecting remaining balance on partial payment.";
    return;
  }
  const total = parseFloat(totalEl.value || 0);
  const paid = parseFloat(paidEl.value || 0);
  const rest = Math.max(0, total - paid);
  if (rest > 0) {
    previewEl.innerHTML = `Status will be <strong style="color:#fbbf24;">Partial</strong> &bull; Rest Due: <strong style="color:#ff3434;">&#8377;${rest.toLocaleString("en-IN")}</strong>`;
  } else {
    previewEl.innerHTML = `Status will be <strong style="color:#4ade80;">Paid in Full</strong>`;
  }
}

function openQrPassModal(memberName, qrToken, expiryDate) {
  document.getElementById("qrPassName").textContent = memberName;
  document.getElementById("qrPassToken").textContent = qrToken;
  document.getElementById("qrPassExpiry").textContent = `Expires: ${expiryDate}`;

  const container = document.getElementById("qrCodeCanvas");
  container.innerHTML = "";
  if (typeof QRCode !== "undefined") {
    new QRCode(container, {
      text: qrToken,
      width: 190,
      height: 190,
      colorDark: "#111111",
      colorLight: "#ffffff",
      correctLevel: QRCode.CorrectLevel.H,
    });
  }
  openModal("qrPassModal");
}

function downloadQrPass() {
  const container = document.getElementById("qrCodeCanvas");
  const name = document.getElementById("qrPassName").textContent || "Member";
  const token = document.getElementById("qrPassToken").textContent || "GYM-PASS";
  const expiry = document.getElementById("qrPassExpiry").textContent || "";

  const srcCanvas = container.querySelector("canvas");
  const srcImg = container.querySelector("img");
  const qrSource = srcCanvas || srcImg;
  if (!qrSource) return;

  const card = document.createElement("canvas");
  card.width = 320;
  card.height = 390;
  const ctx = card.getContext("2d");

  ctx.fillStyle = "#111111";
  ctx.fillRect(0, 0, card.width, card.height);

  ctx.fillStyle = "#ff3434";
  ctx.fillRect(0, 0, card.width, 6);

  ctx.fillStyle = "#ffffff";
  ctx.font = "bold 18px Inter, sans-serif";
  ctx.textAlign = "center";
  ctx.fillText(name, card.width / 2, 42);

  ctx.fillStyle = "#ffffff";
  ctx.fillRect(50, 62, 220, 220);
  ctx.drawImage(qrSource, 65, 77, 190, 190);

  ctx.fillStyle = "#ff3434";
  ctx.font = "bold 15px monospace";
  ctx.fillText(token, card.width / 2, 316);

  ctx.fillStyle = "#a1a1aa";
  ctx.font = "13px Inter, sans-serif";
  ctx.fillText(expiry, card.width / 2, 346);

  const link = document.createElement("a");
  link.download = `${name.replace(/\s+/g, "_")}_${token}.png`;
  link.href = card.toDataURL("image/png");
  link.click();
}

function updatePlanPrice(selectEl, amountInputId, totalInputId) {
  const prices = { 1: 1500, 3: 4000, 6: 7500, 12: 14000 };
  const input = document.getElementById(amountInputId);
  const totalInput = totalInputId ? document.getElementById(totalInputId) : null;
  if (prices[selectEl.value]) {
    if (input) input.value = prices[selectEl.value];
    if (totalInput) totalInput.value = prices[selectEl.value];
  }
  updateBalancePreview();
  updateAddMemberBalancePreview();
}

function updateAddMemberBalancePreview() {
  const totalEl = document.getElementById("addMemberTotalFee");
  const paidEl = document.getElementById("addMemberAmount");
  const statusEl = document.getElementById("addMemberPayStatus");
  const previewEl = document.getElementById("addMemberBalancePreview");
  if (!totalEl || !paidEl || !previewEl) return;

  if (statusEl && statusEl.value === "Pending") {
    previewEl.innerHTML = `Status: <strong style="color:#ff3434;">Pending (Full Due: &#8377;${parseFloat(totalEl.value || 0).toLocaleString("en-IN")})</strong>`;
    return;
  }
  const total = parseFloat(totalEl.value || 0);
  const paid = parseFloat(paidEl.value || 0);
  const rest = Math.max(0, total - paid);
  if (rest > 0) {
    previewEl.innerHTML = `Status: <strong style="color:#fbbf24;">Partial</strong> &bull; Rest Due: <strong style="color:#ff3434;">&#8377;${rest.toLocaleString("en-IN")}</strong>`;
  } else {
    previewEl.innerHTML = `Status: <strong style="color:#4ade80;">Paid in Full</strong>`;
  }
}

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    document.querySelectorAll(".modal-backdrop.open").forEach((m) => m.classList.remove("open"));
  }
});

// Floating Scroll-to-Top with Circular Progress Ring
function handleWaPingClick(btnEl) {
  const memberId = btnEl.dataset.waId;
  const waUrl = btnEl.dataset.waUrl;
  const msgText = btnEl.dataset.waMsg || "";
  return sendWaPing(memberId, waUrl, btnEl, msgText);
}

function sendWaPing(memberId, waUrl, btnEl, msgText) {
  fetch(`/whatsapp/log-ping/${memberId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: msgText }),
    keepalive: true,
  }).catch(() => {});

  if (btnEl) {
    btnEl.classList.remove("btn-outline");
    btnEl.classList.add("btn-whatsapp");
    btnEl.textContent = "WA Ping";
  }
  window.open(waUrl, "_blank", "noopener");
  return false;
}

function scrollToTopSmooth() {
  window.scrollTo({ top: 0, behavior: "smooth" });
}

(function initScrollTopRing() {
  const btn = document.getElementById("scrollTopBtn");
  const ring = document.getElementById("scrollTopProgress");
  if (!btn || !ring) return;

  const radius = 21;
  const circumference = 2 * Math.PI * radius;
  ring.style.strokeDasharray = `${circumference}`;
  ring.style.strokeDashoffset = `${circumference}`;

  function updateScrollRing() {
    const scrollTop = window.scrollY || document.documentElement.scrollTop;
    const docHeight = document.documentElement.scrollHeight - window.innerHeight;
    const progress = docHeight > 0 ? Math.min(1, Math.max(0, scrollTop / docHeight)) : 0;
    ring.style.strokeDashoffset = `${circumference * (1 - progress)}`;

    if (scrollTop > 140) {
      btn.classList.add("visible");
    } else {
      btn.classList.remove("visible");
    }
  }

  window.addEventListener("scroll", updateScrollRing, { passive: true });
  updateScrollRing();
})();

// Smooth Scroll-Reveal Animation using IntersectionObserver
(function initScrollReveal() {
  if (typeof IntersectionObserver === "undefined") return;
  const targets = Array.from(
    document.querySelectorAll(".kpi-card, .card")
  );
  if (window.innerWidth <= 640) {
    document.querySelectorAll("tbody tr:not(.no-match-row)").forEach((tr) => {
      targets.push(tr);
    });
  }
  if (!targets.length) return;

  targets.forEach((el) => el.classList.add("reveal-on-scroll"));

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("revealed");
          observer.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.05, rootMargin: "0px 0px -18px 0px" }
  );

  targets.forEach((el) => observer.observe(el));
})();

// Auto-tag table cells with data-label for clean mobile card layout
(function initResponsiveTables() {
  document.querySelectorAll("table").forEach((table) => {
    const headers = Array.from(table.querySelectorAll("thead th")).map((th) =>
      th.textContent.trim()
    );
    if (!headers.length) return;
    table.querySelectorAll("tbody tr").forEach((tr) => {
      const cells = tr.querySelectorAll("td");
      if (cells.length === 1 && cells[0].hasAttribute("colspan")) {
        cells[0].classList.add("empty-row-cell");
        return;
      }
      cells.forEach((td, idx) => {
        if (headers[idx] && !td.hasAttribute("data-label")) {
          td.setAttribute("data-label", headers[idx]);
        }
      });
    });
  });
})();
