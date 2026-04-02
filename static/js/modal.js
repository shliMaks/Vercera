// --- ЛОГІКА МОДАЛЬНОГО ВІКНА ---

export const setupModal = () => {
  const wordCard = document.getElementById("wordCard");
  const editModal = document.getElementById("editModal");
  if (!editModal || !wordCard) return;

  const editOriginal = document.getElementById("editOriginal");
  const editTranslation = document.getElementById("editTranslation");
  const editExample = document.getElementById("editExample");
  const btnCancelEdit = document.getElementById("btnCancelEdit");
  const btnSaveEdit = document.getElementById("btnSaveEdit");
  const btnEditWord = document.getElementById("btnEditWord");
  const btnAiGenerate = document.getElementById("btnAiGenerate");

  let isCurrentlyAi = false;

  btnEditWord.addEventListener("click", (e) => {
    e.stopPropagation();
    editOriginal.value = document.getElementById("wordTextDisplay").textContent.trim();
    editTranslation.value = document.getElementById("translationText").textContent.trim();
    const exampleEl = document.getElementById("exampleText");
    editExample.value = exampleEl ? exampleEl.textContent.replace(/"/g, "").trim() : "";
    isCurrentlyAi = false;
    editModal.classList.remove("hidden");
    editOriginal.focus();
  });

  btnAiGenerate.addEventListener("click", async () => {
    const word = editOriginal.value.trim();
    if (!word) return alert("Введіть слово!");
    const oldText = btnAiGenerate.innerHTML;
    btnAiGenerate.innerHTML = "⏳...";
    btnAiGenerate.style.pointerEvents = "none";

    try {
      const res = await fetch("/api/generate-translation", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ word: word }),
      });
      if (res.ok) {
        const data = await res.json();
        editTranslation.value = data.translation;
        editExample.value = data.example;
        isCurrentlyAi = true;
      }
    } catch (err) {
      console.error(err);
    } finally {
      btnAiGenerate.innerHTML = oldText;
      btnAiGenerate.style.pointerEvents = "auto";
    }
  });

  const closeModal = () => editModal.classList.add("hidden");
  btnCancelEdit.addEventListener("click", closeModal);
  editModal.addEventListener("click", (e) => {
    if (e.target === editModal) closeModal();
  });

  const saveChanges = async () => {
    if (!editOriginal.value.trim() || !editTranslation.value.trim()) return;
    const oldBtnText = btnSaveEdit.textContent;
    btnSaveEdit.textContent = "⏳";
    btnSaveEdit.style.pointerEvents = "none";

    try {
      const res = await fetch("/api/edit-word", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          word_id: parseInt(wordCard.getAttribute("data-id")),
          original_text: editOriginal.value.trim(),
          translation: editTranslation.value.trim(),
          example: editExample.value.trim(),
          is_ai: isCurrentlyAi,
        }),
      });

      if (res.ok) {
        const data = await res.json();
        document.getElementById("wordTextDisplay").textContent = data.original_text;
        document.getElementById("translationText").textContent = data.translation;
        const exDisplay = document.getElementById("exampleText");
        if (data.example) {
          if (exDisplay) {
            exDisplay.textContent = `"${data.example}"`;
            if (document.getElementById("translationText").style.display === "block")
              exDisplay.style.display = "block";
          } else window.location.reload();
        } else if (exDisplay) {
          exDisplay.textContent = "";
          exDisplay.style.display = "none";
        }
        closeModal();
      }
    } catch (error) {
      console.error(error);
    } finally {
      btnSaveEdit.textContent = oldBtnText;
      btnSaveEdit.style.pointerEvents = "auto";
    }
  };

  btnSaveEdit.addEventListener("click", saveChanges);
  editOriginal.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      saveChanges();
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !editModal.classList.contains("hidden")) closeModal();
  });
};
