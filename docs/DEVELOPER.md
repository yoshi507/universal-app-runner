# Developer Documentation

## Architecture

```
src/
  main.py          Entry point
  ui/              GTK3 interface
  core/            Config, shared logic
  backends/        Wine, Waydroid, Darling (modular interface)
  installers/      Format detection
  integration/     .desktop files, icons
  database/        SQLite application library
  system/          Distro & dependency detection
```

Backends implement a common interface (`status`, `can_handle`, `install`, `launch`, `uninstall`). The GUI never talks to Wine/Waydroid directly.

## Running from source

```bash
python3 -m src.main
```

## Tests

```bash
pytest tests/ -v
```

## Packaging

```bash
./packaging/build_deb.sh 1.0.0
./packaging/build_appimage.sh 1.0.0
```

## Adding a backend

1. Subclass `Backend` in `src/backends/`.
2. Register it in `BackendManager`.
3. Extend the detector if new formats are needed.
4. Add tests with mocks for the external tools.
