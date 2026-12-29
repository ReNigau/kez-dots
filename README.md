# kez-dots

Модульные dotfiles для **Arch Linux + Hyprland (Lua)** с **Colorshell** (включая **Dynamic Island**, лаунчер, центр управления, уведомления), динамической генерацией тем под обои (`pywal16`), синхронизацией тем приложений и интерактивным установщиком.

## Что внутри

| Модуль | Содержимое | Куда ставится |
| --- | --- | --- |
| `core` | `hyprland.lua`, `hyprlock.conf`, `hyprpaper.conf`, `colorshell` + `resources.gresource`, курсор `Colorshell-Dynamic`, `Colorshell.colors`, шрифты | `~/.config/{hypr,colorshell}`, `~/.local/{bin,share}`, `~/.fonts` |
| `wallpapers` | Подборка обоев (в т.ч. `detective-spiderman.jpg` по умолчанию) | `~/wallpapers` |
| `terminal` | `kitty`, `fish`, `starship.toml`, `fastfetch` (с логотипами) | `~/.config/{kitty,fish,fastfetch,starship.toml}` |
| `visuals` | `cava` (конфиг, темы, шейдеры) и шаблоны/схемы `pywal16` | `~/.config/{cava,wal}` |
| `theme-sync` | `sync-cursor-theme`, `sync-dolphin-theme`, `sync-firefox-theme`, `sync-ayugram-theme`, `sync-axiom-theme`, `screenshot-full`, `screenshot-region`, `systemd` user-юниты, `kdeglobals`, `dolphinrc` | `~/.local/bin`, `~/.config/systemd/user`, `~/.config/{kdeglobals,dolphinrc}` |
| `extras` *(опционально)* | `glock-kill` (CS2-оверлей на `Alt+F4`), `dotify-toggle`, `roxy-widget` | `~/.local/bin`, `~/.local/share/glock-kill`, `~/.config/roxy-widget` |

## Быстрая установка

```bash
git clone https://github.com/str1kez-ex/kez-dots.git ~/kez-dots
cd ~/kez-dots
chmod +x install.sh
./install.sh
```

В интерактивном меню можно:
- включать и отключать любые модули (`1..9`);
- переключаться между **симлинками** и **копированием** (`m`);
- автоматически доустановить недостающие пакеты через `pacman` / `yay` (список в [`packages.txt`](packages.txt));
- безопасно сохранить бэкап старых конфигов в `~/.config-backup-kez-dots/<дата>/`.

### Флаги для быстрой/автоматической установки

```bash
# Поставить только базу, обои и терминал без лишних вопросов
./install.sh --only=core,wallpapers,terminal --yes

# Поставить вообще всё (включая extras)
./install.sh --all --yes

# Проверить что сделает скрипт без изменений на диске
./install.sh --all --dry-run
```

## Основные горячие клавиши (`hyprland.lua`)

| Клавиши | Действие |
| --- | --- |
| `SUPER + Q` | Открыть терминал (`kitty`) |
| `SUPER + Space` | Colorshell Runner |
| `SUPER + N` | Панель управления (`Пульт / Запись / Устройства`) |
| `SUPER + A` | Dynamic Island |
| `SUPER + R` | Запись отката (старт / стоп с последними настройками) |
| `SUPER + X` | Logout Menu |
| `SUPER + E` | Файловый менеджер (`hyprfm` / `dolphin-colorshell`) |
| `SUPER + C` | Закрыть окно |
| `ALT + F4` | `glock-kill` (если установлен) или закрыть окно |
| `SUPER + SHIFT + S` | Скриншот области в буфер (`screenshot-region`) |
| `Print` | Полный скриншот (`screenshot-full`) |
| `SUPER + V` / `SUPER + F` | Floating / Fullscreen |
| `ALT + SHIFT` | Переключение раскладки (`us, ru`) |

## Кастомизация под свой ПК

В конце `~/.config/hypr/hyprland.lua` автоматически подхватывается опциональный файл `~/.config/hypr/local.lua` (`pcall(require, "local")`), так что настройки мониторов и личные бинды можно вынести туда без конфликтов при `git pull`.
