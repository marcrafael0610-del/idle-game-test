# Cultivation Path to Immortality

A Wuxia-themed idle game built with Python and Pygame.

## Screenshots

**Character Selection Screen**

![Select Screen](https://github.com/user-attachments/assets/00e23f1b-16ae-45e8-b8f7-bb0bee1756b4)

**Main Game Screen**

![Playing Screen](https://github.com/user-attachments/assets/d916a964-1f90-4192-bb47-b90cdb0b3eb3)

## Features

- **Cultivation System** — Progress through 11 cultivation stages (Mortal → True Immortal) with exponential Qi costs (`Cost = 10 × 1.15^rank`)
- **Gender Selection** — Choose Male or Female at startup; sprites adapt accordingly
- **Spirit Root Quality** — Randomly chosen (or player-selected) root (Fire, Water, Earth, Metal, Wood, Lightning, Divine) that multiplies Qi gain speed
- **Spirit Gathering Array** — Upgradeable passive Qi/s generator
- **Ascension (Prestige)** — Reset progress for permanent Heavenly Essence multipliers
- **Tribulation System** — 10% chance of a Lightning Tribulation mini-game on rank-up; click the safe zone before time runs out
- **Floating Text** — `+Qi` numbers float and fade on every Qi gain
- **Save / Load** — JSON-based auto-save (every 30 s) plus manual save button
- **Placeholder sprites** — All graphics are generated `pygame.Surface` rectangles; no external assets required

## Requirements

```
pip install pygame
```

## Running

```bash
python game.py
```

## Building a Windows Executable

Use [PyInstaller](https://pyinstaller.org/) to produce a single-file `.exe`:

```bash
pyinstaller --onefile --windowed --name "CultivationPath" game.py
```

The resulting executable will be in the `dist/` folder.

> **Tip:** If you have a custom icon file (`icon.ico`), add `--icon icon.ico` to the command above.

## Project Structure

```
game.py          # Complete single-file game (Engine + UI + Main Loop)
save_game.json   # Auto-generated save file (created at runtime)
```

### Code Layout inside `game.py`

| Section | Description |
|---------|-------------|
| **ENGINE** | `Cultivator` class, cost formula, stage definitions, Spirit Roots, `save_game` / `load_game` |
| **UI** | `FloatingText`, `Button`, `TribulationOverlay`, sprite builder, panel helpers |
| **MAIN LOOP** | `Game` class with state machine (`select → playing → tribulation / ascend_menu`) |
