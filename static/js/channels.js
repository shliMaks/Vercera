export const setupChannels = () => {
  const dropdown = document.getElementById("channelDropdown");
  const dropdownHeader = document.getElementById("channelDropdownHeader");
  const channelItems = document.querySelectorAll("div[data-value]");
  const deleteIcons = document.querySelectorAll("div[data-id]");

  if (dropdownHeader && dropdown) {
    // 1. Відкриття/закриття списку
    dropdownHeader.addEventListener("click", (e) => {
      e.stopPropagation();
      dropdown.classList.toggle("open");
    });

    // 2. Закриття при кліку ПОЗА списком
    document.addEventListener("click", (e) => {
      if (!dropdown.contains(e.target)) {
        dropdown.classList.remove("open");
      }
    });
  }

  // Логіка ПЕРЕМИКАННЯ каналу (клік по самому пункту)
  channelItems.forEach((item) => {
    item.addEventListener("click", (e) => {
      // Якщо клікнули по корзині - не перемикаємо канал, пропускаємо клік далі
      if (e.target.closest("div[data-id]")) return;

      const selectedId = item.getAttribute("data-value");
      if (!selectedId) return;

      document.cookie = `active_channel_id=${selectedId}; path=/; max-age=${30 * 24 * 60 * 60}`;
      window.location.href = "/";
    });
  });

  // Логіка ВИДАЛЕННЯ каналу (клік по корзині)
  deleteIcons.forEach((icon) => {
    icon.addEventListener("click", async (e) => {
      e.stopPropagation(); // Зупиняємо клік, щоб список не закрився миттєво

      const channelId = icon.getAttribute("data-id");
      if (!channelId) return;

      const confirmDelete = confirm(
        "⚠️ Ви впевнені, що хочете видалити цей канал?\n\nВсі слова та переклади для нього будуть видалені. Це неможливо скасувати.",
      );
      if (!confirmDelete) return;

      const oldHtml = icon.innerHTML;
      icon.innerHTML = "⏳";
      icon.style.pointerEvents = "none";

      try {
        const response = await fetch(`/api/delete-channel/${channelId}`, {
          method: "DELETE",
        });

        if (response.ok) {
          // Якщо видалили активний канал, скидаємо куку
          const match = document.cookie.match(/(?:^|; )active_channel_id=([^;]*)/);
          const activeCookieId = match ? match[1] : null;

          if (activeCookieId === channelId) {
            document.cookie = "active_channel_id=; expires=Thu, 01 Jan 1970 00:00:00 UTC; path=/;";
          }

          window.location.reload();
        } else {
          const err = await response.json();
          const errMsg =
            typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail, null, 2);
          alert("❌ Помилка видалення:\n" + errMsg);
        }
      } catch (error) {
        console.error("Помилка:", error);
      } finally {
        icon.innerHTML = oldHtml;
        icon.style.pointerEvents = "auto";
      }
    });
  });

  // --- Логіка модалки створення каналу ---
  const btnOpenAddChannel = document.getElementById("btnOpenAddChannel");
  const addChannelModal = document.getElementById("addChannelModal");
  const btnCancelAddChannel = document.getElementById("btnCancelAddChannel");
  const btnSaveChannel = document.getElementById("btnSaveChannel");
  const newChannelTgId = document.getElementById("newChannelTgId");
  const newChannelName = document.getElementById("newChannelName");

  if (!btnOpenAddChannel || !addChannelModal) return;

  const closeChannelModal = () => {
    addChannelModal.classList.add("hidden");
    newChannelTgId.value = "";
    newChannelName.value = "";
  };

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (addChannelModal && !addChannelModal.classList.contains("hidden")) {
        closeChannelModal();
      }
    }
  });

  btnOpenAddChannel.addEventListener("click", (e) => {
    e.stopPropagation(); // Щоб клік не пішов далі
    if (dropdown) dropdown.classList.remove("open");

    addChannelModal.classList.remove("hidden");
    newChannelTgId.focus();
  });

  btnCancelAddChannel.addEventListener("click", closeChannelModal);

  addChannelModal.addEventListener("click", (e) => {
    if (e.target === addChannelModal) closeChannelModal();
  });

  // Збереження нового каналу
  btnSaveChannel.addEventListener("click", async () => {
    const tgId = newChannelTgId.value.trim();
    const name = newChannelName.value.trim();

    if (!tgId || !name) {
      alert("Заповніть обидва поля!");
      return;
    }

    const oldText = btnSaveChannel.textContent;
    btnSaveChannel.textContent = "⏳...";
    btnSaveChannel.style.pointerEvents = "none";

    try {
      const response = await fetch("/api/create-channel", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tg_channel_id: tgId, name: name }),
      });

      if (response.ok) {
        const data = await response.json();
        // Робимо створений канал активним одразу після створення
        document.cookie = `active_channel_id=${data.channel_id}; path=/; max-age=${30 * 24 * 60 * 60}`;
        alert(
          "🎉 Канал успішно додано!\n\nВ каналі можуть бути сотні повідомлень, " +
            "їх переклад за допомогою ШІ вже запущено у фоновому режимі. " +
            "Слова почнуть з'являтися тут поступово протягом наступних хвилин.",
        );
        window.location.reload();
      } else {
        const err = await response.json();
        alert("Помилка: " + (err.detail || "Не вдалося додати канал"));
      }
    } catch (error) {
      console.error("Помилка:", error);
    } finally {
      btnSaveChannel.textContent = oldText;
      btnSaveChannel.style.pointerEvents = "auto";
    }
  });
};
