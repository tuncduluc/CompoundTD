# CompoundTD

A maze-style tower defence game. Build the maze with your towers — enemies path around them. Mix elements to compound roster on the fly.

Python / pygame. Single-player. Ten waves per run.

## Download & play

Grab the latest binary for your platform from the [Releases page](../../releases/latest):

- **Windows** — `CompoundTD-windows.zip` → unzip → run `CompoundTD.exe`
  - SmartScreen may warn the first time. Click **More info** → **Run anyway**.
- **macOS** — `CompoundTD-macos.zip` → unzip → right-click `CompoundTD.app` → **Open** → confirm on the dialog.
  - This is needed once because the app isn't signed with an Apple Developer cert. After the first open it launches normally.
  - If macOS refuses entirely with "is damaged and can't be opened", open Terminal and run:
    ```
    xattr -dr com.apple.quarantine /path/to/CompoundTD.app
    ```
- **Linux** — `CompoundTD-linux.zip` → unzip → `chmod +x CompoundTD && ./CompoundTD`

## Controls

| Input | Action |
|---|---|
| Left-click sidebar | Select a tower to build |
| Left-click grid | Place selected tower |
| Right-click grid | Sell / cancel |
| `Esc` | Deselect |
| `Tab` | Open dashboard (live tunables) |
| `1`–`9` | Pick draft option |
| `Enter` / `Space` | Confirm draft, advance screens |
| `R` | Reroll draft |

## Run from source

```
python -m pip install -r requirements.txt
python main.py
```

Python 3.10+ recommended.

## Issues

Bugs, crashes, or balance feedback — open an issue on this repo.
