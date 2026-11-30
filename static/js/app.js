document.addEventListener("DOMContentLoaded", function () {
  // Mobile sidebar drawer
  const sidebar = document.getElementById("sidebar");
  const overlay = document.getElementById("sidebarOverlay");
  const menuBtn = document.getElementById("menuToggle");

  function toggleSidebar(open) {
    if (!sidebar || !overlay) return;
    sidebar.classList.toggle("open", open);
    overlay.classList.toggle("open", open);
  }

  if (menuBtn) {
    menuBtn.addEventListener("click", function () {
      toggleSidebar(!sidebar.classList.contains("open"));
    });
  }
  if (overlay) {
    overlay.addEventListener("click", function () {
      toggleSidebar(false);
    });
  }

  // Live header clock
  const clockEl = document.getElementById("liveClock");
  function updateClock() {
    if (!clockEl) return;
    const now = new Date();
    clockEl.textContent = now.toLocaleString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  }
  if (clockEl) {
    updateClock();
    setInterval(updateClock, 1000);
  }

  // Auto-uppercase inputs (vehicle number, slot number)
  document.querySelectorAll(".uppercase-input").forEach(function (input) {
    input.addEventListener("input", function () {
      const start = input.selectionStart;
      const end = input.selectionEnd;
      input.value = input.value.toUpperCase().replace(/\s+/g, "");
      if (start !== null && end !== null) {
        input.setSelectionRange(start, end);
      }
    });
  });

  // Dismiss alerts
  document.querySelectorAll(".alert-close").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const alertBox = btn.closest(".alert");
      if (alertBox) alertBox.remove();
    });
  });

  // Live elapsed time and fee estimation on active parking rows
  function refreshLiveFees() {
    const nowMs = Date.now();
    document.querySelectorAll("[data-entry-iso]").forEach(function (row) {
      const entryIso = row.getAttribute("data-entry-iso");
      const rate = parseInt(row.getAttribute("data-rate") || "20", 10);
      if (!entryIso) return;
      const entryMs = Date.parse(entryIso);
      if (Number.isNaN(entryMs)) return;

      const elapsedSec = Math.max(0, Math.floor((nowMs - entryMs) / 1000));
      const totalMins = Math.floor(elapsedSec / 60);
      const hrs = Math.floor(totalMins / 60);
      const mins = totalMins % 60;
      const durationText = hrs > 0 ? (mins > 0 ? hrs + "h " + mins + "m" : hrs + "h") : mins + "m";

      const billedHours = Math.max(1, Math.ceil(elapsedSec / 3600));
      const estimatedFee = billedHours * rate;

      const durEl = row.querySelector(".live-duration");
      const feeEl = row.querySelector(".live-fee");
      if (durEl) durEl.textContent = durationText + " (" + billedHours + " hr billed)";
      if (feeEl) feeEl.textContent = "Rs. " + estimatedFee.toFixed(2);
    });
  }
  refreshLiveFees();
  if (document.querySelector("[data-entry-iso]")) {
    setInterval(refreshLiveFees, 15000);
  }

  // Occupied slot inspection modal
  const modal = document.getElementById("slotModal");
  const modalCloseBtns = document.querySelectorAll("[data-close-modal]");
  modalCloseBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      if (modal) modal.classList.remove("open");
    });
  });
  if (modal) {
    modal.addEventListener("click", function (e) {
      if (e.target === modal) modal.classList.remove("open");
    });
  }

  document.querySelectorAll(".occupied-slot-trigger").forEach(function (el) {
    el.addEventListener("click", function () {
      if (!modal) return;
      document.getElementById("modalSlotCode").textContent = el.dataset.slot || "-";
      document.getElementById("modalVehicleType").textContent = el.dataset.type || "-";
      document.getElementById("modalVehicleNumber").textContent = el.dataset.vehicle || "-";
      document.getElementById("modalOwnerName").textContent = el.dataset.owner || "-";
      document.getElementById("modalPhone").textContent = el.dataset.phone || "-";
      document.getElementById("modalEntryTime").textContent = el.dataset.entry || "-";
      document.getElementById("modalEstimatedFee").textContent = el.dataset.fee || "-";
      const exitLink = document.getElementById("modalExitLink");
      if (exitLink) {
        exitLink.href = el.dataset.exitUrl || "#";
      }
      modal.classList.add("open");
    });
  });

  // Slot Management filter tabs
  const filterTabs = document.querySelectorAll("[data-slot-filter]");
  if (filterTabs.length > 0) {
    filterTabs.forEach(function (tab) {
      tab.addEventListener("click", function () {
        filterTabs.forEach(function (t) {
          t.classList.remove("active");
        });
        tab.classList.add("active");
        const mode = tab.dataset.slotFilter;
        document.querySelectorAll("[data-slot-item]").forEach(function (card) {
          const type = card.dataset.slotType;
          const status = card.dataset.slotStatus;
          let show = true;
          if (mode === "Bike" || mode === "Car") show = type === mode;
          else if (mode === "available" || mode === "occupied") show = status === mode;
          card.style.display = show ? "" : "none";
        });
      });
    });
  }
});
