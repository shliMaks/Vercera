export const setupChannels = () => {
  // --- Логіка перемикання каналу ---
  const channelSelect = document.getElementById("channelSelect");

  if (channelSelect) {
    channelSelect.addEventListener("change", (e) => {
      const selectedId = e.target.value;
      // Зберігаємо вибір у кукі
      document.cookie = `active_channel_id=${selectedId}; path=/; max-age=${30 * 24 * 60 * 60}`;
      // Перезавантажуємо сторінку, щоб сервер віддав слова з цього каналу
      window.location.href = "/";
    });
  }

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

  btnOpenAddChannel.addEventListener("click", () => {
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
      const response = await fetch("/api/channels", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tg_channel_id: tgId, name: name }),
      });

      if (response.ok) {
        const data = await response.json();
        // Робимо створений канал активним одразу після створення
        document.cookie = `active_channel_id=${data.channel_id}; path=/; max-age=${30 * 24 * 60 * 60}`;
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
