"""Native settings window for the aquarium screensaver."""

import tkinter as tk
from tkinter import messagebox, ttk

from host.win32 import is_window, present_owned_dialog, release_dialog_owner
from settings import (
    AquariumSettings,
    ValidationError,
    load_settings,
    save_settings,
    species_names,
)


def show_settings_dialog(parent_hwnd: int | None = None, path=None) -> None:
    """Show the settings window and wait until it closes.

    A handle from /c:HWND owns the dialog. The dialog stays a separate window
    with its own title bar, and the owner can take input again when it closes.
    With no owner, the same window opens on its own.
    """
    root = create_settings_dialog(parent_hwnd, path)
    root.deiconify()
    root.update_idletasks()
    owner = int(parent_hwnd) if parent_hwnd and is_window(parent_hwnd) else None
    if owner:
        present_owned_dialog(int(root.winfo_id()), owner)
        root.lift()
        root.focus_force()
    try:
        root.mainloop()
    finally:
        if owner:
            release_dialog_owner(owner)


def create_settings_dialog(parent_hwnd: int | None = None, path=None) -> tk.Tk:
    """Build the settings window without showing it.

    When a /c owner is supplied, the dialog is owned and centered, but it is
    not shown until show_settings_dialog reveals it. The owner link is applied
    again after the window is visible so the title bar is included in the size.
    """
    current = load_settings(path)
    root = tk.Tk()
    root.withdraw()
    root.title("Aquarium Settings")
    root.resizable(False, False)

    population = tk.StringVar(value=str(current.population))
    speed = tk.StringVar(value=_format_number(current.speed))
    density = tk.StringVar(value=_format_number(current.bubble_density))
    frame_rate = tk.StringVar(value=str(current.frame_rate))
    scenery = tk.BooleanVar(value=current.scenery)
    species = {name: tk.BooleanVar(value=current.species[name]) for name in species_names()}

    frame = ttk.Frame(root, padding=12)
    frame.grid(row=0, column=0, sticky="nsew")

    ttk.Label(frame, text="Fish population").grid(row=0, column=0, sticky="w", pady=3)
    ttk.Spinbox(frame, from_=0, to=40, textvariable=population, width=8).grid(row=0, column=1, sticky="w")
    ttk.Label(frame, text="Swimming speed").grid(row=1, column=0, sticky="w", pady=3)
    ttk.Spinbox(frame, from_=0.5, to=2.0, increment=0.1, textvariable=speed, width=8).grid(
        row=1, column=1, sticky="w"
    )
    ttk.Label(frame, text="Bubble density").grid(row=2, column=0, sticky="w", pady=3)
    ttk.Spinbox(frame, from_=0.0, to=2.0, increment=0.1, textvariable=density, width=8).grid(
        row=2, column=1, sticky="w"
    )
    ttk.Label(frame, text="Frame rate").grid(row=3, column=0, sticky="w", pady=3)
    ttk.Combobox(frame, textvariable=frame_rate, values=("60", "30"), state="readonly", width=6).grid(
        row=3, column=1, sticky="w"
    )
    ttk.Checkbutton(frame, text="Show reef scenery", variable=scenery).grid(
        row=4, column=0, columnspan=2, sticky="w", pady=(8, 4)
    )

    species_box = ttk.LabelFrame(frame, text="Species", padding=8)
    species_box.grid(row=5, column=0, columnspan=2, sticky="ew", pady=8)
    names = species_names()
    for index, name in enumerate(names):
        ttk.Checkbutton(species_box, text=name, variable=species[name]).grid(
            row=index // 2, column=index % 2, sticky="w", padx=(0, 16), pady=2
        )

    buttons = ttk.Frame(frame)
    buttons.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(8, 0))

    def apply_values(values: AquariumSettings) -> None:
        population.set(str(values.population))
        speed.set(_format_number(values.speed))
        density.set(_format_number(values.bubble_density))
        frame_rate.set(str(values.frame_rate))
        scenery.set(values.scenery)
        for name in names:
            species[name].set(values.species[name])

    def reset() -> None:
        apply_values(AquariumSettings())

    def save() -> None:
        try:
            chosen = _read_form(
                population.get(), speed.get(), density.get(), scenery.get(), species, frame_rate.get()
            )
            save_settings(chosen, path)
        except ValidationError as error:
            messagebox.showerror("Aquarium Settings", str(error), parent=root)
            return
        except OSError as error:
            messagebox.showerror("Aquarium Settings", f"Could not save settings: {error}", parent=root)
            return
        root.destroy()

    ttk.Button(buttons, text="Reset to Defaults", command=reset).pack(side=tk.LEFT)
    ttk.Button(buttons, text="Cancel", command=root.destroy).pack(side=tk.RIGHT)
    ttk.Button(buttons, text="OK", command=save).pack(side=tk.RIGHT, padx=(0, 8))

    root.bind("<Escape>", lambda _event: root.destroy())
    root.protocol("WM_DELETE_WINDOW", root.destroy)
    root.update_idletasks()
    if parent_hwnd and is_window(parent_hwnd):
        present_owned_dialog(int(root.winfo_id()), int(parent_hwnd))
    return root


def _format_number(value: float) -> str:
    return f"{value:.1f}"


def _read_form(
    population: str,
    speed: str,
    density: str,
    scenery: bool,
    species: dict,
    frame_rate: str,
) -> AquariumSettings:
    return AquariumSettings.from_dict(
        {
            "population": _whole_number(population),
            "speed": _decimal(speed),
            "bubble_density": _decimal(density),
            "scenery": scenery,
            "species": {name: bool(variable.get()) for name, variable in species.items()},
            "frame_rate": _whole_number(frame_rate),
        }
    )


def _whole_number(text: str) -> object:
    stripped = text.strip()
    try:
        number = float(stripped)
    except ValueError:
        return stripped
    if number.is_integer():
        return int(number)
    return stripped


def _decimal(text: str) -> object:
    stripped = text.strip()
    try:
        return float(stripped)
    except ValueError:
        return stripped
