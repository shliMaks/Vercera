"""
Допоміжна утиліта для генерації візуального дерева файлів проєкту в консолі.
Автоматично ігнорує системні папки (venv, .git тощо) і має обмеження по глибині.
"""

from pathlib import Path

FORBIDDEN_FOLDERS = (".git", "__pycache__", "venv", "env", "node_modules", ".mypy_cache", ".vscode")


def print_tree(directory, prefix="", current_depth=1, max_depth=2):
    # Зупиняємось, якщо досягли ліміту глибини
    if current_depth > max_depth:
        return

    path = Path(directory)
    try:
        # Отримуємо всі файли та папки
        contents = list(path.iterdir())
        # Відкидаємо системні та віртуальні папки (можеш додати свої)
        contents = [c for c in contents if c.name not in FORBIDDEN_FOLDERS]

        pointers = ["├── "] * (len(contents) - 1) + ["└── "]

        for pointer, path_obj in zip(pointers, contents):
            print(prefix + pointer + path_obj.name)
            if path_obj.is_dir():
                extension = "│   " if pointer == "├── " else "    "
                # Рекурсивний виклик зі збільшенням поточної глибини
                print_tree(path_obj, prefix=prefix + extension, current_depth=current_depth + 1, max_depth=max_depth)
    except PermissionError:
        pass  # Ігноруємо папки, до яких операційна система не дає доступу


print_tree(".", max_depth=2)
