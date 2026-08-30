// --- ЛОГІКА ГОЛОВНОЇ КАРТКИ ---

function setWordUrl(wordId) {
  if (!wordId) return;

  const url = new URL(window.location.href);
  url.searchParams.set("word", wordId);

  // Змінюємо URL в браузері, але зберігаємо всі інші параметри (наприклад, return_to)
  window.history.replaceState({ path: url.toString() }, "", url.toString());
}

export const setupCard = () => {
  const wordCard = document.getElementById("wordCard");
  if (!wordCard) return;

  const initialId = wordCard.getAttribute("data-id");
  if (initialId) {
    setWordUrl(initialId);
  }

  const translationCard = document.getElementById("translationCard");
  const clickHint = document.getElementById("clickHint");
  const translationText = document.getElementById("translationText");
  const exampleText = document.getElementById("exampleText");
  const btnKnow = document.getElementById("btnKnow");
  const btnDontKnow = document.getElementById("btnDontKnow");
  const btnDeleteWord = document.getElementById("btnDeleteWord");
  const popBadge = document.getElementById("popBadge");

  window.showTranslation = function () {
    if (clickHint.style.display !== "none") {
      clickHint.style.display = "none";
      translationText.style.display = "block";
      if (exampleText && exampleText.textContent.trim() !== "") {
        exampleText.style.display = "block";
      }
      translationCard.classList.add("revealed");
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
        const returnToStr = urlParams.get("return_to");

        if (returnToStr) {
          // Розбиваємо ланцюжок "A,B,C" на масив і забираємо останній ID (C)
          const returnArray = returnToStr.split(",");
          const nextWordId = returnArray.pop();

          let nextUrl = `/?word=${nextWordId}`;

          // Якщо в масиві ще залишились інші ID (A,B), повертаємо їх в URL
          if (returnArray.length > 0) {
            nextUrl += `&return_to=${returnArray.join(",")}`;
          }

          window.location.href = nextUrl;
          return;
        }

        const data = await response.json();

        if (data.stats) {
          const elNew = document.querySelector("#stat-new .stat-value");
          if (elNew) elNew.textContent = data.stats.new_words_count;

          const elLearning = document.querySelector("#stat-learning .stat-value");
          if (elLearning) elLearning.textContent = data.stats.learning_words_count;

          const elMastered = document.querySelector("#stat-mastered .stat-value");
          if (elMastered) elMastered.textContent = data.stats.mastered_words_count;

          const elTotal = document.querySelector("#stat-total .stat-value");
          if (elTotal) elTotal.textContent = data.stats.total_words_count;

          const elSeen = document.querySelector("#stat-seen .stat-value");
          if (elSeen) elSeen.textContent = data.stats.seen_words_count;
        }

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

          if (popBadge) {
            const pop = data.next_word.popularity;

            if (pop !== null && pop !== undefined) {
              popBadge.style.display = "inline-block";
              popBadge.title = `Рівень ШІ: ${pop}`;
              const baseClasses =
                "text-11px font-semibold py-3px px-2 rounded-md inline-block tracking-0.5px border";

              if (pop >= 9) {
                popBadge.className = `${baseClasses} bg-essential/15 text-essential border-essential/30`;
                popBadge.textContent = "📶 Essential";
              } else if (pop >= 7) {
                popBadge.className = `${baseClasses} bg-advanced/15 text-advanced border-advanced/30`;
                popBadge.textContent = "📶 Advanced";
              } else if (pop >= 5) {
                popBadge.className = `${baseClasses} bg-literary/15 text-literary border-literary/30`;
                popBadge.textContent = "📶 Literary";
              } else {
                popBadge.className = `${baseClasses} bg-rare/15 text-rare border-rare/30`;
                popBadge.textContent = "📵 Rare";
              }
            } else {
              popBadge.style.display = "none";
              popBadge.title = "Рівень ШІ: Немає";
            }
          }

          translationCard.classList.remove("revealed");
          clickHint.style.display = "flex";
          translationText.style.display = "none";
          if (exampleText) exampleText.style.display = "none";
          setWordUrl(data.next_word.id);
        } else {
          window.location.href = window.location.pathname;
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
