import { setupSidebar, performUndo, triggerSync } from "./utils.js";
import { setupCard } from "./card.js";
import { setupModal } from "./modal.js";
import { setupChannels } from "./channels.js";

document.addEventListener("DOMContentLoaded", () => {
  setupSidebar();
  setupCard();
  setupModal();
  setupChannels();

  const thresholdInput = document.getElementById("learningThresholdInput");
  if (thresholdInput) {
    const match = document.cookie.match(/(?:^|; )learning_threshold=([^;]*)/);
    if (match) thresholdInput.value = match[1];

    thresholdInput.addEventListener("change", async (e) => {
      let val = parseInt(e.target.value);
      if (isNaN(val) || val < 1) val = 1;
      if (val > 10) val = 10;
      e.target.value = val;

      document.cookie = `learning_threshold=${val}; path=/; max-age=${30 * 24 * 60 * 60}`;

      thresholdInput.disabled = true;

      try {
        const response = await fetch("/api/update-threshold", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ threshold: val }),
        });

        if (response.ok) {
          window.location.reload();
        } else {
          console.error("Помилка перерахунку статусів");
        }
      } catch (err) {
        console.error("Помилка мережі:", err);
      } finally {
        thresholdInput.disabled = false;
      }
    });
  }

  // --- ЛОГІКА: Фільтр статусів ---
  const statusFilterSelect = document.getElementById("statusFilterSelect");
  if (statusFilterSelect) {
    statusFilterSelect.addEventListener("change", (e) => {
      const selectedStatus = e.target.value;
      document.cookie = `status_filter=${selectedStatus}; path=/; max-age=${30 * 24 * 60 * 60}`;
      window.location.reload();
    });
  }

  // --- ЛОГІКА: Фільтр джерела (AI / Вручну) ---
  const aiFilterSelect = document.getElementById("aiFilterSelect");
  if (aiFilterSelect) {
    aiFilterSelect.addEventListener("change", (e) => {
      const selectedAiStatus = e.target.value;
      document.cookie = `ai_filter=${selectedAiStatus}; path=/; max-age=${30 * 24 * 60 * 60}`;
      window.location.reload();
    });
  }

  // --- ЛОГІКА: Згортання статистики ---
  const btnToggleStats = document.getElementById("btnToggleStats");
  const statsBody = document.getElementById("statsBody");
  const statsChevron = document.getElementById("statsChevron");

  if (btnToggleStats && statsBody && statsChevron) {
    btnToggleStats.addEventListener("click", () => {
      // Перемикаємо класи
      const isHidden = statsBody.classList.toggle("hidden");
      statsChevron.classList.toggle("rotated");

      // Зберігаємо стан у кукі (щоб при оновленні сторінки плашка не стрибала)
      document.cookie = `stats_collapsed=${isHidden}; path=/; max-age=${30 * 24 * 60 * 60}`;
    });
  }

  const btnUndo = document.getElementById("btnUndo");
  const btnSync = document.getElementById("btnSync");
  if (btnUndo) btnUndo.addEventListener("click", performUndo);
  if (btnSync) btnSync.addEventListener("click", triggerSync);

  // 3. Глобальний слухач гарячих клавіш
  document.addEventListener("keydown", (event) => {
    if (event.target.tagName === "INPUT" || event.target.tagName === "TEXTAREA") return;
    if (event.ctrlKey || event.metaKey || event.altKey) return;

    if (event.code === "Space" && window.showTranslation) {
      event.preventDefault();
      window.showTranslation();
    } else if (event.code === "Digit1" && window.sendStatus) {
      window.sendStatus("dont_know");
    } else if (event.code === "Digit2" && window.sendStatus) {
      window.sendStatus("know");
    } else if (event.code === "KeyZ") {
      event.preventDefault();
      performUndo();
    } else if (event.code === "KeyR") {
      event.preventDefault();
      triggerSync();
    } else if (event.code === "KeyA") {
      event.preventDefault();
      const aiSelect = document.getElementById("aiFilterSelect");
      if (aiSelect) {
        aiSelect.selectedIndex = (aiSelect.selectedIndex + 1) % aiSelect.options.length;
        aiSelect.dispatchEvent(new Event("change"));
      }
    } else if (event.code === "KeyS") {
      event.preventDefault();
      const statusSelect = document.getElementById("statusFilterSelect");
      if (statusSelect) {
        statusSelect.selectedIndex = (statusSelect.selectedIndex + 1) % statusSelect.options.length;
        statusSelect.dispatchEvent(new Event("change"));
      }
    }
  });
});
