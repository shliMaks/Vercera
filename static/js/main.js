import { setupSidebar, performUndo } from "./utils.js";
import { setupCard } from "./card.js";
import { setupModal } from "./modal.js";
import { setupChannels } from "./channels.js";

document.addEventListener("DOMContentLoaded", () => {
  setupSidebar();
  setupCard();
  setupModal();
  setupChannels();

  // --- ЛОГІКА: Повторень для вивчення ---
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

  // =========================================================================
  // НОВА ЛОГІКА: КАСТОМНІ ВИПАДАЮЧІ СПИСКИ (DROPDOWNS)
  // =========================================================================

  window.filtersChanged = false; // Глобальний прапорець змін

  const rightDropdowns = [
    document.getElementById("dropdown-ai"),
    document.getElementById("dropdown-status"),
    document.getElementById("dropdown-pop"),
  ];

  // 1. Оновлює текст у заголовку закритого списку (напр. "Нові, В процесі")
  function updateDropdownLabels() {
    rightDropdowns.forEach((dropdown) => {
      if (dropdown.id === "channelDropdown") return;

      const checkedBoxes = Array.from(dropdown.querySelectorAll('input[type="checkbox"]:checked'));
      const totalBoxes = dropdown.querySelectorAll('input[type="checkbox"]').length;
      const label = dropdown.firstElementChild.querySelector("span");

      if (checkedBoxes.length === 0) {
        label.textContent = "Не обрано";
        label.style.color = "var(--text-muted)";
      } else if (checkedBoxes.length === totalBoxes) {
        label.textContent = "Усі варіанти";
        label.style.color = "var(--text-main)";
      } else {
        let texts = checkedBoxes.map((cb) =>
          cb.closest("label").querySelector("span:last-child").textContent.trim(),
        );

        // РОЗУМНА ЛОГІКА ДЛЯ БЛОКУ ПОПУЛЯРНОСТІ
        if (dropdown.id === "dropdown-pop") {
          if (texts.length === 1) {
            label.textContent = texts[0];
          } else {
            // Витягуємо з тексту тільки цифри в дужках (наприклад, з "📶 Essential (10-9)" дістаємо "10-9")
            let numbers = texts.map((t) => {
              let match = t.match(/\(([\d-]+)\)/);
              return match ? match[1] : t;
            });

            let joined = numbers.join(",");
            let resultText = "";

            // Зливаємо підряд ідучі діапазони та даємо їм красиві назви!
            if (joined === "10-9,8-7") {
              resultText = "Пріоритетні (10-7)";
            } else if (joined === "8-7,6-5") {
              resultText = "Середній рівень (8-5)";
            } else if (joined === "6-5,4-1") {
              resultText = "Специфічні слова (6-1)";
            } else if (joined === "10-9,8-7,6-5") {
              resultText = "Активний словник (10-5)";
            } else if (joined === "8-7,6-5,4-1") {
              resultText = "Для експертів (8-1)";
            } else {
              // Якщо обрані не підряд (наприклад, 10-9 і 6-5), додаємо слово "Рівні:"
              resultText = "Рівні: " + numbers.join(", ");
            }

            label.textContent = resultText;
          }
        } else {
          // Для статусів і джерел просто з'єднуємо текст
          label.textContent = texts.join(", ");
        }

        label.style.color = "var(--text-main)";
      }
    });
  }

  // Зберігаємо куки і перезавантажуємо (викликається ТІЛЬКИ при закритті списку)
  function saveFiltersAndReload() {
    const getSelectedValues = (name) => {
      return Array.from(document.querySelectorAll(`input[name="${name}"]:checked`))
        .map((cb) => cb.value)
        .join(",");
    };

    // Дефолтні значення, якщо випадково вимкнули абсолютно все
    const aiValues = getSelectedValues("ai_filter") || "ai,manual";
    const statusValues = getSelectedValues("status_filter") || "new,learning";
    const popValues = getSelectedValues("pop_filter") || "essential,advanced";

    document.cookie = `ai_filter=${aiValues}; path=/; max-age=${30 * 24 * 60 * 60}`;
    document.cookie = `status_filter=${statusValues}; path=/; max-age=${30 * 24 * 60 * 60}`;
    document.cookie = `popularity_filter=${popValues}; path=/; max-age=${30 * 24 * 60 * 60}`;

    window.location.reload();
  }

  // 2. Відкриття/закриття списків при кліку на їх заголовок
  rightDropdowns.forEach((dropdown) => {
    if (!dropdown) return;

    const header = dropdown.firstElementChild;

    header.addEventListener("click", (e) => {
      e.stopPropagation();
      const isOpen = dropdown.classList.contains("open");

      // Спочатку закриваємо всі ІНШІ відкриті списки
      rightDropdowns.forEach((d) => {
        if (d && d !== dropdown) {
          d.classList.remove("open");
        }
      });

      dropdown.classList.toggle("open");

      // Якщо ми ЗАКРИЛИ цей список кліком на заголовок, і були зміни — зберігаємо
      if (isOpen && window.filtersChanged) {
        window.filtersChanged = false;
        saveFiltersAndReload();
      }
    });
  });

  // 3. Відстежуємо кліки всередині меню (на чекбокси)
  rightDropdowns.forEach((dropdown) => {
    if (!dropdown) return;
    document.querySelectorAll('input[type="checkbox"]').forEach((cb) => {
      cb.addEventListener("change", () => {
        window.filtersChanged = true;
        updateDropdownLabels(); // Оновлюємо текст без перезавантаження
      });
    });
  });

  // 4. Закриваємо списки при кліку будь-де зовні екрану
  document.addEventListener("click", (e) => {
    const clickedInside = rightDropdowns.some((d) => d && d.contains(e.target));

    if (!clickedInside) {
      let anyWasOpen = false;
      rightDropdowns.forEach((d) => {
        if (d && d.classList.contains("open")) {
          d.classList.remove("open");
          anyWasOpen = true;
        }
      });

      if (anyWasOpen && window.filtersChanged) {
        window.filtersChanged = false;
        saveFiltersAndReload();
      }
    }
  });

  // Ініціалізуємо правильні написи при першому завантаженні
  updateDropdownLabels();

  // -----------------------------------------------------------------------------

  // Розумна функція перемикання для гарячих клавіш (миттєве оновлення)
  function cycleCheckboxes(inputName) {
    const checkboxes = Array.from(document.querySelectorAll(`input[name="${inputName}"]`));
    if (checkboxes.length === 0) return;

    const checkedIndices = checkboxes.map((cb, i) => (cb.checked ? i : -1)).filter((i) => i !== -1);
    checkboxes.forEach((cb) => (cb.checked = false));

    if (checkedIndices.length === 1) {
      const nextIndex = checkedIndices[0] + 1;
      if (nextIndex < checkboxes.length) checkboxes[nextIndex].checked = true;
      else checkboxes.forEach((cb) => (cb.checked = true));
    } else {
      checkboxes[0].checked = true;
    }
    // Для клавіатури зберігаємо миттєво
    saveFiltersAndReload();
  }

  // =========================================================================
  // --- ЛОГІКА: Згортання статистики ---
  // =========================================================================

  const btnToggleStats = document.getElementById("btnToggleStats");
  const statsBody = document.getElementById("statsBody");
  const statsChevron = document.getElementById("statsChevron");

  if (btnToggleStats && statsBody && statsChevron) {
    btnToggleStats.addEventListener("click", () => {
      // Перемикаємо класи
      const isHidden = statsBody.classList.toggle("max-h-0");
      statsBody.classList.toggle("max-h-[300px]");

      statsBody.classList.toggle("opacity-0");
      statsBody.classList.toggle("opacity-100");

      statsBody.classList.toggle("mt-0");
      statsBody.classList.toggle("mt-3");

      statsBody.classList.toggle("pt-0");
      statsBody.classList.toggle("pt-3");

      statsBody.classList.toggle("border-t-transparent");
      statsBody.classList.toggle("border-white/10");

      statsChevron.classList.toggle("rotate-180");

      // Зберігаємо стан у кукі (щоб при оновленні сторінки плашка не стрибала)
      document.cookie = `stats_collapsed=${isHidden}; path=/; max-age=${30 * 24 * 60 * 60}`;
    });
  }

  const btnUndo = document.getElementById("btnUndo");
  const btnSync = document.getElementById("btnSync");
  if (btnUndo) btnUndo.addEventListener("click", performUndo);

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
    } else if (event.code === "KeyA") {
      event.preventDefault();
      cycleCheckboxes("ai_filter");
    } else if (event.code === "KeyS") {
      event.preventDefault();
      cycleCheckboxes("status_filter");
    } else if (event.code === "KeyP") {
      event.preventDefault();
      cycleCheckboxes("pop_filter");
    }
  });
});
