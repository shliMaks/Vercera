// --- ЛОГІКА ГОЛОВНОЇ КАРТКИ ---

export const setupCard = () => {
  const wordCard = document.getElementById("wordCard");
  if (!wordCard) return;

  const translationCard = document.getElementById("translationCard");
  const clickHint = document.getElementById("clickHint");
  const translationText = document.getElementById("translationText");
  const exampleText = document.getElementById("exampleText");
  const btnKnow = document.getElementById("btnKnow");
  const btnDontKnow = document.getElementById("btnDontKnow");
  const btnDeleteWord = document.getElementById("btnDeleteWord");

  window.showTranslation = function () {
    if (clickHint.style.display !== "none") {
      clickHint.style.display = "none";
      translationText.style.display = "block";
      if (exampleText) exampleText.style.display = "block";
      translationCard.classList.add("revealed");
      translationCard.style.cursor = "default";
    }
  };

  translationCard.addEventListener("click", window.showTranslation);

  window.sendStatus = async function (action) {
    try {
      const currentId = parseInt(wordCard.getAttribute("data-id"));
      const response = await fetch("/api/update-status", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ word_id: currentId, action: action }),
      });

      if (response.ok) {
        const urlParams = new URLSearchParams(window.location.search);
        if (urlParams.get("return_to")) return (window.location.href = "/");

        const data = await response.json();
        if (data.next_word) {
          wordCard.setAttribute("data-id", data.next_word.id);
          document.getElementById("wordTextDisplay").textContent = data.next_word.original_text;
          translationText.textContent = data.next_word.translation;

          if (exampleText) {
            if (data.next_word.example) {
              exampleText.textContent = `"${data.next_word.example}"`;
              if (translationText.style.display === "block") exampleText.style.display = "block";
            } else {
              exampleText.textContent = "";
              exampleText.style.display = "none";
            }
          }
          translationCard.classList.remove("revealed");
          translationCard.style.cursor = "pointer";
          clickHint.style.display = "flex";
          translationText.style.display = "none";
          if (exampleText) exampleText.style.display = "none";
        } else {
          window.location.reload();
        }
      }
    } catch (error) {
      console.error(error);
    }
  };

  btnKnow.addEventListener("click", () => window.sendStatus("know"));
  btnDontKnow.addEventListener("click", () => window.sendStatus("dont_know"));

  if (btnDeleteWord) {
    btnDeleteWord.addEventListener("click", async (e) => {
      e.stopPropagation();
      const currentId = wordCard.getAttribute("data-id");
      if (confirm("Видалити це слово?")) {
        const res = await fetch(`/api/delete-word/${currentId}`, { method: "DELETE" });
        if (res.ok) window.location.href = "/";
      }
    });
  }
};
