export async function performUndo() {
  const wordCard = document.getElementById("wordCard");
  try {
    const response = await fetch("/api/undo", { method: "POST" });
    if (response.ok) {
      const data = await response.json();
      const currentWordId = wordCard ? wordCard.getAttribute("data-id") : null;

      const urlParams = new URLSearchParams(window.location.search);
      const existingReturn = urlParams.get("return_to");

      // Додаємо поточне слово в кінець існуючого ланцюжка
      let returnStack = existingReturn ? existingReturn : "";
      if (currentWordId) {
        returnStack = returnStack ? `${returnStack},${currentWordId}` : currentWordId;
      }

      let redirectUrl = "/?word=" + data.word_id;
      if (returnStack) redirectUrl += "&return_to=" + returnStack;
      window.location.href = redirectUrl;
    } else {
      console.log("Історія порожня");
    }
  } catch (error) {
    console.error("Помилка мережі:", error);
  }
}

// Залишаємо порожню заглушку, щоб main.js не зламався при імпорті
export const setupSidebar = () => {};
