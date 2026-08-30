// --- ЛОГІКА МОДАЛЬНОГО ВІКНА ---

export const setupModal = () => {
  const wordCard = document.getElementById("wordCard");
  const editModal = document.getElementById("editModal");
  const addWordModal = document.getElementById("addWordModal");
  const findWordModal = document.getElementById("findWordModal");

  const editOriginal = document.getElementById("editOriginal");
  const editTranslation = document.getElementById("editTranslation");
  const editExample = document.getElementById("editExample");
  const btnCancelEdit = document.getElementById("btnCancelEdit");
  const btnSaveEdit = document.getElementById("btnSaveEdit");
  const btnEditWord = document.getElementById("btnEditWord");
  const btnAiGenerate = document.getElementById("btnAiGenerate");

  const btnOpenFindWord = document.getElementById("btnOpenFindWord");
  const btnOpenAddWord = document.getElementById("btnOpenAddWord");
  const btnCancelAddWord = document.getElementById("btnCancelAddWord");
  const btnSaveNewWord = document.getElementById("btnSaveNewWord");
  const btnAiGenerateNew = document.getElementById("btnAiGenerateNew");
  const btnCloseFindModal = document.getElementById("btnCloseFindModal");

  const wordToFind = document.getElementById("wordToFind");
  const newWordOriginal = document.getElementById("newWordOriginal");
  const newWordTranslation = document.getElementById("newWordTranslation");
  const newWordExample = document.getElementById("newWordExample");

  let isCurrentlyAi = false;
  let isNewWordAi = false;

  const closeModal = () => {
    if (editModal) editModal.classList.add("hidden");
  };

  const closeAddModal = () => {
    if (addWordModal) {
      addWordModal.classList.add("hidden");
      newWordOriginal.value = "";
      newWordTranslation.value = "";
      newWordExample.value = "";
      isNewWordAi = false;
    }
  };

  const closeFindModal = () => {
    if (findWordModal) {
      findWordModal.classList.add("hidden");
      wordToFind.value = "";
    }
  };

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (editModal && !editModal.classList.contains("hidden")) {
        closeModal();
      }
      if (addWordModal && !addWordModal.classList.contains("hidden")) {
        closeAddModal();
      }

      if (findWordModal && !findWordModal.classList.contains("hidden")) {
        closeFindModal();
      }
    }
  });

  if (wordCard && editModal) {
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

      const match = document.cookie.match(/(?:^|; )active_channel_id=([^;]*)/);
      const activeChannelId = match ? parseInt(match[1]) : null;

      try {
        const res = await fetch("/api/generate-translation", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ word: word, channel_id: activeChannelId }),
        });
        if (res.ok) {
          const data = await res.json();
          editTranslation.value = data.translation;
          editExample.value = data.example;
          isCurrentlyAi = true;
        } else {
          const errData = await res.json();
          alert(`🤖 ШІ каже: ${errData.detail}`);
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
        } else {
          const errData = await res.json();
          alert(`❌ Помилка: ${errData.detail}`);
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
  }

  // --- ЛОГІКА ПОШУКУ СЛОВА ---

  if (btnOpenFindWord && findWordModal) {
    btnOpenFindWord.addEventListener("click", () => {
      findWordModal.classList.remove("hidden");
      wordToFind.focus();
    });

    btnCloseFindModal.addEventListener("click", closeFindModal);
    findWordModal.addEventListener("click", (e) => {
      if (e.target === findWordModal) closeFindModal();
    });
  }

  // --- ЛОГІКА ДОДАВАННЯ НОВОГО СЛОВА ---

  if (btnOpenAddWord && addWordModal) {
    btnOpenAddWord.addEventListener("click", () => {
      addWordModal.classList.remove("hidden");
      newWordOriginal.focus();
    });

    btnCancelAddWord.addEventListener("click", closeAddModal);
    addWordModal.addEventListener("click", (e) => {
      if (e.target === addWordModal) closeAddModal();
    });

    btnAiGenerateNew.addEventListener("click", async () => {
      const word = newWordOriginal.value.trim();
      if (!word) return alert("Спочатку введіть слово!");

      const oldText = btnAiGenerateNew.innerHTML;
      btnAiGenerateNew.innerHTML = "⏳...";
      btnAiGenerateNew.style.pointerEvents = "none";

      const match = document.cookie.match(/(?:^|; )active_channel_id=([^;]*)/);
      const activeChannelId = match ? parseInt(match[1]) : null;

      try {
        const res = await fetch("/api/generate-translation", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ word: word, channel_id: activeChannelId }),
        });
        if (res.ok) {
          const data = await res.json();
          newWordTranslation.value = data.translation;
          newWordExample.value = data.example || "";
          isNewWordAi = true;
        } else {
          const errData = await res.json();
          alert(`🤖 ШІ каже: ${errData.detail}`);
        }
      } catch (err) {
        console.error(err);
      } finally {
        btnAiGenerateNew.innerHTML = oldText;
        btnAiGenerateNew.style.pointerEvents = "auto";
      }
    });

    btnSaveNewWord.addEventListener("click", async () => {
      const original = newWordOriginal.value.trim();
      const translation = newWordTranslation.value.trim();
      const example = newWordExample.value.trim();

      if (!original || !translation) {
        return alert("Слово та переклад є обов'язковими!");
      }

      const oldBtnText = btnSaveNewWord.textContent;
      btnSaveNewWord.textContent = "⏳...";
      btnSaveNewWord.style.pointerEvents = "none";

      // Дістаємо ID каналу з кукі, щоб знати, куди додавати слово
      const match = document.cookie.match(/(?:^|; )active_channel_id=([^;]*)/);
      const activeChannelId = match ? parseInt(match[1]) : null;

      try {
        const res = await fetch("/api/add-word", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            original_text: original,
            translation: translation,
            example: example,
            is_ai: isNewWordAi,
            channel_id: activeChannelId,
          }),
        });

        if (res.ok) {
          // Якщо все успішно, просто перезавантажуємо сторінку, щоб слово з'явилося
          window.location.reload();
        } else {
          const errData = await res.json();
          // Якщо це звичайний текст - показуємо текст. Якщо масив (422) - перетворюємо на рядок
          const errMsg =
            typeof errData.detail === "string"
              ? errData.detail
              : JSON.stringify(errData.detail, null, 2);

          alert(`❌ Помилка:\n${errMsg}`);
          console.log("Повна помилка від сервера:", errData.detail);
        }
      } catch (error) {
        console.error(error);
      } finally {
        btnSaveNewWord.textContent = oldBtnText;
        btnSaveNewWord.style.pointerEvents = "auto";
      }
    });
  }
};
