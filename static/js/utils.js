// --- ДОПОМІЖНІ ФУНКЦІЇ ТА САЙДБАР ---

export const getCookie = (name) => {
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) return parts.pop().split(";").shift();
  return "all";
};

export const setupSidebar = () => {
  const btnAiFilter = document.getElementById("btnAiFilter");
  const aiFilterStatus = document.getElementById("aiFilterStatus");

  if (btnAiFilter) {
    let currentFilter = getCookie("ai_filter");

    const updateFilterUI = () => {
      if (currentFilter === "ai") {
        aiFilterStatus.textContent = "Only AI";
        btnAiFilter.style.color = "#00d2ff";
      } else if (currentFilter === "manual") {
        aiFilterStatus.textContent = "No AI";
        btnAiFilter.style.color = "#ffb800";
      } else {
        aiFilterStatus.textContent = "All words";
        btnAiFilter.style.color = "var(--text-muted)";
      }
    };
    updateFilterUI();

    btnAiFilter.addEventListener("click", () => {
      if (currentFilter === "all") currentFilter = "ai";
      else if (currentFilter === "ai") currentFilter = "manual";
      else currentFilter = "all";

      document.cookie = `ai_filter=${currentFilter}; path=/; max-age=${30 * 24 * 60 * 60}`;
      window.location.href = "/";
    });
  }
};

export async function performUndo() {
  const wordCard = document.getElementById("wordCard");
  try {
    const response = await fetch("/api/undo", { method: "POST" });
    if (response.ok) {
      const data = await response.json();
      const currentWordId = wordCard ? wordCard.getAttribute("data-id") : null;
      let redirectUrl = "/?word_id=" + data.word_id;
      if (currentWordId) redirectUrl += "&return_to=" + currentWordId;
      window.location.href = redirectUrl;
    } else {
      console.log("Історія порожня");
    }
  } catch (error) {
    console.error("Помилка мережі:", error);
  }
}

export async function triggerSync() {
  const btnSync = document.getElementById("btnSync");
  const wordCard = document.getElementById("wordCard");

  if (btnSync) {
    btnSync.innerHTML = "⏳ <kbd>R</kbd>";
    btnSync.style.pointerEvents = "none";
  }
  try {
    const response = await fetch("/api/sync", { method: "POST" });
    if (response.ok && !wordCard) window.location.reload();
  } catch (error) {
    console.error("Помилка синхронізації:", error);
  } finally {
    if (btnSync) {
      btnSync.innerHTML = "🔄 <kbd>R</kbd>";
      btnSync.style.pointerEvents = "auto";
    }
  }
}
