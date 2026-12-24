import pymem
import pyautogui
import ctypes
from dataclasses import dataclass
from sim import PLANTS
from train_bot import make_bot
import json
import time

APP = 0x00731C50
BASE = 0x868
SUN = 0x5578
COIN_ARRAY = 0xFC
COIN_MAX = 0x100
COIN_SIZE = 0xD8

ID_TO_KIND = {
    0: "peashooter",
    1: "sunflower",
    3: "wallnut",
    4: "potato_mine",
    5: "snow_pea",
    7: "repeater",
}

SLOT_Y = 42
SLOT_START_X = 113 
SLOT_STEP_X = 59 


@dataclass
class RealPlant:
    kind: str

@dataclass
class RealZombie:
    row: int
    x: float
    hp: float

@dataclass 
class RealState:
    sun: int
    cooldowns: dict[str, float]
    grid: list[list[RealPlant | None]]
    zombies: list[RealZombie]
    slot_indices: dict[str, int]



user32 = ctypes.windll.user32
hwnd = user32.FindWindowW(None, "Plants vs. Zombies")

def click_game(x, y):
    rect = ctypes.wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    pt = ctypes.wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    sx = pt.x + x * (rect.right / 800)
    sy = pt.y + y * (rect.bottom / 600)
    pyautogui.click(sx, sy)


def plant_at(slot_idx, row, col):
    start_x = 113 
    step_x = 59 
    click_game(start_x + slot_idx * step_x, 42)
    time.sleep(0.1)
    cell_x = 80 + col * 80
    cell_y = 130 + row * 100
    click_game(cell_x, cell_y)
    time.sleep(0.1)


def collect_coins(level):
    coins = pm.read_int(level + COIN_ARRAY)
    max_coins = pm.read_int(level + COIN_MAX)
    for i in range(max_coins):
        base = coins + i * COIN_SIZE
        dead = pm.read_bool(base + 0x38)
        collected = pm.read_bool(base + 0x50)
        if not dead and not collected:
            x = pm.read_float(base + 0x24)
            y = pm.read_float(base + 0x28)
            click_game(x+20, y+20)

def read_state(level, rows = 5, cols = 9):
    sun = pm.read_int(level + SUN)
    grid = [[None for _ in range(cols)] for _ in range(rows)]
    plants_arr = pm.read_int(level + 0xC4)
    plants_max = pm.read_int(level + 0xC8)
    for i in range(plants_max):
        base = plants_arr + i * 0x14C
        is_dead = pm.read_bool(base + 0x141)
        is_squished = pm.read_bool(base + 0x142)
        if is_dead or is_squished:
            continue

        row = pm.read_int(base + 0x1C)
        col = pm.read_int(base + 0x28)
        kind_id = pm.read_int(base + 0x24)
        kind = ID_TO_KIND.get(kind_id)
        if kind:
            grid[row][col] = RealPlant(kind=kind)


    zombies = []

    zombies_arr = pm.read_int(level + 0xA8)
    zombies_max = pm.read_int(level + 0xAC)

    for i in range(zombies_max):
        base = zombies_arr + i * 0x168
        is_dead = pm.read_bool(base + 0xEC)
        if is_dead:
            continue
        row = pm.read_int(base + 0x1C)
        px_x = pm.read_float(base + 0x2C)
        hp = pm.read_int(base + 0xC8) + pm.read_int(base + 0xD0) + pm.read_int(base + 0xDC)
        
        if hp > 0 and 0 <= row < rows and px_x <= 800:
            grid_x = (px_x - 40.0) / 80.0
            zombies.append(RealZombie(row=row, x=grid_x, hp=hp))
    cooldowns = {name: 999.0 for name in PLANTS.keys()}
    slot_indices = {}
    seed_bank = pm.read_int(level + 0x15C)

    if seed_bank:
        slot_count = pm.read_int(seed_bank + 0x24)
        for i in range(min(slot_count, 10)):
            slot_base = seed_bank + 0x28 + i * 0x50
            seed_id = pm.read_int(slot_base + 0x34)
            kind = ID_TO_KIND.get(seed_id)

            if kind in cooldowns:
                cd_past = pm.read_int(slot_base + 0x24)
                cd_total = pm.read_int(slot_base + 0x28)
                if cd_past == 0: cd_past = cd_total
                is_ready = cd_total == 0 or cd_past >= cd_total
                cooldowns[kind] = 0.0 if is_ready else float(cd_total - cd_past)
                slot_indices[kind] = i
    return RealState(
        sun=sun,
        cooldowns=cooldowns,
        grid=grid,
        zombies=zombies,
        slot_indices=slot_indices,
    )

if __name__ == "__main__":
    with open("gen100.json", "r") as f:
        weights = json.load(f)

    bot = make_bot(weights)
    pm = pymem.Pymem("popcapgame1.exe")
    app = pm.read_int(APP)
    time.sleep(3)
    while True:
        level = pm.read_int(app + BASE)
        if not level:
            time.sleep(0.5)
            continue

        collect_coins(level)
        time.sleep(0.05)
        state = read_state(level)
        action = bot(state)
        if action is not None:
            row, col, plant_name = action
            slot_idx = state.slot_indices.get(plant_name)
            if slot_idx is not None and state.grid[row][col] is None:
                print(f"{plant_name} в ({row}, {col})")
                plant_at(slot_idx, row, col)

        



