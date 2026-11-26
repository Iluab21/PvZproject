from dataclasses import dataclass
import random


COLS = 9
ROWS = 5

DT = 0.2

PLANTS = {
    "sunflower": {"cost": 50, "hp":300, "cd":7.5, "sun_cd":24.0},
    "peashooter": {"cost": 100, "hp": 300, "cd":7.5, "dmg": 20, "fire_cd":1.425},
    "repeater": {"cost": 200, "hp": 300, "cd": 7.5, "dmg": 40, "fire_cd": 1.425},
    "snow_pea": {"cost": 175, "hp": 300, "cd": 7.5, "dmg": 20, "fire_cd": 1.425, "slow":True},
    "wallnut": {"cost": 50, "hp": 4000, "cd": 30},
    "potato_mine": {"cost":25, "hp":300, "cd":30, "arm_time":14, "dmg":1800},
}
ZOMBIES = {
    "normal": {"hp": 270, "speed": 1/4.7, "dps": 100, "cost": 1, "min_wave": 1},
    "conehead": {"hp": 640, "speed": 1/4.7, "dps": 100, "cost": 2, "min_wave": 2},
    "buckethead": {"hp":1300, "speed": 1/4.7, "dps": 100, "cost": 4, "min_wave": 4},
}


@dataclass
class Plant:
    kind:str
    hp:int
    timer:float = 0
    armed: bool = False


@dataclass
class Zombie:
    kind:str
    hp:int
    row:int
    x:float
    speed:float
    dps:float
    slow_timer:float = 0

#                                                                 выход  ряд  имя
def generate_waves(seed:int=42, num_waves:int = 11) -> list[tuple[float, int, str]]:
    rng = random.Random(seed)
    waves = []
    t = 18
    for wave_num in range(1, num_waves):
        is_flag = wave_num % 10 == 0
        points = wave_num // 3 + 1
        if is_flag: points *= 2.5
        while points > 0:
            can = [name for name in ZOMBIES if ZOMBIES[name]["cost"] <= points]
            row = rng.randint(0, 4)
            spawn_t = t + rng.uniform(0, 4)
            name = rng.choice(can)
            waves.append((spawn_t, row, name))
            points -= ZOMBIES[name]["cost"]
        t+=rng.randint(25,31)
    waves.sort()
    return waves

class PvZSim:
    def __init__(self):
        self.t = 0
        self.zombie_idx = 0
        self.total_zombies = 0
    
    def reset(self):
        self.sun = 50
        self.sky_sun_timer = 10
        self.zombies: list[Zombie] = []
        self.wave = 0
        self.lost = False
        self.grid: list[list[Plant|None]] = [[None]*COLS for _ in range(ROWS)]
        self.kills = 0
        self.cooldowns = {name:0 for name in PLANTS}

    def plant(self, row:int, col:int, kind:str):
        data = PLANTS[kind]
        self.sun -= data['cost']
        self.cooldowns[kind] = data["cd"]
        if kind == "sunflower":
            timer = 7
        elif kind == "potato_mine":
            timer = data["arm_time"]
        else:
            timer = 0
        self.grid[row][col] = Plant(kind, data["hp"], timer)

    def run(self, plan: list[tuple[int, int, str]]):
        self.reset()
        waves = generate_waves()
        while self.step(waves):
            pass

        won = not self.lost

    def step(self, plan: list[tuple[int, int, str]], waves:list[tuple[float, int, str]]):
        self.t += DT
        self.sky_sun_timer -= DT
        if self.sky_sun_timer <= 0:
            self.sun += 25
            self.sky_sun_timer = 10

        for k in self.cooldowns:
            if self.cooldowns[k] > 0:
                self.cooldowns[k] = max(0, self.cooldowns[k] - DT)

        while self.zombie_idx <= self.total_zombies and waves[self.zombie_idx][0] <= self.t:
            _, row, name = waves[self.zombie_idx]
            data = ZOMBIES[name]
            self.zombies.append(Zombie(name, data["hp"], row, 10, data["speed"], data["dps"]))
            self.zombie_idx += 1

        # TODO:логика ботика

        for r in range(ROWS):
            row_zombies = [z for z in self.zombies if z.row == r and z.hp > 0]
            for c in range(COLS):
                p = self.grid[r][c]
                if p is None: continue
                data = PLANTS[p.kind]
                if p.kind == "sunflower":
                    p.timer -= DT
                    if p.timer <= 0:
                        self.sun += 25
                        self.timer = data["sun_cd"]
                elif p.kind == "potato_mine":
                    if not p.armed:
                        p.timer -= DT
                        if p.timer <= 0:
                            p.armed = True
                    else:
                        if any(abs(c - z.x) <= 0.32 for z in row_zombies):
                            for z in row_zombies:
                                if abs(c - z.x) <= 0.5:
                                    z.hp -= data["hp"]
                            self.grid[r][c] = None
                elif "fire_cd" in data:
                    p.timer -= DT
                    if p.timer <= 0:
                        targets = [z for z in row_zombies if z.x >= c]
                        if targets:
                            mn = 10
                            target = None
                            for t in targets:
                                if t.x < mn:
                                    mn = t.x
                                    target = t
                            target.hp -= data["dmg"]
                            if data.get("slow"):
                                target.slow_timer = 10
                            p.timer = data["fire_cd"]
        alive_zombies = []
        for z in self.zombies:
            if z.hp <= 0:
                self.kills += 1
            else:
                alive_zombies.append(z)
        self.zombies = alive_zombies

        for z in self.zombies:
            if z.slow_timer > 0:
                z.slow_timer = max(0, z.slow_timer - DT)
            col = max(0, int(z.x))
            plant = self.grid[z.row][col]
            if plant and z.x <= col + 0.9:
                if z.slow_timer > 0:
                    plant.hp -= z.dps * 0.5 * DT
                else:
                    plant.hp -= z.dps * DT
                if plant.hp <= 0:
                    self.grid[z.row][col] = None
            else:
                if z.slow_timer > 0:
                    z.x -= z.speed * 0.5 * DT
                else:
                    z.x -= z.speed * DT
                if z.x <= 0:
                    self.lost = True
                    break
        return not self.lost

